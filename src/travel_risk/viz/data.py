"""Phase 11: the dashboard's data layer (no Streamlit import, so it is testable).

build() gathers what the dashboard shows into four small files under data/processed/
(the app reads only these, so it never touches the score cache or refits a model):

  dashboard_countries.csv   one row per rated place: ratings, regional flags, the two
                            Phase 5 axes, the measured profile, archetype, US risk tags
  dashboard_divergence.csv  Phase 9: per issuer x place, actual vs expected level in the
                            harm / full / extended lenses, residuals, label
  dashboard_consensus.csv   Phase 9: mean harm residual over the three issuers
  dashboard_mix.csv         Phase 10: US cause-of-death mix and each issuer's text mix
                            over the five fatal categories (long form)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from travel_risk.config import load_config, resolve

CFG = load_config()
PROCESSED = resolve("processed", CFG)
REPORTS = resolve("reports", CFG)
FILES = {k: PROCESSED / f"dashboard_{k}.csv"
         for k in ["countries", "divergence", "consensus", "mix"]}

ISSUERS = {"canada": "Canada", "us": "US", "uk": "UK"}
LEVEL_COL = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}
# common 0-3 scale (Phase 2), wording per issuer
LEVEL_TEXT = {
    "canada": ["Normal precautions", "High degree of caution", "Avoid non-essential travel",
               "Avoid all travel"],
    "us": ["Level 1: normal precautions", "Level 2: increased caution", "Level 3: reconsider",
           "Level 4: do not travel"],
    "uk": ["No FCDO warning", "Warnings for parts only", "All but essential travel",
           "All travel (whole country)"],
}
# measured profile shown per country: column, label, + = more danger?
PROFILE = [
    ("ind_homicide", "Homicide per 100k", True),
    ("ind_road_deaths", "Road deaths per 100k", True),
    ("ind_conflict_total", "Conflict deaths per 100k", True),
    ("perceived_index", "Perceived danger (index)", True),
    ("ind_political_stability", "Political stability (WGI)", False),
    ("ind_voice_accountability", "Voice and accountability (WGI)", False),
    ("ind_conflict_nearby", "Conflict deaths nearby (per year)", True),
]
# World Bank names -> the names readers expect
DISPLAY_NAMES = {
    "Bahamas, The": "The Bahamas", "Brunei Darussalam": "Brunei", "Cote d'Ivoire": "Côte d'Ivoire",
    "Congo, Dem. Rep.": "DR Congo", "Congo, Rep.": "Republic of the Congo", "Curacao": "Curaçao",
    "Egypt, Arab Rep.": "Egypt", "Micronesia, Fed. Sts.": "Micronesia", "Gambia, The": "The Gambia",
    "Hong Kong SAR, China": "Hong Kong", "Iran, Islamic Rep.": "Iran", "Kyrgyz Republic": "Kyrgyzstan",
    "St. Kitts and Nevis": "Saint Kitts and Nevis", "Korea, Rep.": "South Korea", "Lao PDR": "Laos",
    "St. Lucia": "Saint Lucia", "Macao SAR, China": "Macao", "Naoero": "Nauru",
    "Korea, Dem. People's Rep.": "North Korea", "West Bank and Gaza": "Palestine (West Bank and Gaza)",
    "Russian Federation": "Russia", "Somalia, Fed. Rep.": "Somalia",
    "Sao Tome and Principe": "São Tomé and Príncipe", "Slovak Republic": "Slovakia",
    "Sint Maarten (Dutch part)": "Sint Maarten", "Syrian Arab Republic": "Syria", "Turkiye": "Türkiye",
    "St. Vincent and the Grenadines": "Saint Vincent and the Grenadines", "Venezuela, RB": "Venezuela",
    "Viet Nam": "Vietnam", "Yemen, Rep.": "Yemen",
}


def display_name(name: str) -> str:
    return DISPLAY_NAMES.get(name, name)


CATEGORY_TEXT = {"road": "Road", "violence": "Violence", "terrorism_conflict":
                 "Terrorism / conflict", "drowning": "Drowning", "disaster": "Disaster"}


def build() -> dict[str, pd.DataFrame]:
    """Assemble and save the dashboard tables from the phase outputs."""
    from travel_risk.analysis import harm_mix as h
    from travel_risk.models import interpret, train
    a = train.load()
    arch = pd.read_csv(PROCESSED / "archetypes.csv", index_col="iso3",
                       keep_default_na=False, na_values=[""])
    tags = [c for c in a.columns if c.startswith("us_tag_")]
    cols = (["name", "region", "income_group", "ca_level", "us_level", "uk_level",
             "ca_regional", "uk_regional", "serious_index", "perceived_index"]
            + [c for c, _, _ in PROFILE if c != "perceived_index"])
    c = a[cols].join(arch[["archetype", "uncertain"]])
    c["name"] = c["name"].map(display_name)
    c["archetype"] = c["archetype"].fillna("No archetype (too little data)")
    c["us_tags"] = a[tags].apply(
        lambda r: ", ".join(t.replace("us_tag_", "").replace("_", " ")
                            for t in tags if r[t] is True or r[t] == 1), axis=1)
    c.index.name = "iso3"

    div = pd.read_csv(interpret.DIVERGENCE, keep_default_na=False, na_values=[""])
    keep = ["issuer", "iso3", "actual", "expected_harm", "expected_full", "expected_extended",
            "resid_harm", "resid_full", "resid_extended", "resid_harm_check", "check_agrees",
            "extended_explains", "label", "n_missing"]
    div = div[[k for k in keep if k in div.columns]]

    con = interpret.consensus(pd.read_csv(interpret.DIVERGENCE, keep_default_na=False,
                                          na_values=[""]))
    con["name"] = con["name"].map(display_name)

    dm = h.death_mix()
    tm = h.text_mix(h.chunk_tags())
    rows = [dm[h.CATS].stack().rename("share").reset_index()
            .rename(columns={"level_1": "category", "cat": "category"})
            .assign(source="US deaths", n=dm["n_deaths"].reindex(dm.index).repeat(len(h.CATS))
                    .to_numpy())]
    for issuer, t in tm.groupby(level="issuer"):
        t = t.droplevel("issuer")
        t = t[t["n_chunks"] > 0]
        rows.append(t[h.CATS].stack().rename("share").reset_index()
                    .rename(columns={"level_1": "category", "cat": "category"})
                    .assign(source=f"{ISSUERS[issuer]} text",
                            n=t["n_chunks"].repeat(len(h.CATS)).to_numpy()))
    mix = pd.concat(rows, ignore_index=True)
    mix.columns = ["iso3", "category", "share", "source", "n"]

    out = {"countries": c.reset_index(), "divergence": div, "consensus": con, "mix": mix}
    PROCESSED.mkdir(parents=True, exist_ok=True)
    for k, v in out.items():
        v.to_csv(FILES[k], index=False)
    return out


def outside_countries() -> pd.DataFrame:
    """The countries table (same columns as build()'s) for places rated by one or two
    issuers with enough data: shown with full profiles, never in pooled statistics."""
    from travel_risk.analysis import clustering
    from travel_risk.models import interpret
    a = interpret.outside_places()
    tags = [c for c in a.columns if c.startswith("us_tag_")]
    cols = (["name", "region", "income_group", "ca_level", "us_level", "uk_level",
             "ca_regional", "uk_regional", "serious_index", "perceived_index"]
            + [c for c, _, _ in PROFILE if c != "perceived_index"])
    c = a[cols].copy()
    c["name"] = c["name"].map(display_name)
    c["region"] = c["region"].str.strip()
    c["archetype"] = clustering.assign(a).reindex(c.index).fillna("No archetype (too little data)")
    c["uncertain"] = False
    c["us_tags"] = a[tags].apply(
        lambda r: ", ".join(t.replace("us_tag_", "").replace("_", " ")
                            for t in tags if r[t] is True or r[t] == 1), axis=1)
    c.index.name = "iso3"
    return c.reset_index()


def percentiles_against(reference: pd.DataFrame, places: pd.DataFrame) -> pd.DataFrame:
    """Danger percentiles of `places` measured against the rated `reference` places."""
    out = pd.DataFrame(index=places["iso3"])
    for col, _, more_is_worse in PROFILE:
        ref = reference[col].dropna().to_numpy()
        sign = 1 if more_is_worse else -1
        out[col] = [((sign * ref) <= sign * v).mean() * 100 if pd.notna(v) else np.nan
                    for v in places[col]]
    return out


def load() -> dict[str, pd.DataFrame]:
    """Read the dashboard tables (run build() first)."""
    kw = dict(keep_default_na=False, na_values=[""])
    return {k: pd.read_csv(f, **kw) for k, f in FILES.items()}


def percentiles(countries: pd.DataFrame) -> pd.DataFrame:
    """Each profile measure as a 0-100 danger percentile among rated places (100 = most
    dangerous; political stability and voice & accountability are flipped)."""
    out = pd.DataFrame(index=countries["iso3"])
    for col, _, more_is_worse in PROFILE:
        x = countries.set_index("iso3")[col]
        out[col] = (x if more_is_worse else -x).rank(pct=True) * 100
    return out
