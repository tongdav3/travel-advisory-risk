"""Phases 2 and 5: clean, harmonize, encode, and build the modeling table + indices.

clean():         map the three advisory scales to a common 0-3 ordinal; join all sources
                 on ISO3; treat UK counts of 5 or fewer as censored, not zero.
encode():        ordinal-encode advisory levels; one-hot or target-encode region and
                 World Bank income group; log-transform skewed rate indicators.
build_indices(): z-standardize WITHIN each tier and build two indices, a serious counted
                 axis and a perceived nuisance axis, each a standardized mean of its
                 measures. Use PCA only to check that each axis is coherent, not to weight it.

Counted and perceived measures are standardized within their own tier and never blended.

Column prefixes in the country table (one row per ISO3):
  ca_, us_, uk_   advisory level (0-3), regional flag, US risk tags
  ind_            objective per-100k / index predictors (+ _year of the value used)
  usd_            US deaths abroad (counted tier): totals and cause shares
  ukc_            UK consular counts (counted tier): pooled 2019-2024, censored bounds
  per_            perceived tier (Gallup, Numbeo)
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from travel_risk.config import load_config, resolve
from travel_risk.data.ingest import RAW, read_tidy

CFG = load_config()
FCFG = CFG["features"]
INTERIM = resolve("interim", CFG)
PROCESSED = resolve("processed", CFG)
REPORTS = resolve("reports", CFG)
FIGURES = resolve("figures", CFG)
COUNTRY_TABLE = PROCESSED / "country_table.csv"
FEATURES = PROCESSED / "features.csv"
DECISIONS = REPORTS / "02_merge_log.csv"

_log: list[dict] = []


def _note(step: str, iso3: str | None, detail: str) -> None:
    """Record a cleaning decision that touched specific countries (written to reports)."""
    _log.append({"step": step, "iso3": iso3, "detail": detail})


# --------------------------------------------------------------------------- advisories

UK_WHOLE_AAT = "avoid_all_travel_to_whole_country"
UK_WHOLE_AABE = "avoid_all_but_essential_travel_to_whole_country"


def uk_level(alert_status: str | float) -> tuple[int, bool]:
    """Map an FCDO alert_status string to (level 0-3, regional flag).

    3 = advise against all travel to the whole country
    2 = against all but essential travel to the whole country
    1 = warnings for parts of the country only
    0 = no FCDO travel warning
    The UK has no national 'take extra care' tier, so UK 0 covers what Canada splits into
    0 (normal) and 1 (high caution) when Canada has no regional advisory.
    """
    s = set(str(alert_status).split(";")) if isinstance(alert_status, str) else set()
    regional = any(x.endswith("_to_parts") for x in s)
    if UK_WHOLE_AAT in s:
        return 3, regional
    if UK_WHOLE_AABE in s:
        return 2, regional
    return (1 if regional else 0), regional


def _collapse(df: pd.DataFrame, issuer: str, level_col: str) -> pd.DataFrame:
    """One row per ISO3: several source entries -> the strictest (max) level, logged."""
    dup = df[df["iso3"].duplicated(keep=False)]
    for iso, g in dup.groupby("iso3"):
        _note("advisory_many_to_one", iso,
              f"{issuer}: {', '.join(f'{n}={l}' for n, l in zip(g['name'], g[level_col]))}"
              f" -> {g[level_col].max()} ({FCFG['advisory_many_to_one']})")
    agg = {c: "max" for c in df.columns if c != "iso3"}
    agg["name"] = "first"
    return df.groupby("iso3", as_index=False).agg(agg)


def _advisories() -> pd.DataFrame:
    ca = read_tidy("advisory_canada").dropna(subset=["iso3"])
    ca = ca.assign(ca_level=ca["advisory_state"].astype(int),
                   ca_regional=ca["has_regional_advisory"].astype(bool))
    for src, targets in FCFG["advisory_copy"]["canada"].items():
        row = ca[ca["iso3"] == src]
        for t in targets:
            if t not in set(ca["iso3"]):
                ca = pd.concat([ca, row.assign(iso3=t)], ignore_index=True)
                _note("advisory_copy", t, f"canada: '{row['name'].iloc[0]}' "
                                          f"(level {row['ca_level'].iloc[0]}) copied from {src}")
    ca = _collapse(ca[["iso3", "name", "ca_level", "ca_regional"]], "canada", "ca_level")

    us = read_tidy("advisory_us").dropna(subset=["iso3", "level"])
    us["us_level"] = us["level"].astype(int) - 1          # 1-4 -> 0-3
    tags = us["risk_tags"].fillna("").str.get_dummies(sep=";")
    tags = tags.drop(columns=[""], errors="ignore").add_prefix("us_tag_")   # untagged = blank
    us = pd.concat([us[["iso3", "name", "us_level"]], tags.astype(bool)], axis=1)
    us = _collapse(us, "us", "us_level")                   # tags: any entry (max of bool)

    uk = read_tidy("advisory_uk").dropna(subset=["iso3"])
    mapped = uk["alert_status"].map(uk_level)
    uk["uk_level"] = mapped.str[0]
    uk["uk_regional"] = mapped.str[1]
    uk = _collapse(uk[["iso3", "name", "uk_level", "uk_regional"]], "uk", "uk_level")

    adv = (ca.rename(columns={"name": "name_ca"})
           .merge(us.rename(columns={"name": "name_us"}), on="iso3", how="outer")
           .merge(uk.rename(columns={"name": "name_uk"}), on="iso3", how="outer"))
    tag_cols = [c for c in adv.columns if c.startswith("us_tag_")]
    # a missing US advisory means no tags known, not 'tag absent'
    adv[tag_cols] = adv[tag_cols].astype("boolean").where(adv["us_level"].notna())
    return adv


# --------------------------------------------------------------------------- indicators

def _indicators() -> pd.DataFrame:
    """Latest value per country, no older than indicator_max_age_years before the
    indicator's newest data year; the year used is kept alongside the value."""
    out = [_homicide(), _road_deaths(), _natural_hazard()]
    for key in ("political_stability", "voice_accountability"):
        d = read_tidy(f"indicator_{key}").dropna(subset=["iso3", "value"])
        newest = int(d["year"].max())
        cutoff = newest - FCFG["indicator_max_age_years"]
        latest = d.sort_values("year").groupby("iso3").tail(1)
        stale = latest[latest["year"] < cutoff]
        for _, r in stale.iterrows():
            _note("indicator_stale", r["iso3"],
                  f"{key}: latest value is {int(r['year'])} (< {cutoff}); set missing")
        # stale values are kept apart for a sensitivity check: dropping them is not
        # neutral (it removes Syria, Niger, South Sudan, all at the top advisory level)
        if not stale.empty:
            out.append(stale.set_index("iso3")["value"].rename(f"ind_{key}_stale"))
        latest = latest[latest["year"] >= cutoff]
        out.append(latest.set_index("iso3")[["value", "year"]]
                   .rename(columns={"value": f"ind_{key}", "year": f"ind_{key}_year"}))
    out.append(_conflict_rates())
    out.append(_conflict_nearby())
    out.append(_tourism())
    return pd.concat(out, axis=1)


