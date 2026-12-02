"""How reliable are each country's figures? (extension)

Per country and measure: how old the figure is, how it was produced, and how much it rests
on. A rule-based rating (High / Medium / Low) summarizes it. The rules follow the checks
made in Phases 1-3 and 9: stale homicide values, modeled road deaths, missing perception
surveys, tiny populations (volatile per-100k rates), thin US death samples, and the number
of risk measures missing.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from travel_risk.models import train as t

MAJOR, MINOR = "major", "minor"


def _population() -> pd.Series:
    from travel_risk.data.ingest import read_tidy
    p = read_tidy("indicator_population").dropna(subset=["iso3", "value"])
    return p.sort_values("year").groupby("iso3")["value"].last()


def rate(majors: int, minors: int, n_missing: int) -> str:
    """Low: too little data, two serious problems, or one serious plus three or more minor
    ones. Medium: one serious problem or two or more minor ones. High: otherwise."""
    if n_missing >= 3 or majors >= 2 or (majors == 1 and minors >= 3):
        return "Low"
    if majors == 1 or minors >= 2:
        return "Medium"
    return "High"


def assess(a: pd.DataFrame | None = None) -> dict:
    """iso3 -> {"rating": High|Medium|Low, "items": [{"measure", "note", "severity"}]}.
    `a` defaults to the places all three issuers rate."""
    a = t.load() if a is None else a
    pop = _population()
    from travel_risk.data.ingest import read_tidy
    who = (read_tidy("indicator_who_homicide").dropna(subset=["iso3", "value"])
           .sort_values("year").groupby("iso3")["value"].last())
    from travel_risk.analysis.harm_mix import death_mix
    dm = death_mix()
    out = {}
    for iso, r in a.iterrows():
        items = []
        add = lambda m, n, s: items.append({"measure": m, "note": n, "severity": s})
        # homicide
        if pd.isna(r["ind_homicide"]):
            extra = (f" An older figure ({r['ind_homicide_stale']:.1f} per 100,000, before 2013) "
                     "exists but is too old to use.") if pd.notna(r["ind_homicide_stale"]) else ""
            add("Murder rate", "No murder rate from 2013 or later is available, so murder is left "
                "out of this country's measured danger." + extra, MAJOR)
        elif str(r.get("ind_homicide_source", "")).startswith("WHO"):
            add("Murder rate", f"No recent official figure; this is a WHO model estimate "
                f"({int(r['ind_homicide_year'])}), scaled to match UN-recorded rates "
                "elsewhere. Treat it as approximate.", MINOR)
        elif r["ind_homicide_year"] <= 2017:
            add("Murder rate", f"The latest murder rate is from {int(r['ind_homicide_year'])}; "
                "it may not reflect current conditions.", MAJOR)
        elif r["ind_homicide_year"] <= 2019:
            add("Murder rate", f"The latest murder rate is from {int(r['ind_homicide_year'])}.", MINOR)
        # official figures from governments rated authoritarian: they report lower murder
        # rates than WHO estimates (median 0.71 vs 0.91 in free countries, rerun Phase 12)
        va = r.get("ind_voice_accountability")
        if (str(r.get("ind_homicide_source", "")) == "UNODC" and pd.notna(va) and va < -1
                and iso in who.index and who[iso] > 0 and r["ind_homicide"] < 0.5 * who[iso]):
            add("Murder rate", f"The official figure ({r['ind_homicide']:.1f} per 100,000) comes from "
                f"a government the World Bank rates as authoritarian, and is less than half WHO's "
                f"estimate ({who[iso]:.1f}). Such figures may undercount; murder rates carry little "
                "weight in the warnings, so this barely changes the results.", MINOR)
        # road deaths: WHO modeled estimates
        if pd.isna(r["ind_road_deaths"]):
            add("Road deaths", "No road-death estimate is available.", MAJOR)
        else:
            yr = int(r["ind_road_deaths_year"])
            nxt = a.loc[a.index != iso, "ind_road_deaths"].max()
            if r["ind_road_deaths"] > 1.3 * nxt:
                add("Road deaths", f"The road-death estimate ({r['ind_road_deaths']:.0f} per 100,000) is "
                    f"far above every other country (next highest: {nxt:.0f}). It is a WHO "
                    "estimate and drives much of this place's result; treat it with caution.", MAJOR)
            if yr < 2019:
                add("Road deaths", f"The road-death estimate is from {yr}.", MINOR)
            if r["income_group"] in ("Low income", "Lower middle income"):
                add("Road deaths", "Road deaths are a WHO estimate; where death registration is "
                    "incomplete, as in many lower-income countries, they rest largely on a "
                    "statistical model rather than counted deaths.", MINOR)
        # small population
        if iso in pop.index and pop[iso] < 100_000:
            add("Population", f"Only about {pop[iso]:,.0f} people live here, so a few deaths swing "
                "every per-100,000 rate; treat the rates as rough.", MAJOR)
        elif iso in pop.index and pop[iso] < 1_000_000:
            add("Population", f"About {pop[iso]:,.0f} people live here, so per-100,000 rates can "
                "jump from year to year.", MINOR)
        # perception
        n_p = int(r["perceived_n"]) if pd.notna(r["perceived_n"]) else 0
        if n_p == 0:
            add("Perceived danger", "No survey or crowd-sourced safety rating covers this place.", MINOR)
        elif n_p == 1:
            add("Perceived danger", "Perceived danger rests on a single source (Gallup or Numbeo, "
                "not both).", MINOR)
        # conflict: global event data, reliable for zero vs. non-zero; note small countries
        # US deaths mix
        if iso in dm.index and dm.at[iso, "n_deaths"] < 30:
            add("How Americans died", f"The cause-of-death mix rests on only "
                f"{int(dm.at[iso, 'n_deaths'])} US deaths (2002-2023), so its shares are rough.", MINOR)
        # tourism
        if pd.notna(r.get("ind_tourism_year")) and r["ind_tourism_year"] < 2019:
            add("Tourism", f"Tourism figures are from {int(r['ind_tourism_year'])}.", MINOR)
        # overall coverage
        n_missing = int(t.design(a.loc[[iso]], "risk").isna().sum(axis=1).iloc[0])
        if n_missing >= 3:
            add("Coverage", f"{n_missing} of the 5 risk measures are missing; there is not enough "
                "data to judge the warnings here.", MAJOR)
        majors = sum(i["severity"] == MAJOR for i in items)
        minors = sum(i["severity"] == MINOR for i in items)
        rating = rate(majors, minors, n_missing)
        out[iso] = {"rating": rating, "items": items, "n_missing": n_missing}
    return out


def summary(rel: dict | None = None) -> pd.DataFrame:
    """How many places fall in each rating, and how often each issue occurs."""
    rel = assess() if rel is None else rel
    rows = [{"iso3": k, "rating": v["rating"], "measure": i["measure"], "severity": i["severity"]}
            for k, v in rel.items() for i in (v["items"] or [{"measure": None, "severity": None}])]
    d = pd.DataFrame(rows)
    return d.dropna(subset=["measure"]).groupby(["measure", "severity"]).iso3.nunique().rename("places").reset_index()


def coverage_table() -> pd.DataFrame:
    """Per measure: places with a value, latest year range, and how the figure is produced."""
    a = t.load()
    spec = [("Murder rate (UNODC; WHO estimate where missing)", "ind_homicide", "ind_homicide_year",
             "Police or public-health records compiled by UNODC (2018+); otherwise WHO's modelled "
             "estimate, calibrated to UNODC"),
            ("Road deaths (WHO)", "ind_road_deaths", "ind_road_deaths_year",
             "WHO estimate; counted deaths where registration is good, modeled elsewhere"),
            ("War and conflict deaths (UCDP)", "ind_conflict_total", None,
             "Every reported organized-violence event, coded from news and reports; monthly, "
             "recency-weighted, January 2021 to October 2026 (2026 provisional)"),
            ("Political stability (World Bank WGI)", "ind_political_stability", "ind_political_stability_year",
             "Composite of expert and survey ratings"),
            ("Voice and accountability (World Bank WGI)", "ind_voice_accountability", "ind_voice_accountability_year",
             "Composite of expert and survey ratings"),
            ("Perceived danger (Gallup, Numbeo)", "perceived_index", None,
             "Gallup: national household survey; Numbeo: self-selected online respondents"),
            ("Tourism arrivals (UN Tourism via World Bank)", "ind_tourism_arrivals", "ind_tourism_year",
             "Border or accommodation counts reported by each country; latest 2015-2019")]
    rows = []
    for name, col, ycol, how in spec:
        have = a[col].notna()
        yrs = a.loc[have, ycol] if ycol else None
        rows.append({"measure": name, "places_with_value": int(have.sum()), "of": len(a),
                     "years": (f"{int(yrs.min())}-{int(yrs.max())}" if yrs is not None and len(yrs) else
                               ("2021-2026" if "conflict" in col else "2023-2026 surveys" if "perceived" in col else "")),
                     "median_year": (int(np.median(yrs)) if yrs is not None and len(yrs) else None),
                     "how_produced": how})
    return pd.DataFrame(rows)
