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
from travel_risk.data.ingest import read_tidy

CFG = load_config()
FCFG = CFG["features"]
INTERIM = resolve("interim", CFG)
PROCESSED = resolve("processed", CFG)
REPORTS = resolve("reports", CFG)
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
    tags = us["risk_tags"].fillna("").str.get_dummies(sep=";").add_prefix("us_tag_")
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
    out = []
    for key in ("homicide", "road_deaths", "political_stability"):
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
    return pd.concat(out, axis=1)


def _conflict_rates() -> pd.DataFrame:
    """UCDP organized-violence deaths per 100k: mean annual deaths over the configured
    window / latest population. GED is global, so a country with a population and no
    events gets 0 (a real zero), not missing."""
    g = CFG["sources"]["indicators"]["ucdp_ged"]
    y0, y1 = g["window"]
    pop = (read_tidy("indicator_population").dropna(subset=["iso3", "value"])
           .sort_values("year").groupby("iso3")["value"].last())
    ev = read_tidy("indicator_conflict").dropna(subset=["iso3"])
    ev = ev[ev["year"].between(y0, y1)]
    deaths = (ev.pivot_table(index="iso3", columns="type", values="deaths", aggfunc="sum")
              .reindex(index=pop.index, columns=["state", "nonstate", "onesided"])
              .fillna(0) / (y1 - y0 + 1))
    deaths["total"] = deaths.sum(axis=1)
    for iso in ev["iso3"].unique():
        if iso not in pop.index:
            _note("conflict_no_population", iso, "UCDP events but no population; no rate")
    rates = deaths.div(pop, axis=0) * 1e5
    return rates.add_prefix("ind_conflict_")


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
            m.loc[iso] = {**vals, "name": None, "is_wb_economy": False}
            _note("manual_meta", iso, f"region/income set by hand: {vals}")
    return m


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


def build_indices():
    """Return the two standardized risk indices (serious counted, perceived nuisance)."""
    raise NotImplementedError   # Phase 5


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    t = clean()
    f = encode(t)
    print(t.shape, f.shape)