def _latest(key: str) -> pd.DataFrame:
    """Latest value and year per iso3 of a tidy indicator."""
    d = read_tidy(key).dropna(subset=["iso3", "value"])
    return d.sort_values("year").groupby("iso3").tail(1).set_index("iso3")[["value", "year"]]


def _homicide() -> pd.DataFrame:
    """Murder rate per 100k with its year and source.

    1. UNODC (via the World Bank) when its latest value is from `homicide_unodc_min_year`
       or later;
    2. otherwise WHO's modelled estimate, calibrated to UNODC with a log-log fit on the
       places that have both (WHO runs about 30% higher), so filled places are not biased;
    3. otherwise UNODC within the age cutoff; older values are kept apart as `_stale`.
    """
    un, who = _latest("indicator_homicide"), _latest("indicator_who_homicide")
    min_year = FCFG["homicide_unodc_min_year"]
    cutoff = int(read_tidy("indicator_homicide")["year"].max()) - FCFG["indicator_max_age_years"]
    both = un[un["year"] >= min_year].join(who, rsuffix="_who", how="inner")
    both = both[(both["value"] > 0) & (both["value_who"] > 0)]
    b, a = np.polyfit(np.log(both["value_who"]), np.log(both["value"]), 1)
    _note("homicide_calibration", None, f"log(UNODC) = {a:.3f} + {b:.3f} log(WHO), "
                                         f"n={len(both)} places with UNODC {min_year}+ and WHO")
    out = pd.DataFrame(index=un.index.union(who.index))
    recent = un[un["year"] >= min_year]
    out.loc[recent.index, ["ind_homicide", "ind_homicide_year"]] = recent[["value", "year"]].to_numpy()
    out.loc[recent.index, "ind_homicide_source"] = "UNODC"
    fill = who.index.difference(recent.index)
    est = np.exp(a + b * np.log(who.loc[fill, "value"].clip(lower=0.01)))
    out.loc[fill, "ind_homicide"] = est.to_numpy()
    out.loc[fill, "ind_homicide_year"] = who.loc[fill, "year"].to_numpy()
    out.loc[fill, "ind_homicide_source"] = "WHO estimate (calibrated)"
    rest = un.index.difference(recent.index).difference(fill)
    ok = un.loc[rest][un.loc[rest, "year"] >= cutoff]
    out.loc[ok.index, ["ind_homicide", "ind_homicide_year"]] = ok[["value", "year"]].to_numpy()
    out.loc[ok.index, "ind_homicide_source"] = "UNODC"
    stale = un.loc[rest.difference(ok.index)]
    for iso, r in stale.iterrows():
        _note("indicator_stale", iso, f"homicide: latest UNODC {int(r['year'])}, no WHO estimate; set missing")
    out.loc[stale.index, "ind_homicide_stale"] = stale["value"]
    for c in ["ind_homicide", "ind_homicide_year", "ind_homicide_stale"]:
        out[c] = pd.to_numeric(out[c])
    return out.rename_axis("iso3")


