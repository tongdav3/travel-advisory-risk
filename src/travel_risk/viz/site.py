"""Static, public version of the dashboard for GitHub Pages (docs/).

GitHub Pages serves static files only, so the Streamlit app cannot run there. build()
writes docs/ with:

  index.html               page shell: interactive globe and main findings, country
                           profiles (with caveats explaining gaps), leaderboard, kinds of
                           danger, plain-language methodology, data sources
  assets/data.json         per-country data (compact) + chart templates in light and dark
  assets/site.js           fills the templates in the browser with Plotly.js
  assets/site.css          light/dark styles (follows the system setting, with a toggle)
  assets/plotly.min.js     Plotly.js bundled with the installed plotly package

Chart templates come from viz.charts (the same builders as the dashboard), so styling and
colors are identical; only per-country numbers are stored per country.

Run: python -m travel_risk.viz.site   (after `viz.data.build()`)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import plotly
import plotly.io as pio

from travel_risk.models import interpret
from travel_risk.viz import charts, site_content
from travel_risk.viz import data as vd

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"
TEMPLATE_ISO = "THA"


def _fig(fig) -> dict:
    return json.loads(pio.to_json(fig, validate=False))


def _num(x, nd=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x) \
        else round(float(x), nd)


# plainer labels for a general audience (the Streamlit dashboard keeps the technical ones)
PLAIN = {"Homicide per 100k": "Murder rate (per 100k)",
         "Road deaths per 100k": "Road deaths (per 100k)",
         "Conflict deaths per 100k": "War and conflict deaths (per 100k)",
         "Perceived danger (index)": "How unsafe it feels (index)",
         "Political stability (WGI)": "Political instability (score)",
         "Voice and accountability (WGI)": "Lack of political freedom (score)",
         "Conflict deaths nearby (per year)": "War deaths in nearby countries (per year)"}


def _clean(o):
    """NaN -> null everywhere (NaN is not valid JSON; e.g. territories without a region)."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and np.isnan(o):
        return None
    return o


def _templates(d: dict, dark: bool) -> dict:
    c, div, mix, con = d["countries"], d["divergence"], d["mix"], d["consensus"]
    axes_hl = _fig(charts.axes_scatter(c, TEMPLATE_ISO, dark))
    names = sorted(a for a in c["archetype"].unique() if not a.startswith("No "))
    return {
        "axes_base": _fig(charts.axes_scatter(c, None, dark)),
        "axes_hl_trace": axes_hl["data"][1],
        "profile": _fig(charts.profile_bars(c, TEMPLATE_ISO, dark)),
        "expected": _fig(charts.expected_levels(div, TEMPLATE_ISO, dark)),
        "mix": _fig(charts.mix_bars(mix, TEMPLATE_ISO, dark)),
        "divmap": _fig(charts.divergence_map(con, dark=dark)),
        "archmulti": _fig(charts.archetype_multiples(c, dark)),
        "archmaps": {n: _fig(charts.archetype_map(c, n, dark)) for n in names},
        "inside_ink": charts.INSIDE_INK[dark],
    }


