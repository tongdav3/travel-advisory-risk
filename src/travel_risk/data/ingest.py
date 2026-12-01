"""Phase 1 ingestion: pull every source into data/raw (cache, log vintage).

Sources and access (see config.yaml):
  advisories: Canada JSON (numeric 0-3), US RSS/XML (+ risk tags), UK gov.uk pages (text)
  outcomes:   US deaths-abroad table (site blocks scripts: manual xlsx), UK consular CSVs
  indicators: World Bank API (homicide, road deaths, political stability)
  perception: Gallup Law and Order Index (manual CSV), Numbeo scrape

Every fetcher keeps the untouched download and writes a tidy CSV to data/raw (named in
TIDY) that already carries an `iso3` column; names that fail to map are logged to
reports/findings/unmatched_names.csv, never silently dropped. Each raw file gets a row in
data/raw/vintage.csv. Downloads are cached: an existing raw file is reused unless
refresh=True. Read tidy files with read_tidy(), which keeps codes like Namibia's "NA".

If a domain is blocked, the fetcher records status BLOCKED, looks for a manual drop in
data/raw (config `manual_glob`), and carries on instead of failing silently.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

from travel_risk.config import load_config, resolve
from travel_risk.data.crosswalk import NON_COUNTRY, log_unmatched, to_iso3

CFG = load_config()
RAW = resolve("raw", CFG)
INTERIM = resolve("interim", CFG)
REPORTS = resolve("reports", CFG)
VINTAGE = RAW / "vintage.csv"
UNMATCHED = REPORTS / "unmatched_names.csv"

# tidy output per source (all in data/raw, all with an iso3 column)
TIDY = {
    "wb_countries": RAW / "indicators_wb_countries.csv",
    "advisory_canada": RAW / "advisories_canada.csv",
    "advisory_us": RAW / "advisories_us.csv",
    "advisory_uk": RAW / "advisories_uk.csv",
    "outcome_us_deaths": RAW / "outcomes_us_deaths_tidy.csv",
    "outcome_uk_consular": RAW / "outcomes_uk_consular_long.csv",
    "indicator_homicide": RAW / "indicators_wb_homicide.csv",
    "indicator_road_deaths": RAW / "indicators_wb_road_deaths.csv",
    "indicator_political_stability": RAW / "indicators_wb_political_stability.csv",
    "indicator_voice_accountability": RAW / "indicators_wb_voice_accountability.csv",
    "indicator_population": RAW / "indicators_wb_population.csv",
    "indicator_tourism_arrivals": RAW / "indicators_wb_tourism_arrivals.csv",
    "indicator_tourism_receipts": RAW / "indicators_wb_tourism_receipts.csv",
    "indicator_conflict": RAW / "indicators_ucdp_ged.csv",
    "indicator_conflict_events": RAW / "indicators_ucdp_ged_events.csv",
    "indicator_conflict_candidate": RAW / "indicators_ucdp_candidate.csv",
    "indicator_conflict_monthly": RAW / "indicators_ucdp_ged_monthly.csv",
    "indicator_who_homicide": RAW / "indicators_who_homicide.csv",
    "indicator_who_road_deaths": RAW / "indicators_who_road_deaths.csv",
    "indicator_inform": RAW / "indicators_inform.csv",
    "indicator_entry": RAW / "indicators_entry_difficulty.csv",
    "perception_numbeo": RAW / "perception_numbeo.csv",
    "perception_gallup": RAW / "perception_gallup_tidy.csv",
}
US_DEATHS_TIDY = TIDY["outcome_us_deaths"]

_session = requests.Session()
_session.headers["User-Agent"] = CFG["http"]["user_agent"]


# --------------------------------------------------------------------------- helpers

def read_tidy(source: str, **kw) -> pd.DataFrame:
    """Read a tidy file without pandas turning 'NA' (Namibia) into a missing value."""
    return pd.read_csv(TIDY[source], keep_default_na=False, na_values=[""],
                       low_memory=False, **kw)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log_vintage(source: str, file: str, url: str, status: str, n: int | None = None,
                 source_updated: str | None = None, note: str = "") -> None:
    """Upsert one row per raw file into data/raw/vintage.csv."""
    row = {"source": source, "file": file, "url": url, "status": status,
           "n_records": n, "source_updated": source_updated,
           "fetched_at_utc": _now(), "note": note}
    df = pd.read_csv(VINTAGE) if VINTAGE.exists() else pd.DataFrame(columns=list(row))
    prev = df[df["file"] == file]
    if status == "CACHED" and not prev.empty:
        # a cache hit keeps the original download's status and fetch time (the vintage)
        row["status"] = prev["status"].iloc[0]
        row["fetched_at_utc"] = prev["fetched_at_utc"].iloc[0]
    df = df[df["file"] != file]
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df.sort_values(["source", "file"]).to_csv(VINTAGE, index=False)


def _download(url: str, dest: Path, refresh: bool, **params) -> tuple[bytes | None, str]:
    """Return (content, status). status is OK, CACHED, BLOCKED (HTTP 401/403/429) or ERROR."""
    if dest.exists() and not refresh:
        return dest.read_bytes(), "CACHED"
    try:
        r = _session.get(url, params=params or None, timeout=CFG["http"]["timeout"])
    except requests.RequestException as e:
        return None, f"ERROR ({type(e).__name__})"
    if r.status_code in (401, 403, 429):
        return None, f"BLOCKED (HTTP {r.status_code})"
    if r.status_code != 200:
        return None, f"ERROR (HTTP {r.status_code})"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return r.content, "OK"


def _manual(glob: str) -> list[Path]:
    return sorted(p for p in RAW.glob(glob) if p.is_file())


def _with_iso3(df: pd.DataFrame, source: str, name_col: str = "name",
               fallback: pd.Series | None = None) -> pd.DataFrame:
    """Drop non-country rows (totals), add iso3 (keeping any already present), log misses."""
    df = df[~df[name_col].astype(str).str.strip().isin(NON_COUNTRY)].copy()
    iso = df["iso3"] if "iso3" in df.columns else pd.Series(pd.NA, index=df.index)
    need = iso.isna()
    iso = iso.astype("object")
    iso[need] = to_iso3(df.loc[need, name_col])
    if fallback is not None:
        iso = iso.fillna(to_iso3(fallback.loc[df.index]))
    df["iso3"] = iso
    log_unmatched(source, df[name_col], df["iso3"], UNMATCHED)
    return df


def _html_table(t) -> pd.DataFrame:
    rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            for tr in t.find_all("tr")]
    rows = [r for r in rows if r]
    if not rows:
        return pd.DataFrame()
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return pd.DataFrame(rows[1:], columns=rows[0])


# --------------------------------------------------------------------------- advisories

def _fetch_canada(refresh: bool) -> pd.DataFrame:
    url = CFG["sources"]["advisories"]["canada"]["url"]
    dest = RAW / "advisories_canada.json"
    content, status = _download(url, dest, refresh)
    if content is None:
        _log_vintage("advisory_canada", dest.name, url, status)
        return pd.DataFrame()
    j = json.loads(content)
    df = pd.DataFrame([{
        "source_code": v.get("country-iso"),
        "name": v.get("country-eng"),
        "advisory_state": v.get("advisory-state"),
        "advisory_text": (v.get("eng") or {}).get("advisory-text"),
        "has_regional_advisory": v.get("has-regional-advisory"),
        "date_published": (v.get("date-published") or {}).get("date"),
    } for v in j["data"].values()])
    # name first; Canada's own two-letter code as fallback
    df = _with_iso3(df, "advisory_canada", fallback=df["source_code"])
    df.to_csv(TIDY["advisory_canada"], index=False)
    gen = (j.get("metadata", {}).get("generated") or {}).get("date")
    _log_vintage("advisory_canada", dest.name, url, status, len(df), gen)
    return df


def fetch_advisory_texts(refresh: bool = False) -> pd.DataFrame:
    """Canada's per-country advisory pages (full text by section) -> data/raw/advisories_canada/.

    Phase 7 text layer. The US text is already in the RSS feed and the UK per-country pages
    are cached by `_fetch_uk`. Returns one row per page with its published advisory state,
    so the text can be checked against the index snapshot the ratings came from.
    """
    tmpl = CFG["sources"]["advisories"]["canada"]["page"]
    codes = read_tidy("advisory_canada")["source_code"].dropna()
    page_dir = RAW / "advisories_canada"
    rows, statuses = [], []
    for code in codes:
        dest = page_dir / f"{code}.json"
        content, status = _download(tmpl.format(code=code), dest, refresh)
        statuses.append(status)
        if status == "OK":
            time.sleep(CFG["http"]["pause_seconds"])
        if content is None:
            continue
        d = json.loads(content)["data"]
        rows.append({"source_code": code, "page_advisory_state": d.get("advisory-state"),
                     "page_updated": (d.get("eng") or {}).get("friendly-date")})
    n_fail = sum(s not in ("OK", "CACHED") for s in statuses)
    status = (f"PARTIAL ({n_fail} failed)" if n_fail else
              "CACHED" if all(s == "CACHED" for s in statuses) else "OK")
    _log_vintage("advisory_canada", "advisories_canada/*.json", tmpl, status,
                 len(rows), note="per-country text by section (Phase 7)")
    return pd.DataFrame(rows)


_US_TITLE = re.compile(r"^(?P<name>.+?)\s*-\s*Level\s*(?P<level>[1-4])\s*:\s*(?P<label>.+)$")

# Controlled vocabulary for the country-level "due to ..." clause. The State Department
# bolds these, but bolding is inconsistent (country names, fragments, joined lists), so
# tags are matched by keyword on the clause text instead of taken from <b> tags.
US_RISK_TAGS = {
    "crime": r"\bcrime",
    "terrorism": r"terroris",
    "unrest": r"unrest|political violence",
    "kidnapping": r"kidnap|hostage",
    "wrongful_detention": r"wrongful(ly)?\s+detain|wrongful\s+detention|arbitrary\s+(arrest|detention)",
    "health": r"health",
    "natural_disaster": r"natural disaster|extreme (and unpredictable )?weather|environmental hazard",
    "armed_conflict": r"armed conflict|\bwar\b|missile|drone",
    "landmines_uxo": r"landmine|unexploded|ordnance|ordinance|\bieds?\b|improvised explosive",
    "other": r"other risks|piracy|arbitrary enforcement|exit ban|limited (ability|emergency|consular)"
             r"|travel restrictions|harassment|mistreatment|violence against|targeting gay"
             r"|social media|electrical power|traffic safety|confiscation of passports",
}


def _us_risk_clause(desc_html: str) -> str:
    """Plain text of the opening paragraph (the level sentence and its 'due to' clause)."""
    first = re.split(r"</p>", desc_html, maxsplit=1, flags=re.I)[0]
    # inline tags can sit mid-word ('a<b>rbitrary'), so remove them; block tags -> space
    first = re.sub(r"</?(b|i|strong|em|span|a|u)\b[^>]*>", "", first, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", first))
    return re.sub(r"\s+", " ", text.replace("\u202f", " ")).strip()


def _fetch_us(refresh: bool) -> pd.DataFrame:
    url = CFG["sources"]["advisories"]["us"]["rss"]
    dest = RAW / "advisories_us.xml"
    content, status = _download(url, dest, refresh)
    if content is None:
        _log_vintage("advisory_us", dest.name, url, status)
        return pd.DataFrame()
    root = ET.fromstring(content)
    rows = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        desc = item.findtext("description") or ""
        m = _US_TITLE.match(title)
        clause = _us_risk_clause(desc)
        low = clause.lower()
        rows.append({
            "title": title,
            "name": m["name"].strip() if m else title,
            "level": int(m["level"]) if m else None,
            "risk_clause": clause,
            "risk_tags": ";".join(t for t, pat in US_RISK_TAGS.items() if re.search(pat, low)),
            "pub_date": item.findtext("pubDate"),
            "link": item.findtext("link"),
            "description_html": desc,
        })
    df = _with_iso3(pd.DataFrame(rows), "advisory_us")
    # Tonga is listed twice (same level and date, old and new URL, near-identical text);
    # the first item uses the feed's current URL scheme
    df = df.drop_duplicates(subset=["name", "level", "pub_date"])
    df.to_csv(TIDY["advisory_us"], index=False)
    chan = root.find("channel")
    _log_vintage("advisory_us", dest.name, url, status, len(df),
                 chan.findtext("pubDate") if chan is not None else None,
                 note=f"{df['level'].isna().sum()} items without a parsable level; "
                      "risk_tags from a controlled keyword vocabulary")
    return df


def _fetch_uk(refresh: bool) -> pd.DataFrame:
    api = CFG["sources"]["advisories"]["uk"]["api"]
    dest = RAW / "advisories_uk_index.json"
    content, status = _download(api, dest, refresh)
    if content is None:
        _log_vintage("advisory_uk", dest.name, api, status)
        return pd.DataFrame()
    index = json.loads(content)
    _log_vintage("advisory_uk", dest.name, api, status,
                 len(index["links"]["children"]), index.get("public_updated_at"))
    page_dir = RAW / "advisories_uk"
    rows, n_fail, n_cached = [], 0, 0
    for child in index["links"]["children"]:
        slug = child["details"]["country"]["slug"]
        page = page_dir / f"{slug}.json"
        was_cached = page.exists() and not refresh
        c, st = _download(child["api_url"], page, refresh)
        if c is None:
            n_fail += 1
            rows.append({"slug": slug, "name": child["details"]["country"]["name"],
                         "fetch_status": st})
            continue
        n_cached += was_cached
        if not was_cached:
            time.sleep(CFG["http"]["pause_seconds"])
        d = json.loads(c)
        det = d["details"]
        rows.append({
            "slug": slug,
            "name": det["country"]["name"],
            # empty = no FCDO travel warning (the UK has no 'high caution' tier)
            "alert_status": ";".join(det.get("alert_status") or []),
            "public_updated_at": d.get("public_updated_at"),
            "reviewed_at": det.get("reviewed_at"),
            "fetch_status": st,
        })
    df = _with_iso3(pd.DataFrame(rows), "advisory_uk")
    df.to_csv(TIDY["advisory_uk"], index=False)
    _log_vintage("advisory_uk", "advisories_uk/*.json", api.replace("/api/content", ""),
                 f"PARTIAL ({n_fail} failed)" if n_fail else
                 "CACHED" if n_cached == len(rows) else "OK",
                 len(df) - n_fail, df.get("public_updated_at", pd.Series()).max())
    return df


def fetch_advisories(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Canada JSON, US RSS/XML, UK per-country pages -> data/raw/advisories_*."""
    return {"advisory_canada": _fetch_canada(refresh),
            "advisory_us": _fetch_us(refresh),
            "advisory_uk": _fetch_uk(refresh)}