def _road_deaths() -> pd.DataFrame:
    """Road deaths per 100k: WHO's latest modelled estimate (GHO RS_198, 2023), else the
    World Bank copy of the older WHO series within the age cutoff."""
    who, wb = _latest("indicator_who_road_deaths"), _latest("indicator_road_deaths")
    cutoff = int(read_tidy("indicator_road_deaths")["year"].max()) - FCFG["indicator_max_age_years"]
    wb = wb[(wb["year"] >= cutoff) & ~wb.index.isin(who.index)]
    out = pd.concat([who.assign(src="WHO GHO"), wb.assign(src="WHO via World Bank")])
    return out.rename(columns={"value": "ind_road_deaths", "year": "ind_road_deaths_year",
                               "src": "ind_road_deaths_source"}).rename_axis("iso3")


def _natural_hazard() -> pd.DataFrame:
    """INFORM natural-hazard exposure (0-10) and its main components. Context only."""
    d = read_tidy("indicator_inform").dropna(subset=["iso3"]).set_index("iso3")
    cols = ["natural", "earthquake", "river_flood", "tsunami", "tropical_cyclone", "drought"]
    return d[cols].add_prefix("ind_hazard_").rename(columns={"ind_hazard_natural": "ind_natural_hazard"})


def _tourism() -> pd.DataFrame:
    """Tourism volume, explanatory only (never risk, never a per-visit denominator): latest
    pre-pandemic value (2015-2019; the series ends in 2020, which COVID distorts) of
    international arrivals and tourism receipts as a share of exports; arrivals per
    resident (latest population)."""
    out = {}
    for key, name in [("tourism_arrivals", "ind_tourism_arrivals"),
                      ("tourism_receipts", "ind_tourism_receipts_share")]:
        d = read_tidy(f"indicator_{key}").dropna(subset=["iso3", "value"])
        d = d[d["year"].between(2015, 2019)].sort_values("year").groupby("iso3").tail(1)
        out[name] = d.set_index("iso3")["value"]
        if key == "tourism_arrivals":
            out["ind_tourism_year"] = d.set_index("iso3")["year"]
    t = pd.DataFrame(out)
    pop = (read_tidy("indicator_population").dropna(subset=["iso3", "value"])
           .sort_values("year").groupby("iso3")["value"].last())
    t["ind_tourism_per_capita"] = t["ind_tourism_arrivals"] / pop.reindex(t.index)
    t["ind_tourism_arrivals_log"] = np.log10(t["ind_tourism_arrivals"])
    t["ind_tourism_per_capita_log"] = np.log10(t["ind_tourism_per_capita"])
    return t.rename_axis("iso3")


def _conflict_rates() -> pd.DataFrame:
    """UCDP organized-violence deaths per 100k a year, recency-weighted: monthly deaths
    from final GED (from `conflict_weighting.start`) plus provisional UCDP Candidate
    months, each month weighted 0.5 ** (months before the latest / half_life), then
    the weighted monthly mean x 12 / latest population. GED is global, so a country
    with a population and no events gets 0 (a real zero), not missing. The plain
    mean over the configured GED window is kept as `_window` for comparison."""
    g = CFG["sources"]["indicators"]["ucdp_ged"]
    w = FCFG["conflict_weighting"]
    pop = (read_tidy("indicator_population").dropna(subset=["iso3", "value"])
           .sort_values("year").groupby("iso3")["value"].last())
    mon = pd.concat([read_tidy("indicator_conflict_monthly"),
                     read_tidy("indicator_conflict_candidate")[["iso3", "year", "month", "type", "deaths"]]])
    mon = mon.dropna(subset=["iso3", "month"])
    mon = mon[mon["year"] >= w["start"]]
    idx = (mon["year"] * 12 + mon["month"] - 1).astype(int)
    last = int(idx.max())
    months = np.arange(w["start"] * 12, last + 1)
    weight = pd.Series(0.5 ** ((last - months) / w["half_life_months"]), index=months)
    mon = mon.assign(m=idx, wd=mon["deaths"] * idx.map(weight))
    _note("conflict_weighting", None, f"{len(months)} months {w['start']}-01 to "
          f"{last // 12}-{last % 12 + 1:02d}, half-life {w['half_life_months']} months")
    deaths = (mon.pivot_table(index="iso3", columns="type", values="wd", aggfunc="sum")
              .reindex(index=pop.index, columns=["state", "nonstate", "onesided"]).fillna(0)
              / weight.sum() * 12)
    deaths["total"] = deaths.sum(axis=1)
    for iso in mon["iso3"].unique():
        if iso not in pop.index:
            _note("conflict_no_population", iso, "UCDP events but no population; no rate")
    rates = deaths.div(pop, axis=0) * 1e5
    y0, y1 = g["window"]
    ev = read_tidy("indicator_conflict").dropna(subset=["iso3"])
    win = (ev[ev["year"].between(y0, y1)].groupby("iso3")["deaths"].sum().reindex(pop.index).fillna(0)
           / (y1 - y0 + 1) / pop * 1e5)
    rates = rates.add_prefix("ind_conflict_")
    rates["ind_conflict_total_window"] = win
    return rates