def _country_data(d: dict, countries: pd.DataFrame | None = None,
                  divergence: pd.DataFrame | None = None, pct: pd.DataFrame | None = None) -> dict:
    """Profile data per place. Defaults to the common set; the partly rated places pass
    their own table, estimated gaps and percentiles against the common set."""
    c = (d["countries"] if countries is None else countries).set_index("iso3")
    pct = vd.percentiles(d["countries"]) if pct is None else pct
    div = (d["divergence"] if divergence is None else divergence).set_index(["iso3", "issuer"])
    mix = d["mix"]
    out = {}
    for iso, r in c.iterrows():
        levels = {i: _num(r[vd.LEVEL_COL[i]], 0) for i in vd.ISSUERS}
        prof = []
        for col, label, _ in vd.PROFILE:
            v = r[col]
            raw = "no data" if pd.isna(v) else (f"{v:.2f}" if abs(v) < 10 else f"{v:,.0f}")
            prof.append([PLAIN.get(label, label), _num(pct.at[iso, col], 1), raw])
        exp = {}
        for i in vd.ISSUERS:
            if (iso, i) in div.index:
                e = div.loc[(iso, i)]
                exp[i] = {"actual": _num(e["actual"], 2), "harm": _num(e["expected_harm"], 3),
                          "full": _num(e["expected_full"], 3), "label": e["label"],
                          "check_agrees": str(e.get("check_agrees"))}
        m = mix[mix["iso3"] == iso]
        mixd = None
        if (m["source"] == "US deaths").any():
            rows = [s for s in ["US deaths", "Canada text", "US text", "UK text"]
                    if (m["source"] == s).any()]
            mixd = {"rows": rows, "cats": {}}
            for cat in vd.CATEGORY_TEXT:
                g = m[m["category"] == cat].set_index("source").reindex(rows)
                mixd["cats"][cat] = {"x": [_num(v, 4) for v in g["share"]],
                                     "n": [int(v) if pd.notna(v) else 0 for v in g["n"]]}
        out[iso] = {
            "name": r["name"], "region": r["region"], "income": r["income_group"],
            "archetype": r["archetype"], "uncertain": str(r["uncertain"]) == "True",
            "levels": levels,
            "level_text": {i: charts.level_text(i, r[vd.LEVEL_COL[i]]) for i in vd.ISSUERS},
            "regional": {"canada": str(r["ca_regional"]) == "True",
                         "uk": str(r["uk_regional"]) == "True"},
            "tags": r["us_tags"] if isinstance(r["us_tags"], str) else "",
            "axes": None if pd.isna(r["serious_index"]) or pd.isna(r["perceived_index"])
            else [_num(r["serious_index"]), _num(r["perceived_index"])],
            "profile": prof, "expected": exp, "mix": mixd,
        }
    return out


def _outside_data(d: dict) -> dict:
    """Full profiles for places rated by one or two issuers with enough data, flagged
    `outside` (their gaps are estimated; they are in no statistic or leaderboard)."""
    oc = vd.outside_countries()
    div = interpret.outside_gaps()
    out = _country_data(d, oc, div, vd.percentiles_against(d["countries"], oc))
    for v in out.values():
        v["outside"] = True
    return out


def _consensus_rows(d: dict) -> list:
    con = d["consensus"].copy()
    con = con.reindex(con["mean_resid_harm"].abs().sort_values(ascending=False).index)
    rows = []
    for _, r in con.iterrows():
        rows.append({"iso3": r["iso3"], "name": r["name"],
                     "resid": _num(r["mean_resid_harm"], 2),
                     "resid_check": _num(r.get("mean_resid_harm_check"), 2),
                     "above": int(r["n_above"]), "below": int(r["n_below"]),
                     "levels": [_num(r[f"level_{i}"], 0) for i in ["canada", "us", "uk"]],
                     "labels": [r.get(f"label_{i}", "") for i in ["canada", "us", "uk"]]})
    return rows


def _archetype_table(d: dict) -> list:
    c = d["countries"]
    t = c.groupby("archetype")[["ca_level", "us_level", "uk_level"]].mean().round(2)
    t["places"] = c.groupby("archetype").size()
    return [[a, *[float(v) for v in r[["ca_level", "us_level", "uk_level"]]], int(r["places"])]
            for a, r in t.iterrows()]


