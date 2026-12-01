"""Static, public version of the dashboard for GitHub Pages (docs/).

GitHub Pages serves static files only, so the Streamlit app cannot run there. build()
writes docs/ with:

  index.html               page shell (tabs: Findings, Country explorer, Divergence,
                           Archetypes, Data and methods)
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

from travel_risk.viz import charts
from travel_risk.viz import data as vd

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"
TEMPLATE_ISO = "THA"


def _fig(fig) -> dict:
    return json.loads(pio.to_json(fig, validate=False))


def _num(x, nd=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x) \
        else round(float(x), nd)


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


def _country_data(d: dict) -> dict:
    c = d["countries"].set_index("iso3")
    pct = vd.percentiles(d["countries"])
    div = d["divergence"].set_index(["iso3", "issuer"])
    mix = d["mix"]
    out = {}
    for iso, r in c.iterrows():
        levels = {i: _num(r[vd.LEVEL_COL[i]], 0) for i in vd.ISSUERS}
        prof = []
        for col, label, _ in vd.PROFILE:
            v = r[col]
            raw = "no data" if pd.isna(v) else (f"{v:.2f}" if abs(v) < 10 else f"{v:,.0f}")
            prof.append([label, _num(pct.at[iso, col], 1), raw])
        exp = {}
        for i in vd.ISSUERS:
            if (iso, i) in div.index:
                e = div.loc[(iso, i)]
                exp[i] = {"actual": _num(e["actual"], 2), "harm": _num(e["expected_harm"], 3),
                          "full": _num(e["expected_full"], 3), "label": e["label"],
                          "xgb_agrees": str(e.get("xgb_agrees"))}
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


def _consensus_rows(d: dict) -> list:
    con = d["consensus"].copy()
    con = con.reindex(con["mean_resid_harm"].abs().sort_values(ascending=False).index)
    rows = []
    for _, r in con.iterrows():
        rows.append({"iso3": r["iso3"], "name": r["name"],
                     "resid": _num(r["mean_resid_harm"], 2),
                     "resid_xgb": _num(r.get("mean_resid_harm_xgb"), 2),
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


def _findings_html() -> str:
    from markdown_it import MarkdownIt
    md = (vd.REPORTS / "11_synthesis.md").read_text(encoding="utf-8")
    # code paths and file names in the note point into the repository
    html = MarkdownIt("commonmark").enable("table").render(md)
    return html.replace("<h1>", "<h2>").replace("</h1>", "</h2>")   # the page has its own h1


def build(out: Path = DOCS) -> Path:
    d = vd.load()
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    payload = {
        "templates": {"light": _templates(d, False), "dark": _templates(d, True)},
        "countries": _country_data(d),
        "order": d["countries"].sort_values("name")[["iso3", "name"]].values.tolist(),
        "consensus": _consensus_rows(d),
        "archetype_table": _archetype_table(d),
        "findings_html": _findings_html(),
        "help": LABEL_HELP,
        "category_text": vd.CATEGORY_TEXT,
    }
    (assets / "data.json").write_text(
        json.dumps(_clean(payload), separators=(",", ":"), allow_nan=False), encoding="utf-8")
    src = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    shutil.copyfile(src, assets / "plotly.min.js")
    here = Path(__file__).parent / "site_static"
    for f in ["index.html", "site.js", "site.css"]:
        dest = out / f if f == "index.html" else assets / f
        shutil.copyfile(here / f, dest)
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