def _conflict_nearby() -> pd.DataFrame:
    """Regional spillover: mean annual UCDP conflict deaths in OTHER countries within
    `nearby_km` of the capital (great-circle), over the conflict window. Not a rate: it
    measures how much war is close by, which national conflict deaths cannot show (Gulf
    states next to Iran, Iraq and Yemen record almost none of their own). Places without
    capital coordinates get missing. Sensitivity radii are kept as *_<km>km_log."""
    g = CFG["sources"]["indicators"]["ucdp_ged"]
    y0, y1 = g["window"]
    meta = read_tidy("wb_countries")
    meta = meta[~meta["is_aggregate"]].set_index("iso3")[["capital_lat", "capital_lon"]]
    for iso, vals in (FCFG.get("manual_meta") or {}).items():
        if "capital_lat" in vals:
            meta.loc[iso] = [vals["capital_lat"], vals["capital_lon"]]
    for iso, (lat, lon) in (g.get("capital_override") or {}).items():
        meta.loc[iso] = [lat, lon]
        _note("capital_override", iso, f"capital coordinates set by hand: {lat}, {lon}")
    meta = meta.dropna()
    ev = read_tidy("indicator_conflict_events").dropna(subset=["latitude", "longitude"])
    lat, lon = np.radians(ev["latitude"].to_numpy()), np.radians(ev["longitude"].to_numpy())
    deaths, ev_iso = ev["deaths"].to_numpy(), ev["iso3"].to_numpy()
    radii = [g["nearby_km"], *g["nearby_km_sensitivity"]]
    rows = {}
    for iso, (clat, clon) in meta.iterrows():
        p1, l1 = np.radians(clat), np.radians(clon)
        h = (np.sin((lat - p1) / 2) ** 2
             + np.cos(p1) * np.cos(lat) * np.sin((lon - l1) / 2) ** 2)
        km = 2 * 6371.0 * np.arcsin(np.sqrt(h))
        other = ev_iso != iso
        rows[iso] = [deaths[other & (km <= r)].sum() / (y1 - y0 + 1) for r in radii]
    out = pd.DataFrame.from_dict(rows, orient="index",
                                 columns=["ind_conflict_nearby"]
                                 + [f"_n{r}" for r in g["nearby_km_sensitivity"]])
    for r in g["nearby_km_sensitivity"]:
        out[f"ind_conflict_nearby_{r}km_log"] = np.log1p(out.pop(f"_n{r}"))
    return out.rename_axis("iso3")


# --------------------------------------------------------------------------- US deaths

# Ordered rules: first match wins. Raw labels have ~120 spellings ("Veh. Accid-Auto",
# "Vehicle Accident - Auto", "Drowning-OCEAN", "Homocide").
CAUSE_RULES: list[tuple[str, str]] = [
    ("other_transport", r"train|air accident|maritime"),
    ("road", r"veh|vehic"),
    ("homicide", r"homi|homo"),
    ("terrorism_conflict", r"terror|armed conflict|hostage|execution"),
    ("suicide", r"suicide"),
    ("drowning", r"drown"),
    ("drug_related", r"drug"),
    ("disaster", r"disaster"),
    ("other_accident", r"accid|fall|hiking|mountain|rafting"),
    ("unknown", r"unknown|undetermined|investigation|^other$"),
]
CAUSE_CLASSES = [c for c, _ in CAUSE_RULES]


def classify_cause(label: str | float) -> str:
    s = re.sub(r"[^a-z ]+", " ", str(label).lower()).strip() if isinstance(label, str) else ""
    for cls, pat in CAUSE_RULES:
        if re.search(pat, s):
            return cls
    return "unknown"