def _overview(d: dict) -> dict:
    """Numbers for the overview page, read from the phase outputs so they stay in sync."""
    from scipy import stats
    from travel_risk.models import train
    R = vd.REPORTS
    pool = pd.read_csv(R / "10_pooled.csv")
    pool = pool[pool["text"] == "model"]
    deaths = pool[pool["issuer"] == "us"].set_index("category")["death_share"]
    text = {i: pool[pool["issuer"] == i].set_index("category")["text_share"].round(4).to_dict()
            for i in vd.ISSUERS}
    a = train.load()
    measures = [("ind_political_stability", -1, "Political instability"),
                ("ind_voice_accountability", -1, "Authoritarian rule"),
                ("ind_conflict_total", 1, "War and conflict deaths"),
                ("ind_road_deaths", 1, "Road crash deaths"),
                ("perceived_index", 1, "How unsafe it feels"),
                ("ind_homicide", 1, "Murder rate")]
    lineup = []
    for col, sign, label in measures:
        vals = {}
        for i, lv in vd.LEVEL_COL.items():
            x = a[[col, lv]].dropna()
            vals[i] = round(float(stats.spearmanr(sign * x[col], x[lv])[0]), 3)
        lineup.append({"label": label, **vals, "mean": round(float(np.mean(list(vals.values()))), 3)})
    kap = pd.read_csv(R / "04_pairwise_kappa.csv").set_index("pair")
    lv = a[list(vd.LEVEL_COL.values())]
    cv = pd.read_csv(R / "08_cv_summary.csv")
    ps = cv[cv["model"] == "logit (political stability only)"].set_index("issuer")["qwk"]
    full = cv[cv["model"] == "ordinal logit"].set_index("issuer")["qwk"]
    rd = ["road", "drowning"]
    return {
        "deaths": deaths.round(4).to_dict(), "text": text, "n_places_mix": int(pool["n"].iloc[0]),
        "everyday_deaths": round(float(deaths[rd].sum()), 3),
        "everyday_text": {i: round(float(sum(text[i][c] for c in rd)), 3) for i in vd.ISSUERS},
        "terror_deaths": round(float(deaths["terrorism_conflict"]), 3),
        "terror_text": {i: round(float(text[i]["terrorism_conflict"]), 3) for i in vd.ISSUERS},
        "lineup": lineup,
        "agree": {"canada_us": float(kap.at["Canada-US", "exact_agree"]),
                  "canada_uk": float(kap.at["Canada-UK", "exact_agree"]),
                  "us_uk": float(kap.at["US-UK", "exact_agree"]),
                  "all_three": round(float((lv.nunique(axis=1) == 1).mean()), 3),
                  "uk_lower_than_canada": float(kap.at["Canada-UK", "first_stricter"])},
        "mean_level": {i: round(float(a[c].mean()), 2) for i, c in vd.LEVEL_COL.items()},
        "stability_qwk": {i: round(float(ps[i]), 2) for i in vd.ISSUERS},
        "full_qwk": {i: round(float(full[i]), 2) for i in vd.ISSUERS},
        "n_places": int(len(a)),
        "examples": _examples(d),
    }


# Overview example lists: places both models agree on (Phase 9), each with the plain
# reason the phase notes give. Values (levels, gap) are read from the data.
EXAMPLES = {
    "more": [("BLR", "Political repression; risk of detention"),
             ("PRK", "Detention risk; hostile to all three issuers"),
             ("IRN", "Wrongful detention, political instability"),
             ("LBY", "Political instability"),
             ("RUS", "Wrongful detention, war with Ukraine"),
             ("KWT", "Missile and drone threat in the region (Canada and US)")],
    "less": [("VNM", "Road deaths twice the typical rate"),
             ("MEX", "Cartel violence and homicide"),
             ("MOZ", "Road deaths and conflict"),
             ("ETH", "One of the world's deadliest conflicts"),
             ("MNG", "Road deaths and homicide"),
             ("ZMB", "Road deaths and homicide")],
}


def _examples(d: dict) -> dict:
    con = d["consensus"].set_index("iso3")
    c = d["countries"].set_index("iso3")
    out = {}
    for k, items in EXAMPLES.items():
        rows = [{"iso3": iso, "name": c.at[iso, "name"], "why": why,
                 "gap": _num(con.at[iso, "mean_resid_harm"], 2),
                 "levels": [_num(c.at[iso, vd.LEVEL_COL[i]], 0) for i in vd.ISSUERS]}
                for iso, why in items]
        out[k] = sorted(rows, key=lambda r: -abs(r["gap"]))
    return out


