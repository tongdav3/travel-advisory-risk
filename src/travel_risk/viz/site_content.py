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


def caveats() -> dict:
    """iso3 -> {"gaps": [...], "outside": [...], "context": [...]} for places where at
    least one issuer's level differs from the level measured harm supports by GAP or more."""
    from travel_risk.models import train
    a = train.load()
    div = _divergence()
    pop = _population()
    med = a[["ind_homicide", "ind_road_deaths"]].median()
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
            doubt = [ISSUER_NAME[i] for i in under if str(g.at[i, "xgb_agrees"]) == "False"]
            if doubt:
                outside.append(f"<b>Uncertain result.</b> For {_join(doubt)}, a second, tree-based "
                               "model finds a much smaller gap, in line with how the same government "
                               "rates similar places. That part of the result rests on extrapolating "
                               "unusually extreme values.")
            if "uk" in under and r["uk_level"] == 1 and bool(r["uk_regional"]):
                outside.append("<b>The UK scale.</b> The UK warns against all or most travel to "
                               "parts of the country, but its whole-country level counts any "
                               "regional warning as 1.")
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
        out[issuer] = [[r.iso3, round(r.resid_harm, 2), str(r.xgb_agrees) != "False",
                        r.label.startswith(("above harm", "below harm"))]
                       for r in g.itertuples()]
    m = div.groupby("iso3").agg(gap=("resid_harm", "mean"), xgb=("resid_harm_xgb", "mean"),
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


def _note_html(path: Path) -> str:
    """A phase note rendered for embedding: its own title dropped, headings demoted one
    level, image embeds removed, World Bank country names made readable."""
    md = path.read_text(encoding="utf-8")
    md = re.sub(r"^# .*\n", "", md, count=1)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    for wb, nice in vd.DISPLAY_NAMES.items():
        md = md.replace(wb, nice)
    html = _render(md)
    for k in (5, 4, 3, 2):
        html = html.replace(f"<h{k}>", f"<h{k + 1}>").replace(f"</h{k}>", f"</h{k + 1}>")
    return html


def methodology_html() -> dict:
    """{'toc': [[id, title], ...], 'html': ...}: intro and glossary, then for every phase a
    plain summary followed by its complete technical note, then the technical summary of
    findings and how to reproduce."""
    here = Path(__file__).parent / "site_static"
    src = (here / "methodology.md").read_text(encoding="utf-8")
    intro, rest = src.split("### Phase 1", 1)
    rest = "### Phase 1" + rest
    phases_md, tail = rest.split("## Reproducing the analysis", 1)
    tail = "## Reproducing the analysis" + tail
    notes = sorted(vd.REPORTS.glob("[01][0-9]_*.md"))
    note_by_phase = {int(p.name[:2]): p for p in notes}
    toc = [["m-intro", "How the project works"], ["m-glossary", "Words used on this site"]]
    html = [f'<section id="m-intro">{_render(intro.split("### Words used on this site")[0])}</section>',
            '<section id="m-glossary"><h2>Words used on this site</h2>'
            + _render(intro.split("### Words used on this site")[1]) + "</section>"]
    for block in re.split(r"(?=^### Phase )", phases_md, flags=re.M):
        if not block.strip():
            continue
        title = block.splitlines()[0].replace("### ", "").strip()
        n = int(re.match(r"Phase (\d+)", title).group(1))
        summary = re.sub(r"\[Full (?:note|summary)\]\([^)]*\)", "", "\n".join(block.splitlines()[1:]))
        sid = f"m-phase-{n}"
        toc.append([sid, title])
        body = [f'<section id="{sid}" class="phase"><h2>{title}</h2>',
                f'<div class="summary">{_render(summary)}</div>']
        if n in note_by_phase and n != 11:
            body.append('<div class="note"><p class="eyebrow">Full technical note</p>'
                        + _note_html(note_by_phase[n]) + "</div>")
        body.append("</section>")
        html.append("".join(body))
    toc.append(["m-summary", "Technical summary of findings"])
    html.append('<section id="m-summary" class="phase"><h2>Technical summary of findings</h2>'
                + _note_html(vd.REPORTS / "11_synthesis.md") + "</section>")
    toc.append(["m-repro", "Reproducing the analysis"])
    html.append(f'<section id="m-repro">{_render(tail)}</section>')
    return {"toc": toc, "html": "".join(html)}


# ------------------------------------------------------------------ extensions 12-14

def _records(df: pd.DataFrame) -> list:
    return [{k: (None if (isinstance(v, float) and np.isnan(v)) else v) for k, v in r.items()}
            for r in df.to_dict(orient="records")]


def reliability() -> dict:
    from travel_risk.analysis import reliability as rl
    rel = rl.assess()
    return {"by_country": rel,
            "counts": pd.Series({k: v["rating"] for k, v in rel.items()}).value_counts().to_dict(),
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
    }


def tourism() -> dict:
    from travel_risk.analysis import tourism as tu
    from travel_risk.models import train
    a = train.load()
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