def _us_deaths() -> pd.DataFrame:
    d = read_tidy("outcome_us_deaths", parse_dates=["date"])
    d["cause"] = d["cause_raw"].map(classify_cause)
    d.to_csv(INTERIM / "us_deaths_clean.csv", index=False)
    (d.groupby(["cause", "cause_raw"]).size().rename("n").reset_index()
       .to_csv(REPORTS / "02_us_cause_map.csv", index=False))
    win = CFG["sources"]["outcomes"]["us_deaths"]["window"]
    d = d.dropna(subset=["iso3"])
    frames = []
    for tag, (y0, y1) in (("usd", win["primary"]), ("usd18", win["sensitivity"])):
        w = d[d["year"].between(y0, y1)]
        counts = (w.groupby(["iso3", "cause"]).size().unstack("cause", fill_value=0)
                  .reindex(columns=CAUSE_CLASSES, fill_value=0))
        n = counts.sum(axis=1)
        shares = counts.div(n, axis=0).where(n >= win["min_deaths"])
        frames.append(pd.concat([n.rename(f"{tag}_n"),
                                 shares.add_prefix(f"{tag}_share_")], axis=1))
    return pd.concat(frames, axis=1)


# --------------------------------------------------------------------------- UK consular

# Harmonize across the Oct-2023 rebase: measure -> (pre-2023 prefixes, post-2023 category)
UK_MEASURES = {
    "deaths": (("Death > ", "Death in Custody > "), "Deaths"),
    "detentions": (("Arrest/Detention > ",), "Restriction of Freedom / Criminal Offence"),
    "hospitalisations": (("Hospitalisation > ",), "Medical Care Facility"),
    "crime_victims": (("Victim of Crime > ",), "Victim of Crime"),
}


def _uk_measure(cat: str) -> str | None:
    for m, (pre, post) in UK_MEASURES.items():
        if cat == post or cat.startswith(pre):
            return m
    return None


def _uk_consular() -> pd.DataFrame:
    """Pooled 2019-2024 counts per measure as an interval [low, high]; '<5' cells
    contribute uk_censored_bounds. Raw counts are rank-based evidence only (no
    denominator), so the table keeps the bounds and a mid-point for ranking."""
    lo_b, hi_b = FCFG["uk_censored_bounds"]
    k = read_tidy("outcome_uk_consular").dropna(subset=["iso3"])
    k["measure"] = k["category_raw"].map(_uk_measure)
    k = k.dropna(subset=["measure"])
    cens = k["censored"].astype(bool)
    k["low"] = k["count"].fillna(0) + cens * lo_b
    k["high"] = k["count"].fillna(0) + cens * hi_b
    k.to_csv(INTERIM / "uk_consular_clean.csv", index=False)
    yearly = k.assign(censored=cens).groupby(["iso3", "year", "measure"])[
        ["low", "high", "censored"]].sum()
    # continuity across the rebase: do 2022 and 2023 rank countries the same way?
    mid = ((yearly["low"] + yearly["high"]) / 2).unstack("year")
    for m in UK_MEASURES:
        sub = mid.xs(m, level="measure")
        rho = sub[2022].corr(sub[2023], method="spearman")
        _note("uk_rebase_continuity", None, f"{m}: Spearman 2022 vs 2023 = {rho:.2f}")
    pooled = yearly.groupby(["iso3", "measure"]).agg(
        low=("low", "sum"), high=("high", "sum"), censored_cells=("censored", "sum"),
        years=("low", "size"))
    pooled["mid"] = (pooled["low"] + pooled["high"]) / 2
    wide = pooled[["low", "high", "mid", "censored_cells"]].unstack("measure")
    wide.columns = [f"ukc_{m}_{stat}" for stat, m in wide.columns]
    wide["ukc_years"] = pooled["years"].groupby("iso3").max()
    # Raw counts track traveler volume (Phase 3: rho ~0.9 with emergency travel docs).
    # Composition needs no denominator: each measure's share of the four harm counts.
    mids = wide[[f"ukc_{m}_mid" for m in UK_MEASURES]]
    total = mids.sum(axis=1)
    wide["ukc_total_mid"] = total
    enough = total >= FCFG["uk_min_cases"]
    for m in UK_MEASURES:
        wide[f"ukc_{m}_share"] = (wide[f"ukc_{m}_mid"] / total).where(enough)
    return wide


# --------------------------------------------------------------------------- perception

def _perception() -> pd.DataFrame:
    g = read_tidy("perception_gallup").dropna(subset=["iso3"])
    gal = g.groupby("iso3").agg(per_gallup_loi=("law_order_index", "mean"),
                                per_gallup_years=("law_order_index", "size"),
                                per_gallup_latest=("survey_year", "max"))
    n = read_tidy("perception_numbeo").dropna(subset=["iso3"]).set_index("iso3")
    return gal.join(n[["crime_index"]].rename(columns={"crime_index": "per_numbeo_crime"}),
                    how="outer")