# Every source the project downloaded: (group, dataset, publisher, what it gave us, url(s),
# format, vintage file key or None, terms). Records and dates come from data/raw/vintage.csv.
SOURCES = [
    ("Travel advisories", "Travel Advice and Advisories: country index", "Government of Canada",
     "Advisory level and regional-advisory flag for every country",
     ["https://data.international.gc.ca/travel-voyage/index-alpha-eng.json"],
     "JSON (open-data feed)", "advisories_canada.json", "Open Government Licence - Canada"),
    ("Travel advisories", "Travel Advice and Advisories: country pages", "Government of Canada",
     "Full advisory text (risk, security, disasters and climate sections)",
     ["https://data.international.gc.ca/travel-voyage/cta-cap-{code}.json"],
     "JSON, one file per country", "advisories_canada/*.json", "Open Government Licence - Canada"),
    ("Travel advisories", "Travel Advisories feed", "US Department of State",
     "Advisory level (1-4), risk-indicator tags and full advisory text",
     ["https://travel.state.gov/_res/rss/TAsTWs.xml"],
     "RSS / XML feed", "advisories_us.xml", "US government work (public domain)"),
    ("Travel advisories", "Foreign travel advice: index", "UK Foreign, Commonwealth & Development Office",
     "List of countries and links to each advice page",
     ["https://www.gov.uk/api/content/foreign-travel-advice"],
     "JSON (GOV.UK Content API)", "advisories_uk_index.json", "Open Government Licence v3.0"),
    ("Travel advisories", "Foreign travel advice: country pages", "UK Foreign, Commonwealth & Development Office",
     "Alert status (warnings against travel) and full advice text",
     ["https://www.gov.uk/api/content/foreign-travel-advice/{country}"],
     "JSON (GOV.UK Content API), one file per country", "advisories_uk/*.json",
     "Open Government Licence v3.0"),
    ("Measured danger", "Intentional homicides per 100,000 (UNODC)", "World Bank, World Development Indicators",
     "Murder rate: used when the latest figure is from 2018 or later", ["https://api.worldbank.org/v2/country/all/indicator/VC.IHR.PSRC.P5?source=2"],
     "JSON (World Bank API)", "indicators_wb_homicide.json", "CC BY 4.0"),
    ("Measured danger", "Estimated rates of homicide per 100,000 (VIOLENCE_HOMICIDERATE)", "World Health Organization, Global Health Observatory",
     "Modelled murder rate to 2021, used (scaled to the UN figures) where no recent UN figure exists",
     ["https://ghoapi.azureedge.net/api/VIOLENCE_HOMICIDERATE"], "JSON (WHO GHO OData API)",
     "indicators_who_homicide.json", "WHO terms of use (free with attribution)"),
    ("Measured danger", "Road traffic deaths per 100,000 (WHO)", "World Bank, World Development Indicators",
     "Older copy of WHO's road-death series (to 2019); used only where WHO's 2023 estimate is missing", ["https://api.worldbank.org/v2/country/all/indicator/SH.STA.TRAF.P5?source=2"],
     "JSON (World Bank API)", "indicators_wb_road_deaths.json", "CC BY 4.0"),
    ("Measured danger", "Estimated road traffic death rate per 100,000 (RS_198)", "World Health Organization, Global Health Observatory",
     "Road crash death rate, 2023 estimates",
     ["https://ghoapi.azureedge.net/api/RS_198"], "JSON (WHO GHO OData API)",
     "indicators_who_road_deaths.json", "WHO terms of use (free with attribution)"),
    ("Measured danger", "UCDP Georeferenced Event Dataset, version 26.1", "Uppsala Conflict Data Program",
     "Every organized-violence event (war, non-state conflict, attacks on civilians) with deaths, date and location; final data, 2021-2025",
     ["https://ucdp.uu.se/downloads/ged/ged261-csv.zip"],
     "ZIP containing one CSV (one row per event)", "indicators_ucdp_ged261.zip", "Free to use with citation of UCDP"),
    ("Measured danger", "UCDP Candidate Events Dataset, versions 26.01.26.09 and 26.0.10", "Uppsala Conflict Data Program",
     "Provisional monthly events for January-October 2026 (at most a month's lag); combined with the final data into a recency-weighted war-death rate",
     ["https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_01_26_09.csv",
      "https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_0_10.csv"],
     "CSV (one row per event)", "indicators_ucdp_candidate_26012609.csv, indicators_ucdp_candidate_26010.csv",
     "Free to use with citation of UCDP"),
    ("Measured danger", "Population, total", "World Bank, World Development Indicators",
     "Denominator for conflict deaths per 100,000",
     ["https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?source=2"],
     "JSON (World Bank API)", "indicators_wb_population.json", "CC BY 4.0"),
    ("Tourism", "International tourism, number of arrivals", "World Bank, from UN Tourism",
     "Inbound arrivals, latest value 2015-2019 (2020 dropped: COVID)",
     ["https://api.worldbank.org/v2/country/all/indicator/ST.INT.ARVL?source=2"],
     "JSON (World Bank API)", "indicators_wb_tourism_arrivals.json", "CC BY 4.0"),
    ("Tourism", "International tourism, receipts (% of total exports)", "World Bank, from UN Tourism",
     "How much of a country's export income comes from tourism",
     ["https://api.worldbank.org/v2/country/all/indicator/ST.INT.RCPT.XP.ZS?source=2"],
     "JSON (World Bank API)", "indicators_wb_tourism_receipts.json", "CC BY 4.0"),
    ("Context", "INFORM Risk Index, Mid 2026 (v0.7.3): natural hazard exposure", "European Commission Joint Research Centre",
     "Exposure to earthquakes, floods, tsunamis, tropical cyclones and drought (0-10); context only, compared with how much advisories write about natural hazards",
     ["https://drmkc.jrc.ec.europa.eu/inform-index/Portals/0/InfoRM/2026/INFORM_Risk_Mid_2026_v073.xlsx"],
     "Excel workbook", "indicators_inform_risk_mid2026_v073.xlsx", "Free to use with attribution"),
    ("Context", "Passport Index dataset (visa requirements)", "Ilya Ilyankou and contributors, from Passport Index",
     "Entry requirement for Canadian, US and UK passports to every destination; used to test whether governments warn more where their own citizens face tougher entry",
     ["https://raw.githubusercontent.com/ilyankou/passport-index-dataset/master/passport-index-tidy-iso3.csv"],
     "CSV", "indicators_passport_index_tidy_iso3.csv", "MIT licence"),
    ("Governance", "Political Stability and Absence of Violence/Terrorism (estimate)",
     "World Bank, Worldwide Governance Indicators", "Expert-rated political stability",
     ["https://api.worldbank.org/v2/country/all/indicator/GOV_WGI_PV.EST?source=3"],
     "JSON (World Bank API)", "indicators_wb_political_stability.json", "CC BY 4.0"),
    ("Governance", "Voice and Accountability (estimate)", "World Bank, Worldwide Governance Indicators",
     "Expert-rated political freedom (proxy for authoritarian legal risk)",
     ["https://api.worldbank.org/v2/country/all/indicator/GOV_WGI_VA.EST?source=3"],
     "JSON (World Bank API)", "indicators_wb_voice_accountability.json", "CC BY 4.0"),
    ("Governance", "Country metadata", "World Bank", "Region, income group, capital city coordinates",
     ["https://api.worldbank.org/v2/country"], "JSON (World Bank API)",
     "indicators_wb_countries.json", "CC BY 4.0"),
    ("How travelers are harmed", "Deaths of US citizens abroad by non-natural causes",
     "US Department of State", "16,081 deaths with date, place and cause, October 2002 - June 2023",
     ["https://travel.state.gov/content/travel/en/international-travel/while-abroad/death-abroad1/death-statistics.html"],
     "Excel (.xlsx), downloaded by hand (the site blocks automated downloads)",
     "outcomes_us_deaths.xlsx", "US government work (public domain)"),
    ("How travelers are harmed", "Consular assistance data, 2019-2024", "UK Foreign, Commonwealth & Development Office",
     "Cases per country per year: deaths, detentions, hospitalisations, crime victims",
     ["https://www.gov.uk/government/collections/consular-data",
      "https://assets.publishing.service.gov.uk/media/60476318e90e07153e493f55/2019-consular-transparency-data.csv",
      "https://assets.publishing.service.gov.uk/media/600066dbd3bf7f33b26048e6/2020_Annual_Consular_MI.csv",
      "https://assets.publishing.service.gov.uk/media/624ad8548fa8f5277abd696f/Jan-to-Dec21.csv",
      "https://assets.publishing.service.gov.uk/media/64060470e90e0740d6029aeb/2022-consolidated-consular-transparency-data.csv",
      "https://assets.publishing.service.gov.uk/media/684a815f7cba25f610c7db48/2023_Annual_Consolidated_Data.csv",
      "https://assets.publishing.service.gov.uk/media/684a8427b575706ea223d271/2024_Annual_Consolidated_Data.csv"],
     "CSV, one file per year (counts of 5 or fewer suppressed)", "outcomes_uk_consular_2024.csv",
     "Open Government Licence v3.0"),
    ("Perceived danger", "Global Safety Report: Law and Order Index", "Gallup",
     "How safe residents feel (0-100), survey years 2023-2025",
     ["https://www.gallup.com/analytics/356963/gallup-global-safety-report.aspx"],
     "PDF reports; index values entered into a CSV by hand", "perception_gallup.csv",
     "Publisher's terms; only a derived index is shown on this site"),
    ("Perceived danger", "Crime Index by Country (2026 mid-year)", "Numbeo",
     "Crowd-sourced perceived crime level",
     ["https://www.numbeo.com/crime/rankings_by_country.jsp"],
     "HTML table (read from the web page)", "perception_numbeo.html",
     "Publisher's terms; only a derived index is shown on this site"),
    ("Text model", "BART-large-MNLI", "Meta AI, via Hugging Face",
     "Pretrained language model used to tag advisory passages by risk",
     ["https://huggingface.co/facebook/bart-large-mnli"], "PyTorch model weights", None, "MIT"),
]


