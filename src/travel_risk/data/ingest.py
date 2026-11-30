"""Phase 1 ingestion: pull every source into data/raw (cache, log vintage).

Sources and access (see config.yaml):
  advisories: Canada JSON (numeric 0-3), US RSS/XML (+ risk tags), UK gov.uk pages (text)
  outcomes:   US deaths-abroad HTML table (scrape + stitch), UK consular files (CSV)
  indicators: World Bank API (homicide, road deaths, political stability)
  perception: Gallup reports (manual PDF extraction), Numbeo scrape

Every fetcher writes the untouched download plus a tidy CSV (one row per source country,
names as published) to data/raw, and records a row in data/raw/vintage.csv. Downloads are
cached: an existing raw file is reused unless refresh=True.

If a domain is blocked, the fetcher records status BLOCKED, looks for a manual drop in
data/raw (config `manual_glob`), and carries on instead of failing silently.
"""
from __future__ import annotations

import csv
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

_session = requests.Session()
_session.headers["User-Agent"] = CFG["http"]["user_agent"]


# --------------------------------------------------------------------------- helpers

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


# --------------------------------------------------------------------------- advisories

def _fetch_canada(refresh: bool) -> pd.DataFrame:
    url = CFG["sources"]["advisories"]["canada"]["url"]
    dest = RAW / "advisories_canada.json"
    content, status = _download(url, dest, refresh)
    if content is None:
        _log_vintage("advisory_canada", dest.name, url, status)
        return pd.DataFrame()
    j = json.loads(content)
    rows = [{
        "source_code": v.get("country-iso"),
        "name": v.get("country-eng"),
        "advisory_state": v.get("advisory-state"),
        "advisory_text": (v.get("eng") or {}).get("advisory-text"),
        "has_regional_advisory": v.get("has-regional-advisory"),
        "date_published": (v.get("date-published") or {}).get("date"),
    } for v in j["data"].values()]
    df = pd.DataFrame(rows)
    df.to_csv(RAW / "advisories_canada.csv", index=False)
    gen = (j.get("metadata", {}).get("generated") or {}).get("date")
    _log_vintage("advisory_canada", dest.name, url, status, len(df), gen)
    return df


_US_TITLE = re.compile(r"^(?P<name>.+?)\s*-\s*Level\s*(?P<level>[1-4])\s*:\s*(?P<label>.+)$")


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
        # risk tags are the bold words in the opening "due to ..." paragraph
        first_p = desc.split("</p>", 1)[0]
        tags = [t.strip(" ,.").lower() for t in re.findall(r"<b>(.*?)</b>", first_p, re.S)]
        rows.append({
            "title": title,
            "name": m["name"].strip() if m else title,
            "level": int(m["level"]) if m else None,
            "risk_tags": ";".join(t for t in tags if t),
            "pub_date": item.findtext("pubDate"),
            "link": item.findtext("link"),
            "description_html": desc,
        })
    df = pd.DataFrame(rows)
    df.to_csv(RAW / "advisories_us.csv", index=False)
    chan = root.find("channel")
    _log_vintage("advisory_us", dest.name, url, status, len(df),
                 chan.findtext("pubDate") if chan is not None else None,
                 note=f"{df['level'].isna().sum()} items without a parsable level")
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
            "alert_status": ";".join(det.get("alert_status") or []),
            "public_updated_at": d.get("public_updated_at"),
            "reviewed_at": det.get("reviewed_at"),
            "fetch_status": st,
        })
    df = pd.DataFrame(rows)
    df.to_csv(RAW / "advisories_uk.csv", index=False)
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

US_DEATHS_TIDY = RAW / "outcomes_us_deaths_tidy.csv"