# --------------------------------------------------------------------------- assemble

def _meta() -> pd.DataFrame:
    m = read_tidy("wb_countries")
    m = m[~m["is_aggregate"]].copy()
    for c in ("name", "region", "income_group"):
        m[c] = m[c].str.strip()
    m = m.set_index("iso3")[["name", "region", "income_group"]]
    m["is_wb_economy"] = True
    for iso, vals in (FCFG.get("manual_meta") or {}).items():
        if iso not in m.index:
            m.loc[iso] = {"region": vals["region"], "income_group": vals["income_group"],
                          "name": None, "is_wb_economy": False}
            _note("manual_meta", iso, f"region/income set by hand: {vals}")
    return m


REGIONAL_PHRASE = {"avoid all travel": 3, "avoid non-essential travel": 2,
                   "high degree of caution": 1}


def _advisory_detail() -> pd.DataFrame:
    """Per iso3: each issuer's strictest level anywhere in the country (national or any
    regional warning, common 0-3 scale), whether the US says some areas carry more risk
    without naming a level, and each advisory's last-updated date.

    - Canada: regional advisory headings ('<region> - Avoid all travel').
    - US: 'Do not travel to' (3) and 'Reconsider travel to' (2) in the advisory text.
      The 2026 US format often says only 'Some areas have increased risk' and points to
      a map: flagged, level unknown.
    - UK: '..._to_parts' alert statuses (all travel -> 3, all but essential -> 2).
    Dates: US = date the advisory was last reissued; Canada and UK = last edit of any
    kind (often editorial), so they say less about when the level was last reviewed."""
    import json as _json
    ca = read_tidy("advisory_canada").dropna(subset=["iso3"])
    rows = []
    for _, r in ca.iterrows():
        p = RAW / "advisories_canada" / f"{r['source_code']}.json"
        worst, kind = int(r["advisory_state"]), ""
        if p.exists():
            d = _json.loads(p.read_text(encoding="utf-8"))["data"]
            kind = d.get("update-metadata", "")
            heads = re.findall(r'class="AdvisoryContainer RegionalAdv"><h3>([^<]+)</h3>',
                               d["eng"].get("advisories") or "")
            for h in heads:
                for phrase, lv in REGIONAL_PHRASE.items():
                    if phrase in h.lower():
                        worst = max(worst, lv)
        rows.append({"iso3": r["iso3"], "ca_worst": worst, "ca_updated": r["date_published"],
                     "ca_update_type": kind})
    ca = pd.DataFrame(rows)
    for src, targets in FCFG["advisory_copy"]["canada"].items():    # same copies as _advisories
        ca = pd.concat([ca] + [ca[ca["iso3"] == src].assign(iso3=t) for t in targets
                               if t not in set(ca["iso3"])], ignore_index=True)
    ca = ca.groupby("iso3").agg({"ca_worst": "max", "ca_updated": "max", "ca_update_type": "first"})
    us = read_tidy("advisory_us").dropna(subset=["iso3", "level"])
    txt = us["description_html"].fillna("").str.replace(r"<[^>]+>", " ", regex=True)
    us = us.assign(us_worst=np.maximum.reduce([
        us["level"].astype(int) - 1,
        np.where(txt.str.contains(r"(?i)do not travel to"), 3, 0),
        np.where(txt.str.contains(r"(?i)reconsider travel to"), 2, 0)]),
        us_unnamed_areas=txt.str.contains(r"(?i)some areas have increased risk"),
        us_updated=us["pub_date"])
    us = us.groupby("iso3").agg({"us_worst": "max", "us_unnamed_areas": "max", "us_updated": "max"})
    uk = read_tidy("advisory_uk").dropna(subset=["iso3"])
    st = uk["alert_status"].fillna("")
    uk = uk.assign(uk_worst=np.maximum.reduce([
        uk["alert_status"].map(uk_level).str[0],
        np.where(st.str.contains("avoid_all_travel_to_parts"), 3, 0),
        np.where(st.str.contains("avoid_all_but_essential_travel_to_parts"), 2, 0)]),
        uk_updated=uk["public_updated_at"])
    uk = uk.groupby("iso3").agg({"uk_worst": "max", "uk_updated": "max"})
    out = ca.join(us, how="outer").join(uk, how="outer")
    # entry difficulty for each issuer's own passport (Phase 13 proxy for relations)
    e = read_tidy("indicator_entry").dropna(subset=["iso3"])
    ent = e.pivot_table(index="iso3", columns="issuer", values="entry_difficulty", aggfunc="max")
    req = e.pivot_table(index="iso3", columns="issuer", values="entry_requirement", aggfunc="first")
    for i, k in [("canada", "ca"), ("us", "us"), ("uk", "uk")]:
        out[f"{k}_entry"] = ent[i].reindex(out.index) if i in ent else np.nan
        out[f"{k}_entry_req"] = req[i].reindex(out.index) if i in req else np.nan
    return out


