import numpy as np
import pandas as pd
import plotly.graph_objects as go

from travel_risk.viz import charts
from travel_risk.viz.data import CATEGORY_TEXT, PROFILE, percentiles


def _countries(n=12):
    rng = np.random.default_rng(0)
    c = pd.DataFrame({"iso3": [f"C{i:02d}" for i in range(n)],
                      "name": [f"Place {i}" for i in range(n)],
                      "serious_index": rng.normal(size=n), "perceived_index": rng.normal(size=n),
                      "ca_level": rng.integers(0, 4, n).astype(float),
                      "us_level": rng.integers(0, 4, n).astype(float),
                      "uk_level": rng.integers(0, 4, n).astype(float),
                      "archetype": ["Low risk", "Middling", "Road danger + high perceived",
                                    "Violent crime + high perceived",
                                    "Armed conflict + high perceived", "Low risk"] * (n // 6)})
    for col, _, _ in PROFILE:
        if col != "perceived_index":
            c[col] = rng.uniform(0, 30, n)
    return c


def test_percentiles_flip_stability():
    c = _countries()
    p = percentiles(c).set_axis(c["iso3"])
    most_stable = c.set_index("iso3")["ind_political_stability"].idxmax()
    assert p.loc[most_stable, "ind_political_stability"] == p["ind_political_stability"].min()
    assert p.max().max() <= 100


def test_chart_builders_return_figures_in_both_modes():
    c = _countries()
    div = pd.DataFrame({"issuer": ["canada", "us", "uk"], "iso3": "C00",
                        "actual": [1, 2, 0], "expected_harm": [0.5, 1.2, 0.3],
                        "expected_full": [0.8, 1.5, 0.2]})
    mix = pd.DataFrame([(src, cat, 0.2, 10) for src in ["US deaths", "UK text"]
                        for cat in CATEGORY_TEXT], columns=["source", "category", "share", "n"])
    mix["iso3"] = "C00"
    con = c[["iso3", "name"]].assign(mean_resid_harm=np.linspace(-2, 2, len(c)),
                                     level_canada=1.0, level_us=1.0, level_uk=0.0)
    for dark in (False, True):
        figs = [charts.axes_scatter(c, "C00", dark), charts.profile_bars(c, "C00", dark),
                charts.expected_levels(div, "C00", dark), charts.mix_bars(mix, "C00", dark),
                charts.divergence_map(con, dark=dark), charts.archetype_multiples(c, dark),
                charts.archetype_map(c, "Low risk", dark)]
        assert all(isinstance(f, go.Figure) for f in figs)
    assert charts.mix_bars(mix, "C01") is None            # no US death mix -> no chart
    assert charts.level_text("uk", 3.0) == "All travel (whole country)"


def test_site_json_has_no_nan():
    import json
    from travel_risk.viz.site import _clean
    out = _clean({"a": float("nan"), "b": [1.0, float("nan")], "c": {"d": "x"}})
    assert out == {"a": None, "b": [1.0, None], "c": {"d": "x"}}
    json.dumps(out, allow_nan=False)                     # would raise on NaN


def test_markdown_shows_literal_tags_as_text():
    from travel_risk.viz.site_content import _render
    html = _render('Inline tags that split words ("a<b>rbitrary") are removed.')
    assert "<b>" not in html and "&lt;b&gt;" in html


def test_join_names():
    from travel_risk.viz.site_content import _join
    assert _join(["Canada"]) == "Canada"
    assert _join(["Canada", "the UK"]) == "Canada and the UK"
    assert _join(["Canada", "the US", "the UK"]) == "Canada, the US and the UK"


def test_display_names():
    from travel_risk.viz.data import display_name
    assert display_name("Viet Nam") == "Vietnam"
    assert display_name("Korea, Dem. People's Rep.") == "North Korea"
    assert display_name("France") == "France"


def test_reliability_rating_rules():
    from travel_risk.analysis.reliability import rate
    assert rate(0, 0, 0) == "High" and rate(0, 1, 0) == "High"
    assert rate(0, 2, 0) == "Medium" and rate(1, 2, 0) == "Medium"
    assert rate(1, 3, 0) == "Low" and rate(2, 0, 0) == "Low" and rate(0, 0, 3) == "Low"