def _resolve_death_locations(loc: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Resolve the country of each row of the historical US deaths sheet.

    The archive sheet has one 'Location' string per death ('Kabul -  Afghanistan'), but
    about a third of rows give only a city or province ('Tijuana - Baja California').
    Rows are grouped by reporting embassy, so neighbouring countries interleave
    (Barbados with the Eastern Caribbean, Israel with the Palestinian territories), and a
    blind forward-fill would misassign them. Resolution, in order:
      1. parsed:   the last ' - ' segment (or the whole string) is a country name
      2. city:     the first segment matches a city already resolved elsewhere to
                   exactly one country
      3. block:    the nearest resolved rows above and below agree on one country
    Anything else stays NaN (method 'unresolved') and is logged.
    """
    s = loc.astype("string").str.replace("¬?", "", regex=False).str.strip()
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

    # residuals sit mostly at block edges, between two posts' blocks. Accept an ISO 3166-2
    # subdivision match (name unique to one country, right-most segment first) only if it
    # equals the nearest resolved country above or below: a gazetteer hit alone is too
    # noisy ('Northern Region', 'Murcia' in the Philippines).
    sub = _subdivision_lookup()
    def _by_sub(parts):
        hits = [sub[p.strip().lower()] for p in reversed(parts) if p.strip().lower() in sub]
        return hits[0] if hits else None
    need = iso.isna() & segs.notna()
    by_sub = segs[need].map(_by_sub).dropna()
    ok = (by_sub == above[by_sub.index]) | (by_sub == below[by_sub.index])
    by_sub = by_sub[ok]
    fill = by_sub.index
    iso[fill], method[fill] = by_sub[fill], "subdivision"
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
        cols = {c: str(c).strip().lower() for c in df.columns}
        df = df.rename(columns=cols)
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
    df.to_csv(US_DEATHS_TIDY, index=False)
    methods = df["iso3_method"].value_counts().to_dict()
    _log_vintage("outcome_us_deaths", manual[0].name, url, "MANUAL", len(df),
                 f"{df['date'].min():%Y-%m-%d} to {df['date'].max():%Y-%m-%d}",
                 note=f"scripted fetch {status}; country resolution {methods}")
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


def _read_consular_csv(content: bytes) -> pd.DataFrame:
    """Annual consular CSVs vary by year: some put a title row ('2024,,,') above a
    'Country,...' header, others (2019) use the year itself as the first header cell.
    The header is the first row where most cells are filled; column 0 is the country.
    Category columns differ across years (Oct-2023 rebase); harmonizing is Phase 2."""
    text = content.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    hdr = next(i for i, r in enumerate(rows)
               if len(r) > 2 and sum(bool(c.strip()) for c in r) >= len(r) / 2)
    header, seen = [], {}
    for i, h in enumerate(rows[hdr]):
        h = h.strip() or f"unnamed_{i}"
        seen[h] = seen.get(h, 0) + 1
        header.append(h if seen[h] == 1 else f"{h}__{seen[h]}")
    body = [r[:len(header)] for r in rows[hdr + 1:] if r and r[0].strip()]
    df = pd.DataFrame(body, columns=header).rename(columns={header[0]: "name"})
    return df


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
        _log_vintage("outcome_uk_consular", dest.name, annual[0]["url"], st, len(df),
                     json.loads(pc).get("public_updated_at"),
                     note="counts <5 published as '<5' (censored)")
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not out.empty:
        out.to_csv(RAW / "outcomes_uk_consular.csv", index=False)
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
    """World Bank homicide, road-death, and political-stability series -> data/raw/."""
    wb = CFG["sources"]["indicators"]["worldbank"]
    out = {}
    # country metadata: separates real economies from aggregates; region + income group
    dest = RAW / "indicators_wb_countries.json"
    rows, st, _ = _wb_get("country", dest, refresh)
    meta = pd.DataFrame([{
        "iso3": r["id"], "name": r["name"], "region": r["region"]["value"],
        "income_group": r["incomeLevel"]["value"],
        "is_aggregate": r["region"]["id"] == "NA",
    } for r in rows])
    meta.to_csv(RAW / "indicators_wb_countries.csv", index=False)
    _log_vintage("wb_countries", dest.name, f"{wb['api']}/country", st, len(meta))
    out["wb_countries"] = meta

    for key in ("homicide", "road_deaths", "political_stability"):
        code = wb[key]
        source = wb.get("sources", {}).get(key, 2)
        dest = RAW / f"indicators_wb_{key}.json"
        rows, st, updated = _wb_get(f"country/all/indicator/{code}", dest, refresh,
                                    date=wb["date_range"], source=source)
        df = pd.DataFrame([{
            "iso3": r["countryiso3code"] or None, "name": r["country"]["value"],
            "year": int(r["date"]), "value": r["value"],
        } for r in rows])
        if not df.empty:
            df.to_csv(RAW / f"indicators_wb_{key}.csv", index=False)
        _log_vintage(f"indicator_{key}", dest.name,
                     f"{wb['api']}/country/all/indicator/{code}?source={source}", st,
                     int(df["value"].notna().sum()) if not df.empty else 0, updated,
                     note=f"window {wb['date_range']}")
        out[f"indicator_{key}"] = df
    return out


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
    return long.drop(columns="column")[["name", "report_year", "survey_year",
                                        "law_order_index"]]


def fetch_perception(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Gallup and Numbeo perceived-safety data -> data/raw/."""
    pcfg = CFG["sources"]["perception"]
    out = {}
    # Numbeo: scrape the country ranking table (Crime Index, Safety Index)
    url, dest = pcfg["numbeo"]["url"], RAW / "perception_numbeo.html"
    content, st = _download(url, dest, refresh)
    if content is None:
        _log_vintage("perception_numbeo", dest.name, url, st)
        out["perception_numbeo"] = pd.DataFrame()
    else:
        soup = BeautifulSoup(content.decode("utf-8", errors="replace"), "html.parser")
        table = soup.find("table", id="t2")
        df = _html_table(table)
        df.columns = [c.strip() for c in df.columns]
        df = df.rename(columns={"Country": "name"})
        df = df[[c for c in df.columns if c in ("name", "Crime Index", "Safety Index")]]
        df.to_csv(RAW / "perception_numbeo.csv", index=False)
        title = soup.title.get_text(strip=True) if soup.title else None
        _log_vintage("perception_numbeo", dest.name, url, st, len(df), title,
                     note="crowd-sourced; soft perception proxy")
        out["perception_numbeo"] = df

    # Gallup: published as PDFs; no scriptable endpoint. Use a manual CSV drop if present.
    tidy = RAW / "perception_gallup_tidy.csv"
    files = [p for p in _manual(pcfg["gallup"]["manual_glob"])
             if p.suffix.lower() == ".csv" and p != tidy]
    if files:
        df = pd.concat([_tidy_gallup(pd.read_csv(p)) for p in files], ignore_index=True)
        df.to_csv(tidy, index=False)
        per_year = df.dropna(subset=["law_order_index"]).groupby("survey_year").size()
        _log_vintage("perception_gallup", files[0].name, "manual drop", "MANUAL",
                     df["name"].nunique(),
                     f"reports {df['report_year'].min()}-{df['report_year'].max()}",
                     note="Law and Order Index composite only (no item or sex split); "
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
    """Map every source to ISO3, log unmatched names, and return the coverage table.

    Writes data/interim/coverage_matrix.csv (one row per ISO3, one boolean per source)
    and reports/findings/coverage_table.csv. The country universe is the World Bank list
    of economies (aggregates excluded); territories outside it are counted separately.
    """
    meta = tables["wb_countries"]
    universe = set(meta.loc[~meta["is_aggregate"], "iso3"])
    aggregates = set(meta.loc[meta["is_aggregate"], "iso3"])
    agg_names = set(meta.loc[meta["is_aggregate"], "name"])
    present: dict[str, set] = {}
    summary = []
    for src, df in tables.items():
        if src == "wb_countries":
            continue
        if df is None or df.empty:
            present[src] = set()
            summary.append({"source": src, "records": 0, "unique_names": 0,
                            "matched_iso3": 0, "unmatched": 0, "in_universe": 0})
            continue
        if src == "outcome_us_deaths":
            # country already resolved row by row in the parser; log what stayed unresolved
            d = df.copy()
            unmatched = log_unmatched(src, d["location"], d["iso3"], UNMATCHED)
            present[src] = set(d["iso3"].dropna())
            summary.append({"source": src, "records": len(df),
                            "unique_names": d["country_raw"].nunique(),
                            "matched_iso3": len(present[src]), "unmatched": len(unmatched),
                            "in_universe": len(present[src] & universe)})
            continue
        if src == "perception_gallup":
            df = df.dropna(subset=["law_order_index"])
        d = df[~df["name"].astype(str).str.strip().isin(NON_COUNTRY)].copy()
        if src.startswith("indicator_"):
            # WDI returns some aggregates (income groups) with a blank ISO3; drop by name
            d = d[d["value"].notna() & ~d["name"].isin(agg_names)]
            # trust the API's ISO3 where given; name-map only the blank ones (WGI)
            iso = d["iso3"].copy()
            need = iso.isna()
            iso[need] = to_iso3(d.loc[need, "name"])
            d["iso3"] = iso
            d = d[~d["iso3"].isin(aggregates)]
            names = d["name"]
        else:
            if src == "advisory_canada":
                # name first, Canada's two-letter code as fallback
                iso = to_iso3(d["name"]).fillna(to_iso3(d["source_code"]))
            else:
                iso = to_iso3(d["name"])
            d["iso3"] = iso
            names = d["name"]
        unmatched = log_unmatched(src, names, d["iso3"], UNMATCHED)
        codes = set(d["iso3"].dropna())
        present[src] = codes
        summary.append({"source": src, "records": len(df),
                        "unique_names": names.nunique(),
                        "matched_iso3": len(codes), "unmatched": len(unmatched),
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
    for fn in (fetch_advisories, fetch_outcomes, fetch_indicators, fetch_perception):
        tables.update(fn(refresh=refresh))
    return build_coverage(tables)


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print(run_all().to_string(index=False))