def clean() -> pd.DataFrame:
    """Harmonize scales and assemble one country-level table keyed by ISO3.

    Rows: every World Bank economy plus any other ISO3 that has an advisory (flagged
    is_wb_economy=False; territories mostly drop out later for lack of indicators).
    """
    _log.clear()
    INTERIM.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    adv = _advisories().set_index("iso3")
    parts = {"indicators": _indicators(), "us_deaths": _us_deaths(),
             "uk_consular": _uk_consular(), "perception": _perception()}
    meta = _meta()
    rows = meta.index.union(adv.index)
    t = meta.reindex(rows)
    t["is_wb_economy"] = t["is_wb_economy"].fillna(False).astype(bool)
    # names: World Bank first, then whichever advisory issuer named it
    name_cols = ["name_ca", "name_us", "name_uk"]
    t["name"] = t["name"].fillna(adv[name_cols].bfill(axis=1).iloc[:, 0].reindex(rows))
    t = t.join(adv.drop(columns=name_cols))
    det = _advisory_detail()
    t = t.join(det.reindex(t.index))
    for k in ("ca", "us", "uk"):            # worst level only where the issuer rates the place
        t[f"{k}_worst"] = t[f"{k}_worst"].where(t[f"{k}_level"].notna())
    for label, p in parts.items():
        for iso in p.index.difference(t.index):
            _note("orphan_measure", iso, f"{label} data but no advisory and not a WB "
                                         "economy; not in the table")
        t = t.join(p)
    t["n_advisories"] = t[["ca_level", "us_level", "uk_level"]].notna().sum(axis=1)
    t.index.name = "iso3"
    t = t.sort_index()
    t.to_csv(COUNTRY_TABLE)
    pd.DataFrame(_log).to_csv(DECISIONS, index=False)
    return t