def _sources() -> list[dict]:
    v = pd.read_csv(vd.PROCESSED.parent / "raw" / "vintage.csv").set_index("file")
    rows = []
    for group, name, pub, what, urls, fmt, key, terms in SOURCES:
        rec = upd = None
        if key in v.index:
            r = v.loc[key]
            rec = None if pd.isna(r["n_records"]) else int(r["n_records"])
            upd = None if pd.isna(r["source_updated"]) else str(r["source_updated"])[:25]
            fetched = None if pd.isna(r["fetched_at_utc"]) else str(r["fetched_at_utc"])[:10]
        else:
            fetched = None
        rows.append({"group": group, "name": name, "publisher": pub, "what": what,
                     "urls": urls, "format": fmt, "records": rec, "updated": upd,
                     "fetched": fetched, "terms": terms})
    return rows


def build(out: Path = DOCS) -> Path:
    d = vd.load()
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    payload = {
        "templates": {"light": _templates(d, False), "dark": _templates(d, True)},
        "countries": {**_country_data(d), **_outside_data(d)},
        "order": d["countries"].sort_values("name")[["iso3", "name"]].values.tolist(),
        "consensus": _consensus_rows(d),
        "archetype_table": _archetype_table(d),
        "methodology": site_content.methodology_html(),
        "caveats": {**site_content.caveats(),
                    **site_content.caveats(interpret.outside_places(), interpret.outside_gaps())},
        "leaderboards": site_content.leaderboards(),
        "coords": site_content.coordinates(),
        "unrated": site_content.unrated(set(d["countries"]["iso3"])),
        "reliability": site_content.reliability(),
        "governments": site_content.governments(),
        "tourism": site_content.tourism(),
        "kinds": site_content.kinds(),
        "advisory": site_content.advisory_details(),
        "overview": _overview(d),
        "sources": _sources(),
        "help": LABEL_HELP,
        "category_text": vd.CATEGORY_TEXT,
    }
    (assets / "data.json").write_text(
        json.dumps(_clean(payload), separators=(",", ":"), allow_nan=False), encoding="utf-8")
    src = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    shutil.copyfile(src, assets / "plotly.min.js")
    here = Path(__file__).parent / "site_static"
    for f in ["site.js", "site.css"]:
        shutil.copyfile(here / f, assets / f)
    # cache-busting: each asset URL carries a short hash of its content, so returning
    # visitors get the new files after every rebuild
    import hashlib
    ver = {f: hashlib.sha1((assets / f).read_bytes()).hexdigest()[:10]
           for f in ["site.js", "site.css", "data.json", "plotly.min.js"]}
    html = (here / "index.html").read_text(encoding="utf-8")
    for f in ["site.js", "site.css", "plotly.min.js"]:
        html = html.replace(f'"assets/{f}"', f'"assets/{f}?v={ver[f]}"')
    tag = '<script>window.DATA_VERSION = "' + ver["data.json"] + '";</script>'
    html = html.replace("</head>", tag + "\n</head>")
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out


LABEL_HELP = {
    "in line": "The rating is within what the evidence supports.",
    "above harm and stability": "Rated higher than measured harm and political stability "
                                "support: the rating rests on risks outside the data "
                                "(detention, hostility to the issuing state, regional threats).",
    "above harm, in line with stability": "Rated higher than measured harm supports, but in "
                                          "line once political instability is counted.",
    "below harm and stability": "Rated lower than measured harm and stability support.",
    "below harm, in line with stability": "Rated lower than measured harm supports; the place "
                                          "is politically stable, which is what the ratings "
                                          "mostly track.",
    "above the full model only": "In line with measured harm, but higher than harm plus "
                                 "stability would predict.",
    "below the full model only": "In line with measured harm, but lower than harm plus "
                                 "stability would predict.",
    "insufficient evidence": "Too few measures (3 or more of 5 missing) to judge.",
}


if __name__ == "__main__":
    p = build()
    size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    print(f"site written to {p} ({size / 1e6:.1f} MB)")
