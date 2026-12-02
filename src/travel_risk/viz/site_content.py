"""Content for the public site: per-country caveats, leaderboards, globe coordinates and the
long-form methodology page. Used by viz.site.

Caveats are rule-based and tied to evidence in the data, never free text per country:
the US State Department's own risk tags, the World Bank governance scores, the issuers'
regional-advisory flags, the model-dependence check, missing measures and population size.
They explain a gap between a warning and the measured dangers where a risk outside this
analysis plausibly accounts for it; they are not a verdict on the warning.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from travel_risk.viz import data as vd

GAP = 0.5            # |actual - expected level| (harm lens) treated as a notable gap
ISSUER_NAME = {"canada": "Canada", "us": "the US", "uk": "the UK"}
# how the site describes the Phase 9 check model (config divergence.check_model)
CHECK_KIND = {"xgboost": "tree-based", "logit": "simpler (linear)"}[
    vd.CFG["divergence"]["check_model"]]
ISSUER_CAP = {"canada": "Canada", "us": "The US", "uk": "The UK"}


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _population() -> pd.Series:
    from travel_risk.data.ingest import read_tidy
    p = read_tidy("indicator_population").dropna(subset=["iso3", "value"])
    return p.sort_values("year").groupby("iso3")["value"].last()


def _divergence() -> pd.DataFrame:
    from travel_risk.models import interpret
    return pd.read_csv(interpret.DIVERGENCE, keep_default_na=False, na_values=[""])


def caveats(a: pd.DataFrame | None = None, div: pd.DataFrame | None = None) -> dict:
    """iso3 -> {"gaps": [...], "outside": [...], "context": [...]} for places where at
    least one issuer's level differs from the level measured harm supports by GAP or more.
    Defaults to the common set; the site also passes the partly rated places with their
    estimated gaps."""
    from travel_risk.models import train
    a = train.load() if a is None else a
    div = _divergence() if div is None else div
    pop = _population()
    med = train.load()[["ind_homicide", "ind_road_deaths"]].median()   # typical among the common set
    stale_us = _stale_us()
    ref = train.load()
    entry_col = {"canada": "ca_entry", "us": "us_entry", "uk": "uk_entry"}
    # typical level by entry difficulty for each issuer's own passport (common set)
    entry_mean = {i: ref.groupby(c)[vd.LEVEL_COL[i]].mean() for i, c in entry_col.items()}
    citizens = {"canada": "Canadians", "us": "Americans", "uk": "Britons"}
    tag = lambda iso, t: bool(a.at[iso, f"us_tag_{t}"]) if pd.notna(a.at[iso, f"us_tag_{t}"]) else False
    out = {}
    for iso, g in div.groupby("iso3"):
        g = g.set_index("issuer")
        if (g["label"] == "insufficient evidence").all():
            continue
        over = [i for i in g.index if g.at[i, "resid_harm"] >= GAP]
        under = [i for i in g.index if g.at[i, "resid_harm"] <= -GAP]
        if not over and not under:
            continue
        r = a.loc[iso]
        gaps = [{"issuer": i, "resid": round(float(g.at[i, "resid_harm"]), 2),
                 "dir": "more" if i in over else "less"} for i in over + under]
        outside, context = [], []
        va, ps = r["ind_voice_accountability"], r["ind_political_stability"]
        conflict, onesided = r["ind_conflict_total"], r["ind_conflict_onesided"]

        if over:
            if "us" in over and iso in stale_us:
                outside.append(f"<b>An old US advisory.</b> The US last reissued this advisory in "
                               f"{stale_us[iso]}, over a year before these ratings were collected, "
                               "so its level may not reflect recent changes.")
            hard = [i for i in vd.ISSUERS if i in over and pd.notna(r.get(entry_col[i])) and r[entry_col[i]] >= 2]
            if hard:
                i0 = hard[0]
                easy = [j for j in vd.ISSUERS if j not in hard and pd.notna(r.get(entry_col[j]))
                        and r[entry_col[j]] == 0 and pd.notna(r[vd.LEVEL_COL[j]])
                        and r[vd.LEVEL_COL[j]] >= max(r[vd.LEVEL_COL[i]] for i in hard)]
                txt = (f"<b>Hard to enter.</b> {_join([citizens[i] for i in hard])} need a visa in "
                       f"advance. Across all places, {ISSUER_NAME[i0]} averages level "
                       f"{entry_mean[i0].get(2, np.nan):.1f} where its citizens need one, against "
                       f"{entry_mean[i0].get(0, np.nan):.1f} where they enter visa-free. That mostly "
                       "reflects closed, authoritarian states, and adds little once political freedom "
                       "and stability are counted (Governments page).")
                if easy:
                    txt += (f" Here {_join([citizens[j] for j in easy])} enter visa-free yet get an "
                            "equally high warning, so the entry rule does not explain the level.")
                outside.append(txt)
            if tag(iso, "wrongful_detention"):
                outside.append("<b>Wrongful detention.</b> The US State Department warns that "
                               "foreigners risk arbitrary or wrongful detention here. No death "
                               "count captures this risk.")
            if pd.notna(va) and va <= -1.0:
                outside.append(f"<b>Authoritarian rule.</b> The World Bank scores political freedom "
                               f"here at {va:+.1f}, on a scale of about -2.5 to +2.5. Visitors can "
                               "face arbitrary enforcement of laws, surveillance or detention. In "
                               "this analysis that score explains part of the extra warning "
                               "(Methodology, Phase 9).")
            if tag(iso, "other"):
                outside.append("<b>Other risks listed by the US.</b> The US advisory flags risks "
                               "outside its standard categories; read it for the specifics.")
            if tag(iso, "armed_conflict") and pd.notna(conflict) and conflict < 1:
                txt = ("<b>Regional conflict.</b> The US flags armed-conflict risk although almost "
                       "no conflict deaths are recorded inside the country, which usually means a "
                       "threat of missile or drone attacks from conflicts nearby.")
                lv = {i: r[vd.LEVEL_COL[i]] for i in vd.ISSUERS}
                if pd.notna(lv["uk"]) and lv["uk"] < min(lv["canada"], lv["us"]):
                    txt += " The UK rates it lower, so the governments read this threat differently."
                outside.append(txt)
            near = r.get("ind_conflict_nearby", np.nan)
            if (pd.notna(near) and near >= 1000 and not any("Regional conflict" in x for x in outside)):
                outside.append(f"<b>War next door.</b> Conflicts outside the country killed about "
                               f"{near:,.0f} people a year within 1,000 km of its capital (2021-2025). "
                               "Only deaths inside the country count as measured danger here, so "
                               "cross-border risks (strikes, spillover, being caught up in a "
                               "neighbour's war) are not captured.")
            if tag(iso, "kidnapping"):
                outside.append("<b>Kidnapping.</b> Flagged by the US. Kidnappings are not part of "
                               "the death counts used here.")
            if tag(iso, "unrest"):
                outside.append("<b>Civil unrest.</b> Flagged by the US. Protests and political "
                               "violence are only partly reflected in death counts.")
            if tag(iso, "terrorism") and pd.notna(onesided) and onesided < 0.1:
                outside.append("<b>Terrorism threat.</b> Flagged by the US. A threat of attacks can "
                               "exist without recent deaths.")
            if tag(iso, "landmines_uxo"):
                outside.append("<b>Landmines or unexploded ordnance.</b> Flagged by the US; not "
                               "counted separately here.")
            if tag(iso, "health"):
                outside.append("<b>Health.</b> Flagged by the US (for example disease outbreaks or "
                               "limited medical care). Health risks are outside this analysis.")
            if tag(iso, "natural_disaster"):
                outside.append("<b>Natural disasters.</b> Flagged by the US; outside the measured "
                               "data.")
            inline = [ISSUER_NAME[i] for i in over if abs(g.at[i, "resid_full"]) < GAP]
            if pd.notna(ps) and ps <= -1.0 and inline:
                outside.append(f"<b>Political instability.</b> The World Bank's political-stability "
                               f"score here is {ps:+.1f}. Once it is counted, the level from "
                               f"{_join(inline)} is in line with similar countries. The score is "
                               "itself an expert judgment, not a count of harm.")
            low = [f"murder rate {r['ind_homicide']:.1f}" if pd.notna(r["ind_homicide"]) else None,
                   f"road deaths {r['ind_road_deaths']:.0f}" if pd.notna(r["ind_road_deaths"]) else None,
                   f"conflict deaths {conflict:.1f}" if pd.notna(conflict) else None]
            calm = ((pd.isna(r["ind_homicide"]) or r["ind_homicide"] <= med["ind_homicide"] * 1.2)
                    and (pd.isna(r["ind_road_deaths"]) or r["ind_road_deaths"] <= med["ind_road_deaths"] * 1.2)
                    and (pd.isna(conflict) or conflict < 0.5))
            if calm:
                context.append("Measured dangers are close to or below typical (per 100,000: "
                               + ", ".join(x for x in low if x) + ").")

        if under:
            # only for an issuer that is itself under-warning and itself warns regionally
            reg = [n for i, n, f in [("canada", "Canada", "ca_regional"), ("uk", "the UK", "uk_regional")]
                   if i in under and bool(r[f])]
            if reg:
                verb = "warns" if len(reg) == 1 else "warn"
                outside.append(f"<b>Regional warnings.</b> {_join(reg)[0].upper() + _join(reg)[1:]} "
                               f"{verb} against travel to specific regions rather than the whole "
                               "country. The national level understates danger concentrated there, "
                               "while other regions may be much safer.")
            doubt = [ISSUER_NAME[i] for i in under if str(g.at[i, "check_agrees"]) == "False"]
            if doubt:
                outside.append(f"<b>Uncertain result.</b> For {_join(doubt)}, a second, "
                               f"{CHECK_KIND} model finds a much smaller gap or none, in line with how "
                               "the same government rates similar places. That part of the result "
                               "depends on which model is used.")
            if "uk" in under and r["uk_level"] == 1 and bool(r["uk_regional"]):
                outside.append("<b>The UK scale.</b> The UK warns against all or most travel to "
                               "parts of the country, but its whole-country level counts any "
                               "regional warning as 1.")
            if "us" in under and iso in stale_us:
                outside.append(f"<b>An old US advisory.</b> The US last reissued this advisory in "
                               f"{stale_us[iso]}, over a year before these ratings were collected, "
                               "so its level may not reflect recent changes.")
            if pd.isna(r["ind_homicide"]):
                outside.append("<b>Missing murder rate.</b> No recent figure is available, so the "
                               "expected level rests on road deaths, conflict deaths and perceived "
                               "danger.")
            if iso in pop.index and pop[iso] < 200_000:
                outside.append(f"<b>Small population.</b> About {pop[iso]:,.0f} people live here, so "
                               "a handful of killings or crashes swings the per-100,000 rates.")
            if pd.notna(r["ind_road_deaths"]) and r["ind_road_deaths"] >= med["ind_road_deaths"] * 1.3:
                context.append(f"Road deaths: {r['ind_road_deaths']:.0f} per 100,000 (typical rated "
                               f"place: {med['ind_road_deaths']:.0f}). Warning levels rarely rise "
                               "for road danger.")
            if pd.notna(r["ind_homicide"]) and r["ind_homicide"] >= med["ind_homicide"] * 2:
                context.append(f"Murder rate: {r['ind_homicide']:.1f} per 100,000 (typical: "
                               f"{med['ind_homicide']:.1f}).")
            if pd.notna(conflict) and conflict >= 1:
                context.append(f"War and conflict deaths: {conflict:.1f} per 100,000 a year "
                               "(2021-2025).")
        out[iso] = {"gaps": gaps, "outside": outside, "context": context}
    return out


def leaderboards() -> dict:
    """Per issuer: [iso3, gap, models agree, flagged] for every judged place; 'all' uses the
    mean over the three issuers. Sorted by gap, largest first."""
    div = _divergence()
    div = div[div["label"] != "insufficient evidence"]
    out = {}
    for issuer, g in div.groupby("issuer"):
        g = g.sort_values("resid_harm", ascending=False)
        out[issuer] = [[r.iso3, round(r.resid_harm, 2), str(r.check_agrees) != "False",
                        r.label.startswith(("above harm", "below harm"))]
                       for r in g.itertuples()]
    m = div.groupby("iso3").agg(gap=("resid_harm", "mean"), xgb=("resid_harm_check", "mean"),
                                n_flags=("label", lambda s: int(s.str.startswith(("above harm", "below harm")).sum())))
    m = m.sort_values("gap", ascending=False)
    out["all"] = [[iso, round(float(r["gap"]), 2),
                   bool(np.sign(r["xgb"]) == np.sign(r["gap"]) and abs(r["xgb"]) >= 0.5 * abs(r["gap"])),
                   int(r["n_flags"])] for iso, r in m.iterrows()]
    return out


def coordinates() -> dict:
    """iso3 -> [lat, lon] of the capital (World Bank; Taipei and Ramallah set in config)."""
    from travel_risk.config import load_config
    from travel_risk.data.ingest import read_tidy
    cfg = load_config()
    m = read_tidy("wb_countries")
    m = m[~m["is_aggregate"]].dropna(subset=["capital_lat"]).set_index("iso3")
    out = {iso: [round(r.capital_lat, 2), round(r.capital_lon, 2)] for iso, r in m.iterrows()}
    for iso, v in (cfg["features"].get("manual_meta") or {}).items():
        if "capital_lat" in v:
            out[iso] = [v["capital_lat"], v["capital_lon"]]
    for iso, (lat, lon) in (cfg["sources"]["indicators"]["ucdp_ged"].get("capital_override") or {}).items():
        out[iso] = [lat, lon]
    return out


# ------------------------------------------------------------------ methodology page

def _render(md: str) -> str:
    from markdown_it import MarkdownIt
    # raw HTML off: the notes quote literal tags (e.g. "a<b>rbitrary") that must show as text
    html = MarkdownIt("commonmark", {"html": False}).enable("table").render(md)
    return html.replace('<a href="http', '<a target="_blank" rel="noopener" href="http')


def methodology_html() -> dict:
    """{'toc': [[id, title], ...], 'html': ...}: the plain-language methodology, one section
    per "## " heading and per "### Phase N" (the full technical notes stay in the repo)."""
    src = (Path(__file__).parent / "site_static" / "methodology.md").read_text(encoding="utf-8")
    toc, html = [], []
    for block in re.split(r"(?=^(?:## |### Phase ))", src, flags=re.M):
        if not block.strip():
            continue
        title = block.splitlines()[0].lstrip("#").strip()
        ph = re.match(r"Phase (\d+)", title)
        sid = f"m-phase-{ph.group(1)}" if ph else "m-" + re.sub(r"[^a-z]+", "-", title.lower()).strip("-")
        toc.append([sid, title])
        body = _render(block.split("\n", 1)[1] if "\n" in block else "")
        cls = ' class="phase"' if ph else ""
        html.append(f'<section id="{sid}"{cls}><h2>{title}</h2>{body}</section>')
    return {"toc": toc, "html": "".join(html)}


# ------------------------------------------------------------------ extensions 12-14

def _records(df: pd.DataFrame) -> list:
    return [{k: (None if (isinstance(v, float) and np.isnan(v)) else v) for k, v in r.items()}
            for r in df.to_dict(orient="records")]


def reliability() -> dict:
    from travel_risk.analysis import reliability as rl
    from travel_risk.models.interpret import outside_places
    rel = rl.assess()
    counts = pd.Series({k: v["rating"] for k, v in rel.items()}).value_counts().to_dict()
    rel.update(rl.assess(outside_places()))
    return {"by_country": rel, "counts": counts,
            "coverage": _records(rl.coverage_table())}


def governments() -> dict:
    from travel_risk.analysis import issuers as iss
    pg = iss.pair_gaps()
    lv = iss.by_region_levels()
    lv = lv[lv["n"] >= 5]
    dg = iss.disagreement()
    most = dg["most"].copy()
    most["name"] = most["name"].map(vd.display_name)
    w = pd.read_csv(vd.REPORTS / "08_drivers_extended.csv")
    w = w[~w["feature"].str.startswith("missing")]
    te = iss.text_emphasis()
    lean = iss.lean_by_region()
    return {
        "pairs": _records(pg[pg["region"] == "All places"][["pair", "n", "mean_diff", "ci_low", "ci_high", "same_level"]]),
        "pairs_by_region": _records(pg[pg["region"] != "All places"][["pair", "region", "n", "mean_diff", "ci_low", "ci_high"]]),
        "levels_by_region": {r: {k: float(v) for k, v in row.items()} for r, row in lv.iterrows()},
        "agree_by_region": {r: float(x) for r, x in dg["by_region"]["all_agree"].items() if dg["by_region"].at[r, "n"] >= 5},
        "agree_by_kind": {r: float(x) for r, x in dg["by_archetype"]["all_agree"].items()},
        "share_all_agree": dg["share_all_agree"], "share_spread2": dg["share_spread2"],
        "most": [{"iso3": i, "name": r["name"], "levels": [int(r["ca_level"]), int(r["us_level"]), int(r["uk_level"])],
                  "region": r["region"]} for i, r in most.iterrows()],
        "weights": _records(w[["feature", "issuer", "coef", "ci_low", "ci_high"]]),
        "text": {k: {i: float(v) for i, v in row.items()} for k, row in te.iterrows()},
        "lean": {r: {i: float(v) for i, v in row.items()} for r, row in lean.iterrows()},
        "worst": _records(pd.read_csv(vd.REPORTS / "04_worst_region_kappa.csv")[
            ["levels", "pair", "exact_agree", "kappa_quadratic"]]),
        "entry": _entry(),
    }


def _entry() -> dict:
    from travel_risk.analysis import issuers as iss
    e = iss.entry_check()
    w = e["within"].copy()
    w["name"] = w["iso3"].map(lambda c: vd.display_name(str(c)))
    return {"across": _records(e["across"]), "summary": e["summary"],
            "within": _records(w[["iso3", "tougher_entry", "easier_entry", "level_tougher",
                                  "level_easier", "result"]])}


def tourism() -> dict:
    from travel_risk.analysis import tourism as tu
    from travel_risk.models import train
    from travel_risk.models.interpret import outside_places
    a = pd.concat([train.load(), outside_places()])
    c = tu.correlations()
    return {
        "correlations": _records(c),
        "terciles": _records(tu.terciles()),
        "high_crime": _records(tu.high_crime_check()),
        "model": _records(tu.model_check(n_boot=300)),
        "by_country": {iso: [round(float(r["ind_tourism_per_capita"]), 3), int(r["ind_tourism_year"]),
                             None if pd.isna(r["ind_tourism_arrivals"]) else int(r["ind_tourism_arrivals"])]
                       for iso, r in a.dropna(subset=["ind_tourism_per_capita"]).iterrows()},
    }


# ------------------------------------------------------------------ places outside the comparison

# What each unrated place is, where that explains the missing advisory. Facts about where
# an area is covered come from the advisory text collected in Phase 1.
_UNRATED_CONTEXT = {
    "CAN": "Canada does not issue a travel advisory for its own country.",
    "USA": "The US does not issue a travel advisory for its own country.",
    "GBR": "The UK does not issue travel advice for its own country.",
    "GRL": "Greenland is a self-governing part of the Kingdom of Denmark. The UK covers it in its advice for Denmark.",
    "FRO": "The Faroe Islands are a self-governing part of the Kingdom of Denmark.",
    "ESH": "Western Sahara is a disputed territory, mostly administered by Morocco. Canada covers it in its Morocco advisory.",
    "FLK": "The Falkland Islands are a British overseas territory.",
    "GIB": "Gibraltar is a British overseas territory.",
    "SGS": "South Georgia and the South Sandwich Islands are a British territory with no permanent residents (research stations only).",
    "IOT": "The British Indian Ocean Territory hosts a military base and has no public access.",
    "PCN": "The Pitcairn Islands are a British overseas territory of about 50 people.",
    "SHN": "Saint Helena is a British overseas territory.",
    "JEY": "Jersey is a British Crown dependency.",
    "CHI": "The Channel Islands are British Crown dependencies.",
    "IMN": "The Isle of Man is a British Crown dependency.",
    "PRI": "Puerto Rico is a US territory; the US does not issue advisories for its own territories.",
    "GUM": "Guam is a US territory; the US does not issue advisories for its own territories.",
    "ASM": "American Samoa is a US territory; the US does not issue advisories for its own territories.",
    "MNP": "The Northern Mariana Islands are a US territory; the US does not issue advisories for its own territories.",
    "VIR": "The US Virgin Islands are a US territory; the US does not issue advisories for its own territories.",
    "REU": "Réunion is an overseas department of France.",
    "MYT": "Mayotte is an overseas department of France.",
    "SPM": "Saint Pierre and Miquelon is a French overseas territory.",
    "WLF": "Wallis and Futuna is a French overseas territory.",
    "MAF": "Saint Martin (French part) is a French overseas territory.",
    "BLM": "Saint Barthélemy is a French overseas territory.",
    "ATF": "The French Southern and Antarctic Lands have no permanent residents (research stations only).",
    "SJM": "Svalbard is part of Norway.",
    "ALA": "The Åland Islands are a self-governing region of Finland.",
    "MCO": "Monaco is a microstate bordering France.",
    "SMR": "San Marino is a microstate surrounded by Italy.",
    "COK": "The Cook Islands are self-governing in free association with New Zealand.",
    "NIU": "Niue is self-governing in free association with New Zealand.",
    "TKL": "Tokelau is a territory of New Zealand.",
    "XJK": "Kashmir is disputed between India and Pakistan (and partly China). The governments cover it in their India and Pakistan advisories.",
    "XAC": "Aksai Chin is administered by China and claimed by India. It falls under the governments' China and India advisories.",
    "XAP": "Arunachal Pradesh is administered by India and claimed by China. It falls under the governments' India advisories.",
    "XBT": "Bir Tawil is a small strip of land between Egypt and Sudan that neither country claims. The UK mentions it in its Egypt and Sudan advice.",
    "XHT": "The Halaib Triangle is disputed between Egypt and Sudan and administered by Egypt.",
    "XIT": "The Ilemi Triangle is disputed between Kenya and South Sudan and administered by Kenya.",
}
_UNRATED_NAMES = {
    "GRL": "Greenland", "ESH": "Western Sahara", "FLK": "Falkland Islands", "SGS": "South Georgia and the South Sandwich Islands",
    "IOT": "British Indian Ocean Territory", "PCN": "Pitcairn Islands", "SHN": "Saint Helena", "JEY": "Jersey",
    "REU": "Réunion", "MYT": "Mayotte", "SPM": "Saint Pierre and Miquelon", "WLF": "Wallis and Futuna",
    "BLM": "Saint Barthélemy", "MAF": "Saint Martin (French part)", "ATF": "French Southern and Antarctic Lands",
    "SJM": "Svalbard", "ALA": "Åland Islands", "COK": "Cook Islands", "NIU": "Niue", "TKL": "Tokelau",
    "PRI": "Puerto Rico", "VIR": "US Virgin Islands", "XJK": "Kashmir (disputed area)", "XAC": "Aksai Chin (disputed area)",
    "XAP": "Arunachal Pradesh (disputed area)", "XBT": "Bir Tawil", "XHT": "Halaib Triangle (disputed area)",
    "XIT": "Ilemi Triangle (disputed area)",
}


def unrated(rated: set) -> dict:
    """Every place not compared on this site (not rated by all three governments): name,
    which governments do rate it, why it is out, and the measured figures that exist."""
    from travel_risk.models.interpret import outside_gaps
    t = pd.read_csv(vd.PROCESSED / "country_table.csv").set_index("iso3")
    og = outside_gaps()
    gaps = {iso: {r.issuer: round(float(r.resid_harm), 2) for r in g.itertuples()} for iso, g in og.groupby("iso3")}
    codes = (set(t.index) | set(_UNRATED_CONTEXT)) - set(rated)
    who = {"canada": "Canada", "us": "the US", "uk": "the UK"}
    col = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}
    out = {}
    for iso in sorted(codes):
        row = t.loc[iso] if iso in t.index else None
        name = _UNRATED_NAMES.get(iso) or (vd.display_name(row["name"]) if row is not None and isinstance(row["name"], str) else iso)
        levels = {k: (None if row is None or pd.isna(row[c]) else int(row[c])) for k, c in col.items()}
        has = [k for k in col if levels[k] is not None]
        if not has:
            status = "None of the three governments issues a separate advisory for it."
        elif len(has) < 3:
            miss = [who[k] for k in col if k not in has]
            status = (f"Rated by {' and '.join(who[k] for k in has)} only; "
                      f"{' and '.join(miss)} {'has' if len(miss) == 1 else 'have'} no separate advisory for it.")
            if iso in ("CAN", "USA", "GBR"):          # the context already says why
                status = f"Rated by {' and '.join(who[k] for k in has)} only."
            status = status[0].upper() + status[1:]
        else:
            status = ""
        figs = []
        if row is not None:
            if pd.notna(row.get("ind_homicide")):
                figs.append(["Murder rate", f"{row['ind_homicide']:.1f} per 100,000 ({int(row['ind_homicide_year'])})"])
            if pd.notna(row.get("ind_road_deaths")):
                figs.append(["Road deaths", f"{row['ind_road_deaths']:.1f} per 100,000 ({int(row['ind_road_deaths_year'])})"])
            if pd.notna(row.get("ind_conflict_total")):
                figs.append(["War and political-violence deaths", f"{row['ind_conflict_total']:.2f} per 100,000 (2021-2025 average)"])
            if pd.notna(row.get("ind_political_stability")):
                figs.append(["Political stability (World Bank, -2.5 to +2.5)", f"{row['ind_political_stability']:+.2f}"])
        out[iso] = {"name": name, "levels": levels,
                    "level_text": {k: (vd.LEVEL_TEXT[k][levels[k]] if levels[k] is not None else "No separate advisory")
                                   for k in col},
                    "context": _UNRATED_CONTEXT.get(iso, ""), "status": status, "figures": figs,
                    "n_rated": len(has), "gaps": gaps.get(iso),
                    "region": (row["region"].strip() if row is not None and isinstance(row.get("region"), str) else "")}
    return out


# ------------------------------------------------------------------ kinds of danger page

_KIND_TEXT = {   # keyed by short name (the clustering names add " + high perceived" by rule)
    "Low risk": "Below-average murder, road and war deaths, and people feel safe. Mostly Europe, "
                "plus the Gulf states, Japan, South Korea and Australasia.",
    "Middling": "Close to the typical place on every measure; nothing stands out. Includes China, "
                "India, Türkiye, Egypt, Indonesia and Russia. The group the others are compared with.",
    "Road danger": "Road deaths and how unsafe people feel are above typical; murder is a little "
                   "above and there is little war. Mostly Sub-Saharan Africa, plus Argentina, Chile, "
                   "Bangladesh and North Korea. A looser group than the others: how Americans died "
                   "there is not more road-heavy than elsewhere.",
    "Violent crime": "Murder rates far above typical, and people feel unsafe. Mostly Latin America and "
                     "the Caribbean, plus South Africa, Nigeria and DR Congo. Mexico is here: its "
                     "cartel conflict eased in 2025-26 and murder now leads.",
    "Armed conflict": "War and political-violence deaths far above typical, through October 2026: "
                      "Ukraine, Sudan, Palestine, Lebanon, Iran, Myanmar and the Sahel. Murder and "
                      "road data are often thin in war zones.",
}
_KIND_ORDER = ["Low risk", "Middling", "Road danger", "Violent crime", "Armed conflict"]
kind_short = lambda name: str(name).split(" + ")[0]


def kinds() -> dict:
    """Per kind of danger: plain name and description, its profile on the four measures
    (average distance from typical, in standard deviations), typical raw values, where the
    places are, examples, average warning levels, and the difference from Middling."""
    from travel_risk.analysis import clustering as cl
    a = cl.load()
    X = cl.design(a)
    ar = pd.read_csv(vd.PROCESSED / "archetypes.csv", index_col="iso3")
    prof = pd.read_csv(vd.REPORTS / "06_archetype_profiles.csv").set_index("name")
    con = pd.read_csv(vd.REPORTS / "06_rating_contrasts.csv")
    con = con[con["sample"] == "all"]
    pop = _population()
    j = a.join(ar["archetype"]).join(X.add_prefix("z_"))
    mu, sd = (-a["ind_political_stability"]).mean(), a["ind_political_stability"].std()
    out = []
    full = {kind_short(x): x for x in ar["archetype"].dropna().unique()}
    for short in _KIND_ORDER:
        name = full[short]
        m = j[j["archetype"] == name]
        desc = _KIND_TEXT[short]
        reg = m["region"].str.strip().value_counts(normalize=True)
        ex = pop.reindex(m.index).sort_values(ascending=False).index[:6]
        diff = {r.issuer.lower(): [r.diff_vs_baseline, r.ci_low, r.ci_high]
                for r in con[con["archetype"] == name].itertuples()}
        out.append({
            "key": name, "name": short, "desc": desc, "n": int(len(m)),
            "z": {d: round(float(m[f"z_{d}"].mean()), 2) for d in ["homicide", "road", "conflict", "perceived"]},
            "typical": {"homicide": round(float(m["ind_homicide"].median()), 1),
                        "road": round(float(m["ind_road_deaths"].median()), 1),
                        "conflict": round(float(m["ind_conflict_total"].median()), 2)},
            "regions": [[r, round(float(s), 2)] for r, s in reg.head(2).items()],
            "examples": [[i, vd.display_name(a.at[i, "name"])] for i in ex],
            "levels": {k: round(float(prof.at[name, c]), 2) for k, c in
                       [("canada", "ca_level"), ("us", "us_level"), ("uk", "uk_level")]},
            "stability": round(float(m["ind_political_stability"].mean()), 2),
            "instability_z": round(float(((-m["ind_political_stability"] - mu) / sd).mean()), 2),
            "vs_middling": diff,
        })
    overall = {"homicide": round(float(a["ind_homicide"].median()), 1),
               "road": round(float(a["ind_road_deaths"].median()), 1),
               "conflict": round(float(a["ind_conflict_total"].median()), 2)}
    return {"kinds": out, "overall": overall, "n_none": int(len(a) - sum(k["n"] for k in out))}



def _stale_us(snapshot: str = "2026-11-30", days: int = 365) -> dict:
    """iso3 -> 'Month YYYY' for US advisories last reissued more than `days` before the
    ratings snapshot (Phase 2 advisory dates)."""
    from travel_risk.features import build
    f = pd.read_csv(build.FEATURES, index_col="iso3", usecols=["iso3", "us_updated"])
    d = pd.to_datetime(f["us_updated"], utc=True, errors="coerce").dropna()
    old = d[d < pd.Timestamp(snapshot, tz="UTC") - pd.Timedelta(days=days)]
    return {iso: t.strftime("%B %Y") for iso, t in old.items()}


def advisory_details() -> dict:
    """iso3 -> per issuer: strictest level anywhere (national or regional), last update,
    whether the update is old, and the entry requirement for that issuer's own passport;
    plus whether the US names its higher-risk areas (Phase 2)."""
    from travel_risk.features import build
    f = pd.read_csv(build.FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    snap = pd.Timestamp("2026-11-30", tz="UTC")
    out = {}
    for iso, r in f.iterrows():
        rec = {}
        for k, p in [("canada", "ca"), ("us", "us"), ("uk", "uk")]:
            if pd.isna(r.get(f"{p}_level")):
                continue
            d = pd.to_datetime(r.get(f"{p}_updated"), utc=True, errors="coerce")
            rec[k] = {"worst": None if pd.isna(r.get(f"{p}_worst")) else int(r[f"{p}_worst"]),
                      "updated": None if pd.isna(d) else d.strftime("%b %Y"),
                      "old": bool(pd.notna(d) and d < snap - pd.Timedelta(days=365)),
                      "entry": r.get(f"{p}_entry_req") if isinstance(r.get(f"{p}_entry_req"), str) else None}
        if rec:
            rec["us_unnamed"] = str(r.get("us_unnamed_areas")) == "True"
            out[iso] = rec
    return out