def encode(t: pd.DataFrame | None = None) -> pd.DataFrame:
    """Encode categoricals and transform skewed features; return the feature matrix.

    - advisory levels are already ordinal 0-3 integers
    - income group -> ordinal 0-3 (it is ordered); region -> one-hot (unordered)
    - log1p of the right-skewed per-100k rates (raw kept alongside)
    """
    if t is None:
        t = pd.read_csv(COUNTRY_TABLE, index_col="iso3", keep_default_na=False,
                        na_values=[""])
    t = t.copy()
    order = {g: i for i, g in enumerate(FCFG["income_order"])}
    t["income_ord"] = t["income_group"].map(order)
    regions = pd.get_dummies(t["region"], prefix="region", dtype=float)
    regions.columns = [re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_") for c in regions]
    regions = regions.where(t["region"].notna(), axis=0)
    for key in FCFG["log1p"]:
        t[f"ind_{key}_log"] = np.log1p(t[f"ind_{key}"])
    f = pd.concat([t, regions], axis=1)
    f.to_csv(FEATURES)
    return f


# --------------------------------------------------------------------------- indices

INDICES = PROCESSED / "indices.csv"


def _reference(f: pd.DataFrame) -> pd.Series:
    """Standardization population: places rated by all three issuers."""
    return f[["ca_level", "us_level", "uk_level"]].notna().all(axis=1)


def _component_z(f: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """z-score each component (after its sign) against the reference population."""
    ref = _reference(f)
    z = {}
    for col, sign in spec.items():
        x = sign * f[col]
        z[col] = (x - x[ref].mean()) / x[ref].std()
    return pd.DataFrame(z, index=f.index)


def build_indices(f: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return the two standardized risk indices (serious counted, perceived nuisance).

    Each axis is the mean of its components' z-scores, using only components from its own
    tier, with a minimum number of components present (config `indices`). The mean is
    re-standardized so both axes are in SD units of the rated population (0 = typical
    rated place, positive = more risk). The axes are never averaged together.
    """
    if f is None:
        f = pd.read_csv(FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    icfg = CFG["indices"]
    ref = _reference(f)
    out = pd.DataFrame(index=f.index)
    for axis, a in icfg["axes"].items():
        z = _component_z(f, a["components"])
        n = z.notna().sum(axis=1)
        idx = z.mean(axis=1).where(n >= a["min_components"])
        idx = (idx - idx[ref].mean()) / idx[ref].std()
        out = out.join(z.add_prefix(f"{axis}_z_"))
        out[f"{axis}_n"] = n
        out[f"{axis}_index"] = idx
    out.to_csv(INDICES)
    return out


def coherence(f: pd.DataFrame | None = None) -> pd.DataFrame:
    """PCA as a coherence check only (never used to weight an axis).

    Per axis, on the reference places with every component present: share of variance
    on PC1, PC1 loadings (all the same sign = the components measure one thing), and the
    correlation between the equal-weight index and the PC1 score (near 1 = the equal
    weights lose nothing).
    """
    from sklearn.decomposition import PCA
    if f is None:
        f = pd.read_csv(FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    rows = []
    for axis, a in CFG["indices"]["axes"].items():
        z = _component_z(f, a["components"])[_reference(f)].dropna()
        pca = PCA().fit(z)
        load = pd.Series(pca.components_[0], index=z.columns)
        load *= np.sign(load.sum()) or 1
        pc1 = pca.transform(z)[:, 0] * (np.sign(pca.components_[0].sum()) or 1)
        rows.append({"axis": axis, "n_complete": len(z), "components": len(z.columns),
                     "pc1_var_share": round(pca.explained_variance_ratio_[0], 3),
                     "pc2_var_share": round(pca.explained_variance_ratio_[1], 3),
                     "loadings": load.round(3).to_dict(),
                     "same_sign": bool((load > 0).all() or (load < 0).all()),
                     "r_index_vs_pc1": round(float(np.corrcoef(z.mean(axis=1), pc1)[0, 1]), 3)})
    return pd.DataFrame(rows)


def robustness(f: pd.DataFrame | None = None) -> pd.DataFrame:
    """How much does each axis depend on its construction choices?

    Spearman correlation (rated places) between the main index and: each leave-one-
    component-out version; a percentile-rank mean instead of a z mean; and, for the
    serious axis, a version that falls back to stale homicide values (pre-2013).
    """
    from scipy import stats
    if f is None:
        f = pd.read_csv(FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    ref = _reference(f)
    rows = []

    def rho(a, b):
        d = pd.concat([a, b], axis=1)[ref].dropna()
        return round(float(stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])[0]), 3), len(d)

    for axis, a in CFG["indices"]["axes"].items():
        spec = a["components"]
        z = _component_z(f, spec)
        main = z.mean(axis=1).where(z.notna().sum(axis=1) >= a["min_components"])
        for drop in spec:
            alt = z.drop(columns=drop).mean(axis=1)
            r, n = rho(main, alt)
            rows.append({"axis": axis, "variant": f"without {drop}", "rho_with_main": r, "n": n})
        pct = pd.DataFrame({c: (s * f[c])[ref].rank(pct=True).reindex(f.index)
                            for c, s in spec.items()})
        r, n = rho(main, pct.mean(axis=1).where(pct.notna().sum(axis=1) >= a["min_components"]))
        rows.append({"axis": axis, "variant": "percentile-rank mean", "rho_with_main": r, "n": n})
        if axis == "serious":
            g = f.assign(ind_homicide_log=f["ind_homicide_log"].fillna(
                np.log1p(f["ind_homicide_stale"])))
            zs = _component_z(g, spec)
            alt = zs.mean(axis=1).where(zs.notna().sum(axis=1) >= a["min_components"])
            r, n = rho(main, alt)
            rows.append({"axis": axis, "variant": "with stale homicide", "rho_with_main": r,
                         "n": n, "n_with_all_3": int((zs[ref].notna().sum(axis=1) == 3).sum())})
    return pd.DataFrame(rows)


def plot_axes(f: pd.DataFrame | None = None, label_top: int = 14) -> None:
    """The two axes against each other, coloured by the mean of the three ratings."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if f is None:
        f = pd.read_csv(FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    i = pd.read_csv(INDICES, index_col="iso3", keep_default_na=False, na_values=[""])
    a = f.join(i)[_reference(f)].dropna(subset=["serious_index", "perceived_index"])
    lvl = a[["ca_level", "us_level", "uk_level"]].mean(axis=1)
    fig, ax = plt.subplots(figsize=(9, 7))
    sc = ax.scatter(a["serious_index"], a["perceived_index"], c=lvl, cmap="RdYlBu_r",
                    vmin=0, vmax=3, s=36, edgecolor="k", linewidth=0.3)
    fig.colorbar(sc, ax=ax, label="mean advisory level (CA, US, UK; 0-3)")
    # label the places furthest from the origin
    far = (a["serious_index"] ** 2 + a["perceived_index"] ** 2).nlargest(label_top).index
    for iso in far:
        ax.annotate(iso, (a.at[iso, "serious_index"], a.at[iso, "perceived_index"]),
                    fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.axhline(0, color="grey", lw=0.5)
    ax.axvline(0, color="grey", lw=0.5)
    ax.set(xlabel="serious counted index (homicide, road, conflict deaths per 100k; SD units)",
           ylabel="perceived nuisance index (Gallup, Numbeo; SD units)",
           title=f"Two risk axes, never blended (n={len(a)} rated places with both)")
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "05_axes.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    t = clean()
    f = encode(t)
    i = build_indices(f)
    print(t.shape, f.shape, i.shape)