# --------------------------------------------------------------------------- outcomes

def _resolve_death_locations(loc: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Resolve the country of each row of the historical US deaths sheet.

    The archive sheet has one 'Location' string per death ('Kabul -  Afghanistan'), but
    about a third of rows give only a city or province ('Tijuana - Baja California').
    Rows are grouped by reporting embassy, so neighbouring countries interleave
    (Barbados with the Eastern Caribbean, Israel with the Palestinian territories), and a
    blind forward-fill would misassign them. Resolution, in order:
      1. parsed:      the last ' - ' segment (or the whole string) is a country name
      2. city:        the first segment matches a city already resolved elsewhere to
                      exactly one country
      3. block:       the nearest resolved rows above and below agree on one country
      4. subdivision: an ISO 3166-2 name unique to one country that also equals the
                      nearest resolved country above or below
    Anything else stays NaN (method 'unresolved') and is logged.
    """
    s = loc.astype("string").str.replace("\u00ac?", "", regex=False).str.strip()
    segs = s.str.split(r"\s+-\s+")
    last, first = segs.str[-1].str.strip(), segs.str[0].str.strip()
    uniq = pd.Series(pd.concat([last, s]).dropna().unique())
    lookup = dict(zip(uniq, to_iso3(uniq)))
    iso = last.map(lookup).fillna(s.map(lookup))
    method = pd.Series(pd.NA, index=s.index, dtype="object").mask(iso.notna(), "parsed")

    city_map = (pd.DataFrame({"city": first, "iso": iso}).dropna()
                .groupby("city")["iso"].agg(lambda v: v.iloc[0] if v.nunique() == 1 else None))
    by_city = first.map(city_map.dropna())
    fill = iso.isna() & by_city.notna()
    iso[fill], method[fill] = by_city[fill], "city"

    above, below = iso.ffill(), iso.bfill()
    fill = iso.isna() & above.notna() & (above == below)
    iso[fill], method[fill] = above[fill], "block"

    # residuals sit mostly at block edges, between two posts' blocks. A gazetteer hit
    # alone is too noisy ('Northern Region', 'Murcia' in the Philippines), so it must
    # agree with a neighbour.
    sub = _subdivision_lookup()
    def _by_sub(parts):
        hits = [sub[p.strip().lower()] for p in reversed(parts) if p.strip().lower() in sub]
        return hits[0] if hits else None
    need = iso.isna() & segs.notna()
    by_sub = segs[need].map(_by_sub).dropna()
    ok = (by_sub == above[by_sub.index]) | (by_sub == below[by_sub.index])
    by_sub = by_sub[ok]
    iso[by_sub.index], method[by_sub.index] = by_sub, "subdivision"
    method = method.fillna("unresolved")
    return iso, method


def _subdivision_lookup() -> dict[str, str]:
    """Lower-cased ISO 3166-2 subdivision name -> ISO3, for names unique to one country."""
    import pycountry
    rows = [(s.name.lower(), pycountry.countries.get(alpha_2=s.country_code).alpha_3)
            for s in pycountry.subdivisions
            if pycountry.countries.get(alpha_2=s.country_code) is not None]
    df = pd.DataFrame(rows, columns=["name", "iso3"]).drop_duplicates()
    uniq = df.groupby("name")["iso3"].nunique()
    df = df[df["name"].isin(uniq[uniq == 1].index) & (df["name"].str.len() > 3)]
    return dict(zip(df["name"], df["iso3"]))


def _parse_us_deaths_xlsx(path: Path) -> pd.DataFrame:
    """Stitch the workbook's sheets into one row-per-death table.

    Sheet 1 is the archive (Date, Location, Cause; country embedded in Location).
    Later sheets are half-year releases with an explicit COUNTRY column.
    """
    sheets = pd.read_excel(path, sheet_name=None)
    frames = []
    for name, df in sheets.items():
        df = df.rename(columns={c: str(c).strip().lower() for c in df.columns})
        if "country" in df.columns:
            loc_col = next(c for c in df.columns if "city" in c)
            iso = to_iso3(df["country"])
            out = pd.DataFrame({"date": df["date"], "location": df[loc_col],
                                "country_raw": df["country"], "iso3": iso,
                                "iso3_method": iso.notna().map({True: "country_column",
                                                                False: "unresolved"})})
        else:
            loc_col = next(c for c in df.columns if "city" in c or "location" in c)
            iso, method = _resolve_death_locations(df[loc_col])
            out = pd.DataFrame({"date": df["date"], "location": df[loc_col],
                                "country_raw": df[loc_col].astype(str)
                                .str.split(r"\s+-\s+").str[-1].str.strip(),
                                "iso3": iso, "iso3_method": method})
        out["cause_raw"] = df["cause of death"].astype("string").str.strip()
        out["sheet"] = name
        frames.append(out)
    df = pd.concat(frames, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["year"] = df["date"].dt.year
    # one row = one death; identical rows are several deaths in one incident, kept
    return df


def _fetch_us_deaths(refresh: bool) -> pd.DataFrame:
    scfg = CFG["sources"]["outcomes"]["us_deaths"]
    url, dest = scfg["url"], RAW / "outcomes_us_deaths.html"
    content, status = _download(url, dest, refresh)
    manual = [p for p in _manual(scfg["manual_glob"])
              if p not in (dest, US_DEATHS_TIDY) and p.suffix.lower() in (".xlsx", ".csv")]
    if not manual:
        _log_vintage("outcome_us_deaths", dest.name, url, status,
                     note="domain blocks scripted access; manual drop needed in data/raw "
                          f"matching {scfg['manual_glob']} (.xlsx or .csv)")
        return pd.DataFrame()
    frames = [_parse_us_deaths_xlsx(p) if p.suffix.lower() == ".xlsx" else pd.read_csv(p)
              for p in manual]
    df = pd.concat(frames, ignore_index=True)
    log_unmatched("outcome_us_deaths", df["location"], df["iso3"], UNMATCHED)
    df.to_csv(US_DEATHS_TIDY, index=False)
    methods = df["iso3_method"].value_counts().to_dict()
    _log_vintage("outcome_us_deaths", manual[0].name, url, "MANUAL", len(df),
                 f"{df['date'].min():%Y-%m-%d} to {df['date'].max():%Y-%m-%d}",
                 note=f"scripted fetch {status}; country resolution {methods}")
    return df


def _is_label(cell: str) -> bool:
    c = cell.strip()
    return bool(c) and not re.fullmatch(r"[\d.,]+", c)


def _read_consular_csv(content: bytes) -> pd.DataFrame:
    """One annual consular CSV -> long rows (name, category_raw, value_raw).

    Layouts vary by year: 2023-24 put a title row ('2024,,,') above 'Country,...';
    2019-21 use the year itself as the first header cell; 2022 puts a row of column
    numbers ('2022,1,2,3,...') above the real header, whose first cell is blank. The
    header is the first row where most cells are text labels, not numbers.
    """
    text = content.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    hdr = next(i for i, r in enumerate(rows)
               if len(r) > 2 and sum(_is_label(c) for c in r[1:]) >= (len(r) - 1) / 2)
    header, seen = ["name"], {}
    for i, h in enumerate(rows[hdr][1:], start=1):
        h = h.strip() or f"unnamed_{i}"
        seen[h] = seen.get(h, 0) + 1
        header.append(h if seen[h] == 1 else f"{h}__{seen[h]}")
    body = [(r + [""] * len(header))[:len(header)] for r in rows[hdr + 1:]
            if r and r[0].strip()]
    wide = pd.DataFrame(body, columns=header)
    long = wide.melt(id_vars="name", var_name="category_raw", value_name="value_raw")
    long["value_raw"] = long["value_raw"].str.strip()
    return long[long["value_raw"] != ""]


def _fetch_uk_consular(refresh: bool) -> pd.DataFrame:
    scfg = CFG["sources"]["outcomes"]["uk_consular"]
    coll_dest = RAW / "outcomes_uk_consular_collection.json"
    content, status = _download(scfg["api"], coll_dest, refresh)
    if content is None:
        _log_vintage("outcome_uk_consular", coll_dest.name, scfg["api"], status)
        return pd.DataFrame()
    docs = json.loads(content)["links"]["documents"]
    frames = []
    for year in scfg["years"]:
        # one publication per year; skip the partial "January to August 2020" FCO release
        pubs = [d for d in docs if str(year) in d["title"] and "consular data" in d["title"]
                and "January to August" not in d["title"]]
        dest = RAW / f"outcomes_uk_consular_{year}.csv"
        if not pubs:
            _log_vintage("outcome_uk_consular", dest.name, scfg["collection"], "MISSING",
                         note="no publication found in collection")
            continue
        pub_dest = RAW / f"outcomes_uk_consular_{year}_publication.json"
        pc, _ = _download(pubs[0]["api_url"], pub_dest, refresh)
        atts = json.loads(pc)["details"].get("attachments", []) if pc else []
        annual = [a for a in atts if re.search(r"annual|whole year|consolidated",
                                               a.get("title") or "", re.I)]
        if not annual:
            _log_vintage("outcome_uk_consular", dest.name, pubs[0]["web_url"], "MISSING",
                         note="no annual attachment in publication")
            continue
        c, st = _download(annual[0]["url"], dest, refresh)
        if c is None:
            _log_vintage("outcome_uk_consular", dest.name, annual[0]["url"], st)
            continue
        df = _read_consular_csv(c)
        df.insert(0, "year", year)
        frames.append(df)
        _log_vintage("outcome_uk_consular", dest.name, annual[0]["url"], st,
                     df["name"].nunique(), json.loads(pc).get("public_updated_at"),
                     note=f"{df['category_raw'].nunique()} categories; "
                          "counts <5 published as '<5' (censored)")
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    # "Anguilla (Country)" etc.: the suffix marks posts reported at country level
    out["name"] = out["name"].str.replace(r"\s*\(Country\)\s*$", "", regex=True).str.strip()
    # '<5' = suppressed small count (censored); '#N/A' = not reported (missing, not 0)
    out["censored"] = out["value_raw"].str.startswith("<")
    out["count"] = pd.to_numeric(out["value_raw"].str.replace(",", ""), errors="coerce")
    out.loc[out["censored"], "count"] = pd.NA
    out = _with_iso3(out, "outcome_uk_consular")
    out.to_csv(TIDY["outcome_uk_consular"], index=False)
    return out


def fetch_outcomes(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """US deaths-abroad table and UK consular files -> data/raw/outcomes_*."""
    return {"outcome_us_deaths": _fetch_us_deaths(refresh),
            "outcome_uk_consular": _fetch_uk_consular(refresh)}


# --------------------------------------------------------------------------- indicators

def _wb_get(path: str, dest: Path, refresh: bool, **params) -> tuple[list, str, str | None]:
    base = CFG["sources"]["indicators"]["worldbank"]["api"]
    content, status = _download(f"{base}/{path}", dest, refresh,
                                format="json", per_page=20000, **params)
    if content is None:
        return [], status, None
    j = json.loads(content)
    if not isinstance(j, list) or len(j) < 2 or j[1] is None:
        return [], f"ERROR (API: {str(j)[:120]})", None
    return j[1], status, j[0].get("lastupdated")


def fetch_indicators(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """World Bank homicide, road-death, political-stability and voice-and-accountability
    series, and country metadata with capital coordinates -> data/raw/."""
    wb = CFG["sources"]["indicators"]["worldbank"]
    out = {}
    # country metadata: separates real economies from aggregates; region + income group
    dest = RAW / "indicators_wb_countries.json"
    rows, st, _ = _wb_get("country", dest, refresh)
    meta = pd.DataFrame([{
        "iso3": r["id"], "name": r["name"], "region": r["region"]["value"],
        "income_group": r["incomeLevel"]["value"],
        "is_aggregate": r["region"]["id"] == "NA",
        "capital_lat": float(r["latitude"]) if r.get("latitude") else None,
        "capital_lon": float(r["longitude"]) if r.get("longitude") else None,
    } for r in rows])
    meta.to_csv(TIDY["wb_countries"], index=False)
    _log_vintage("wb_countries", dest.name, f"{wb['api']}/country", st, len(meta))
    out["wb_countries"] = meta
    agg_iso = set(meta.loc[meta["is_aggregate"], "iso3"])
    agg_names = set(meta.loc[meta["is_aggregate"], "name"])

    for key in ("homicide", "road_deaths", "political_stability", "voice_accountability",
                "population", "tourism_arrivals", "tourism_receipts"):
        code = wb[key]
        source = wb.get("sources", {}).get(key, 2)
        dest = RAW / f"indicators_wb_{key}.json"
        rows, st, updated = _wb_get(f"country/all/indicator/{code}", dest, refresh,
                                    date=wb["date_range"], source=source)
        df = pd.DataFrame([{
            "iso3": r["countryiso3code"] or None, "name": r["country"]["value"],
            "year": int(r["date"]), "value": r["value"],
        } for r in rows])
        n_agg = 0
        if not df.empty:
            # keep observed values for real economies/territories only; WDI returns income
            # groups with a blank ISO3, so aggregates are dropped by code and by name
            is_agg = df["iso3"].isin(agg_iso) | df["name"].isin(agg_names)
            n_agg = int(is_agg.sum())
            df = df[~is_agg & df["value"].notna()]
            df = _with_iso3(df, f"indicator_{key}")   # name-maps blank ISO3s (WGI)
            df.to_csv(TIDY[f"indicator_{key}"], index=False)
        _log_vintage(f"indicator_{key}", dest.name,
                     f"{wb['api']}/country/all/indicator/{code}?source={source}", st,
                     len(df), updated,
                     note=f"window {wb['date_range']}; {n_agg} aggregate rows dropped")
        out[f"indicator_{key}"] = df
    return out


UCDP_TYPES = {1: "state", 2: "nonstate", 3: "onesided"}


def fetch_conflict(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """UCDP GED events -> deaths per country, year and violence type (data/raw/).

    Events are attributed to the country where they happened (GED `country`), so
    cross-border conflicts are split by actual location rather than guessed. Only the
    country-year-type sums are kept in the tidy file; the zip is cached as downloaded.
    """
    g = CFG["sources"]["indicators"]["ucdp_ged"]
    dest = RAW / f"indicators_ucdp_ged{g['version'].replace('.', '')}.zip"
    content, st = _download(g["url"], dest, refresh)
    if content is None:
        _log_vintage("indicator_conflict", dest.name, g["url"], st)
        return {"indicator_conflict": pd.DataFrame()}
    ev = pd.read_csv(dest, usecols=["year", "type_of_violence", "country", "adm_1", "best",
                                    "latitude", "longitude", "date_start"], low_memory=False)
    # GED files Gaza and West Bank events under Israel; the advisories rate them
    # separately (PSE), so attribute them by first-level region
    pal = (ev["country"] == "Israel") & ev["adm_1"].isin(["Gaza Strip", "West Bank"])
    ev.loc[pal, "country"] = "Palestine"
    agg = (ev.groupby(["country", "year", "type_of_violence"], as_index=False)["best"].sum()
           .rename(columns={"country": "name", "best": "deaths"}))
    agg["type"] = agg["type_of_violence"].map(UCDP_TYPES)
    agg = _with_iso3(agg.drop(columns="type_of_violence"), "indicator_conflict")
    agg.to_csv(TIDY["indicator_conflict"], index=False)
    # event-level slice of the configured window (for regional spillover in Phase 2)
    y0, y1 = g["window"]
    iso_of = agg.drop_duplicates("name").set_index("name")["iso3"]
    w = ev[ev["year"].between(y0, y1)].rename(columns={"best": "deaths"})
    w = w.assign(iso3=w["country"].map(iso_of))[["iso3", "year", "latitude", "longitude",
                                                 "deaths"]]
    w.to_csv(TIDY["indicator_conflict_events"], index=False)
    # country-month-type sums from the window start on (recency-weighted feature, Phase 2)
    m = ev[ev["year"] >= y0].copy()
    m["month"] = pd.to_datetime(m["date_start"], errors="coerce").dt.month
    mon = (m.groupby(["country", "year", "month", "type_of_violence"], as_index=False)["best"].sum()
           .rename(columns={"best": "deaths"}))
    mon["type"] = mon["type_of_violence"].map(UCDP_TYPES)
    mon["iso3"] = mon["country"].map(iso_of)
    mon[["iso3", "year", "month", "type", "deaths"]].to_csv(TIDY["indicator_conflict_monthly"], index=False)
    _log_vintage("indicator_conflict", dest.name, g["url"], st, len(ev),
                 f"GED {g['version']}, {int(ev['year'].min())}-{int(ev['year'].max())}",
                 note="events summed to country-year-type; absent country = 0 deaths")
    return {"indicator_conflict": agg}


def fetch_conflict_candidate(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """UCDP Candidate events (provisional, monthly) -> deaths per country, month and
    violence type. Same attribution rules as fetch_conflict (Gaza and West Bank -> PSE)."""
    files = CFG["sources"]["indicators"]["ucdp_candidate"]["files"]
    parts = []
    for f in files:
        dest = RAW / f"indicators_ucdp_candidate_{f['version'].replace('.', '')}.csv"
        content, st = _download(f["url"], dest, refresh)
        if content is None:
            _log_vintage("indicator_conflict_candidate", dest.name, f["url"], st)
            continue
        ev = pd.read_csv(dest, low_memory=False)
        ev["date"] = pd.to_datetime(ev["date_start"], errors="coerce")
        ev = ev.assign(year=ev["date"].dt.year, month=ev["date"].dt.month)
        pal = (ev["country"] == "Israel") & ev["adm_1"].isin(["Gaza Strip", "West Bank"])
        ev.loc[pal, "country"] = "Palestine"
        parts.append(ev[["country", "year", "month", "type_of_violence", "best"]])
        _log_vintage("indicator_conflict_candidate", dest.name, f["url"], st, len(ev),
                     f"UCDP Candidate {f['version']} ({f['covers']})",
                     note="provisional; recency check and caveats only")
    if not parts:
        return {"indicator_conflict_candidate": pd.DataFrame()}
    ev = pd.concat(parts, ignore_index=True)
    agg = (ev.groupby(["country", "year", "month", "type_of_violence"], as_index=False)["best"].sum()
           .rename(columns={"country": "name", "best": "deaths"}))
    agg["type"] = agg["type_of_violence"].map(UCDP_TYPES)
    agg = _with_iso3(agg.drop(columns="type_of_violence"), "indicator_conflict_candidate")
    agg.to_csv(TIDY["indicator_conflict_candidate"], index=False)
    return {"indicator_conflict_candidate": agg}


def fetch_who(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """WHO GHO modelled estimates (both sexes, per 100k) -> iso3, year, value."""
    g = CFG["sources"]["indicators"]["who_gho"]
    out = {}
    for key in ("homicide", "road_deaths"):
        code = g[key]
        url, dest = f"{g['api']}/{code}", RAW / f"indicators_who_{key}.json"
        content, st = _download(url, dest, refresh)
        name = f"indicator_who_{key}"
        if content is None:
            _log_vintage(name, dest.name, url, st)
            out[name] = pd.DataFrame()
            continue
        rows = [r for r in json.loads(content)["value"]
                if r.get("SpatialDimType") == "COUNTRY" and r.get("Dim1") == "SEX_BTSX"]
        d = pd.DataFrame({"iso3": [r["SpatialDim"] for r in rows],
                          "year": [r["TimeDim"] for r in rows],
                          "value": [r["NumericValue"] for r in rows]}).dropna()
        d.to_csv(TIDY[name], index=False)
        _log_vintage(name, dest.name, url, st, len(d),
                     f"WHO GHO {code}, {int(d['year'].min())}-{int(d['year'].max())}",
                     note="modelled estimates, both sexes")
        out[name] = d
    return out


def fetch_inform(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """INFORM Risk Index: natural-hazard exposure and its components (0-10) per iso3."""
    g = CFG["sources"]["indicators"]["inform"]
    dest = RAW / g["file"]
    content, st = _download(g["url"], dest, refresh)
    if content is None:
        _log_vintage("indicator_inform", dest.name, g["url"], st)
        return {"indicator_inform": pd.DataFrame()}
    sheet = next(s for s in pd.ExcelFile(dest).sheet_names if s.startswith("INFORM Risk") and "(a-z)" in s)
    raw = pd.read_excel(dest, sheet, header=1).iloc[1:]       # row 2 holds the 0-10 units
    keep = {"ISO3": "iso3", "INFORM RISK": "inform_risk", "HAZARD & EXPOSURE": "hazard_exposure",
            "Natural": "natural", "Earthquake": "earthquake", "River Flood": "river_flood",
            "Tsunami": "tsunami", "Tropical Cyclone": "tropical_cyclone", "Drought": "drought"}
    d = raw[[k for k in keep if k in raw.columns]].rename(columns=keep).dropna(subset=["iso3"])
    for c in d.columns[1:]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d.to_csv(TIDY["indicator_inform"], index=False)
    _log_vintage("indicator_inform", dest.name, g["url"], st, len(d), f"INFORM Risk {g['version']}",
                 note="natural-hazard exposure is context only")
    return {"indicator_inform": d}


ENTRY_SCORE = {"visa free": 0, "eta": 1, "e-visa": 1, "visa on arrival": 1,
               "visa required": 2, "no admission": 3, "covid ban": 3}


def fetch_entry(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Passport Index: entry requirement for the three issuers' passports -> difficulty
    0 visa-free, 1 visa on arrival / e-visa / travel authorisation, 2 visa required in
    advance, 3 no admission. A number of days means visa-free; -1 is the own country."""
    g = CFG["sources"]["indicators"]["passport_index"]
    dest = RAW / g["file"]
    content, st = _download(g["url"], dest, refresh)
    if content is None:
        _log_vintage("indicator_entry", dest.name, g["url"], st)
        return {"indicator_entry": pd.DataFrame()}
    d = pd.read_csv(dest)
    d = d[d["Passport"].isin(g["passports"].values())].copy()
    req = d["Requirement"].astype(str).str.strip().str.lower()
    d["entry_requirement"] = req.where(~req.str.fullmatch(r"\d+"), "visa free")
    d["entry_difficulty"] = d["entry_requirement"].map(ENTRY_SCORE)
    unknown = d.loc[d["entry_difficulty"].isna() & (req != "-1"), "entry_requirement"].unique()
    issuer = {v: k for k, v in g["passports"].items()}
    out = d.assign(issuer=d["Passport"].map(issuer))[
        ["issuer", "Destination", "entry_requirement", "entry_difficulty"]].rename(
        columns={"Destination": "iso3"})
    out = out[req != "-1"]
    out.to_csv(TIDY["indicator_entry"], index=False)
    _log_vintage("indicator_entry", dest.name, g["url"], st, len(out),
                 f"Passport Index dataset ({g['repo']}), repo updated 2026-02",
                 note="unmapped requirements: " + (", ".join(unknown) if len(unknown) else "none"))
    return {"indicator_entry": out}


# --------------------------------------------------------------------------- perception

def _tidy_gallup(wide: pd.DataFrame) -> pd.DataFrame:
    """Wide 'LOI_<report year>' columns -> long rows.

    Gallup's Global Safety Report for year Y publishes World Poll fieldwork from Y-1
    (140 countries in the 2023 survey, 144 in 2024, 140 in 2025), so survey_year =
    report_year - 1. Index is 0-100, higher = more secure (opposite sign to risk).
    """
    wide = wide.rename(columns={wide.columns[0]: "name"})
    long = wide.melt(id_vars="name", var_name="column", value_name="law_order_index")
    long["report_year"] = long["column"].str.extract(r"(\d{4})", expand=False).astype(int)
    long["survey_year"] = long["report_year"] - 1
    long = long.dropna(subset=["law_order_index"])
    return long[["name", "report_year", "survey_year", "law_order_index"]]


def fetch_perception(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Gallup and Numbeo perceived-safety data -> data/raw/."""
    pcfg = CFG["sources"]["perception"]
    out = {}
    # Numbeo: scrape the country ranking table
    url, dest = pcfg["numbeo"]["url"], RAW / "perception_numbeo.html"
    content, st = _download(url, dest, refresh)
    if content is None:
        _log_vintage("perception_numbeo", dest.name, url, st)
        out["perception_numbeo"] = pd.DataFrame()
    else:
        soup = BeautifulSoup(content.decode("utf-8", errors="replace"), "html.parser")
        df = _html_table(soup.find("table", id="t2"))
        df.columns = [c.strip() for c in df.columns]
        df = df.rename(columns={"Country": "name", "Crime Index": "crime_index",
                                "Safety Index": "safety_index"})
        df = df[["name", "crime_index", "safety_index"]]
        df[["crime_index", "safety_index"]] = df[["crime_index", "safety_index"]].astype(float)
        # Numbeo defines Safety = 100 - Crime; if so, keep one so it is not double-counted
        gap = (df["crime_index"] + df["safety_index"] - 100).abs().max()
        note = "crowd-sourced; soft perception proxy"
        if gap < 0.05:
            df = df.drop(columns="safety_index")
            note += "; safety_index dropped (= 100 - crime_index)"
        df = _with_iso3(df, "perception_numbeo")
        df.to_csv(TIDY["perception_numbeo"], index=False)
        title = soup.title.get_text(strip=True) if soup.title else None
        _log_vintage("perception_numbeo", dest.name, url, st, len(df), title, note=note)
        out["perception_numbeo"] = df

    # Gallup: published as PDFs; no scriptable endpoint. Use a manual CSV drop if present.
    tidy = TIDY["perception_gallup"]
    files = [p for p in _manual(pcfg["gallup"]["manual_glob"])
             if p.suffix.lower() == ".csv" and p != tidy]
    if files:
        df = pd.concat([_tidy_gallup(pd.read_csv(p)) for p in files], ignore_index=True)
        df = _with_iso3(df, "perception_gallup")
        df.to_csv(tidy, index=False)
        per_year = df.groupby("survey_year").size()
        _log_vintage("perception_gallup", files[0].name, "manual drop", "MANUAL",
                     df["name"].nunique(),
                     f"reports {df['report_year'].min()}-{df['report_year'].max()}",
                     note="Law and Order Index composite only (no item scores); "
                          f"countries per survey year {per_year.to_dict()}")
    else:
        df = pd.DataFrame()
        _log_vintage("perception_gallup", "perception_gallup.csv", "manual drop",
                     "MANUAL NEEDED",
                     note="Gallup Law and Order data is PDF-only; drop a CSV in data/raw "
                          f"matching {pcfg['gallup']['manual_glob']}")
    out["perception_gallup"] = df
    return out


# --------------------------------------------------------------------------- coverage

def build_coverage(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Coverage table from the iso3 column every tidy table already carries.

    Writes data/interim/coverage_matrix.csv (one row per ISO3, one boolean per source)
    and reports/findings/coverage_table.csv. The country universe is the World Bank list
    of economies (aggregates excluded); territories outside it are counted separately.
    """
    meta = tables["wb_countries"]
    universe = set(meta.loc[~meta["is_aggregate"], "iso3"])
    unmatched = pd.read_csv(UNMATCHED) if UNMATCHED.exists() else pd.DataFrame(
        columns=["source", "name"])
    present: dict[str, set] = {}
    summary = []
    for src, df in tables.items():
        if src == "wb_countries":
            continue
        ok = df is not None and not df.empty
        codes = set(df["iso3"].dropna()) if ok else set()
        name_col = "country_raw" if src == "outcome_us_deaths" else "name"
        present[src] = codes
        summary.append({"source": src, "records": len(df) if ok else 0,
                        "unique_names": df[name_col].nunique() if ok else 0,
                        "matched_iso3": len(codes),
                        "unmatched": int((unmatched["source"] == src).sum()),
                        "in_universe": len(codes & universe)})

    all_codes = sorted(universe | set().union(*present.values()))
    matrix = pd.DataFrame({"iso3": all_codes})
    matrix["in_wb_universe"] = matrix["iso3"].isin(universe)
    for src, codes in present.items():
        matrix[src] = matrix["iso3"].isin(codes)
    matrix = matrix.merge(meta[["iso3", "name", "region", "income_group"]], on="iso3",
                          how="left")
    INTERIM.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(INTERIM / "coverage_matrix.csv", index=False)

    cov = pd.DataFrame(summary)
    cov["universe_share"] = (cov["in_universe"] / len(universe)).round(3)
    vint = pd.read_csv(VINTAGE)
    status = vint.groupby("source")["status"].agg(lambda s: ", ".join(sorted(set(s))))
    cov["status"] = cov["source"].map(status)
    REPORTS.mkdir(parents=True, exist_ok=True)
    cov.to_csv(REPORTS / "coverage_table.csv", index=False)
    return cov


def run_all(refresh: bool = False) -> pd.DataFrame:
    RAW.mkdir(parents=True, exist_ok=True)
    tables: dict[str, pd.DataFrame] = {}
    for fn in (fetch_advisories, fetch_outcomes, fetch_indicators, fetch_conflict,
               fetch_conflict_candidate, fetch_who, fetch_inform, fetch_entry, fetch_perception):
        tables.update(fn(refresh=refresh))
    return build_coverage(tables)


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print(run_all().to_string(index=False))
