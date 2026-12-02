"""Phase 11: Plotly figure builders for the dashboard (no Streamlit import).

Colors follow a validated categorical order (blue, orange, aqua, yellow, magenta), each with
its own light- and dark-mode step; scatter and map forms use at most three hues (others
gray) because more cannot stay distinguishable for colour-blind readers. Divergence uses
a blue <-> gray <-> red diverging scale. Every builder takes dark=True/False.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from travel_risk.viz.data import CATEGORY_TEXT, ISSUERS, LEVEL_TEXT, PROFILE, percentiles

SERIES = {False: ["#3f6fb5", "#c4683a", "#23907a", "#c19a2a", "#a8579a"],
          True: ["#5f8fd8", "#d4773f", "#2ea386", "#b8942e", "#bb69ad"]}
INK = {False: {"text": "#1f2328", "muted": "#6a6f76", "grid": "#ecebe7", "axis": "#c9c6bf",
               "surface": "#ffffff", "context": "#cfcbc3", "mid": "#ebe8e2"},
       True: {"text": "#e6e6e3", "muted": "#9aa0a6", "grid": "#2a2e33", "axis": "#3d4248",
              "surface": "#1a1d21", "context": "#4a4f55", "mid": "#2c2f33"}}
# diverging poles for the warned-more / warned-less maps
DIVERGE = {False: ("#2f5d99", "#b0473a"), True: ("#6f9bd6", "#d6705e")}
# label ink inside a filled segment: white, except near-black on ochre
INSIDE_INK = {False: ["#ffffff", "#ffffff", "#ffffff", "#1f2328", "#ffffff"],
              True: ["#ffffff", "#ffffff", "#ffffff", "#1a1d21", "#ffffff"]}
FONT = '"Inter", system-ui, -apple-system, "Segoe UI", sans-serif'


def _style(fig: go.Figure, dark: bool, height: int, title: str | None = None) -> go.Figure:
    k = INK[dark]
    fig.update_layout(
        height=height, margin=dict(l=20, r=20, t=40 if title else 20, b=20),
        paper_bgcolor=k["surface"], plot_bgcolor=k["surface"],
        font=dict(family=FONT, color=k["text"], size=13),
        title=dict(text=title, font=dict(size=15, color=k["text"]), x=0, xanchor="left")
        if title else None,
        legend=dict(font=dict(color=k["muted"]), orientation="h", x=0, y=1.02,
                    yanchor="bottom"),
        hoverlabel=dict(font=dict(family=FONT)))
    fig.update_xaxes(automargin=True, gridcolor=k["grid"], linecolor=k["axis"],
                     zerolinecolor=k["axis"],
                     tickfont=dict(color=k["muted"]), title_font=dict(color=k["muted"]))
    fig.update_yaxes(automargin=True, gridcolor=k["grid"], linecolor=k["axis"],
                     zerolinecolor=k["axis"],
                     tickfont=dict(color=k["muted"]), title_font=dict(color=k["muted"]))
    return fig


def _levels(r: pd.Series) -> str:
    return " / ".join("-" if pd.isna(r[c]) else str(int(r[c]))
                      for c in ["ca_level", "us_level", "uk_level"])


def _geo(fig: go.Figure, k: dict) -> None:
    """Map frame: places without data (the issuers' own countries, unrated territories)
    are drawn as outlines on the surface, so 'no data' never looks like 'in line'."""
    fig.update_geos(showframe=False, showcoastlines=True, coastlinecolor=k["axis"],
                    projection_type="natural earth", bgcolor=k["surface"],
                    landcolor=k["surface"], showland=True, showcountries=True,
                    countrycolor=k["axis"], countrywidth=0.5)


def axes_scatter(countries: pd.DataFrame, highlight: str | None = None,
                 dark: bool = False) -> go.Figure:
    """Every rated place on the two Phase 5 axes (serious counted harm x perceived
    danger), gray; the selected place in the accent color, labelled."""
    k, s = INK[dark], SERIES[dark]
    c = countries.dropna(subset=["serious_index", "perceived_index"]).copy()
    c["levels"] = c.apply(_levels, axis=1)
    hover = ("<b>%{customdata[0]}</b><br>serious %{x:.2f} SD, perceived %{y:.2f} SD"
             "<br>archetype: %{customdata[1]}<br>levels CA / US / UK: %{customdata[2]}"
             "<extra></extra>")
    fig = go.Figure(go.Scatter(
        x=c["serious_index"], y=c["perceived_index"], mode="markers", name="rated places",
        marker=dict(size=8, color=k["context"], line=dict(width=1, color=k["surface"])),
        customdata=c[["name", "archetype", "levels"]], hovertemplate=hover))
    if highlight is not None and highlight in set(c["iso3"]):
        h = c[c["iso3"] == highlight]
        fig.add_trace(go.Scatter(
            x=h["serious_index"], y=h["perceived_index"], mode="markers+text",
            name=h["name"].iloc[0], text=h["name"], textposition="top center",
            textfont=dict(color=k["text"]),
            marker=dict(size=14, color=s[0], line=dict(width=2, color=k["surface"])),
            customdata=h[["name", "archetype", "levels"]], hovertemplate=hover))
    fig.add_hline(y=0, line=dict(color=k["axis"], width=1))
    fig.add_vline(x=0, line=dict(color=k["axis"], width=1))
    fig.update_xaxes(title="Serious counted harm (SD from typical)", zeroline=False)
    fig.update_yaxes(title="Perceived danger (SD from typical)", zeroline=False)
    fig.update_layout(showlegend=False)
    return _style(fig, dark, 420)


def profile_bars(countries: pd.DataFrame, iso3: str, dark: bool = False) -> go.Figure:
    """The selected place's measured profile as danger percentiles among rated places
    (100 = most dangerous), with the raw value in the label."""
    k, s = INK[dark], SERIES[dark]
    pct = percentiles(countries).loc[iso3]
    raw = countries.set_index("iso3").loc[iso3]
    rows = []
    for col, label, worse in PROFILE:
        v = raw[col]
        txt = "no data" if pd.isna(v) else (f"{v:.2f}" if abs(v) < 10 else f"{v:,.0f}")
        rows.append((label, pct[col], txt))
    d = pd.DataFrame(rows, columns=["label", "pct", "raw"]).iloc[::-1]
    fig = go.Figure(go.Bar(
        x=d["pct"].fillna(0), y=d["label"], orientation="h", marker=dict(color=s[0]),
        text=[f"{r}" for r in d["raw"]], textposition="outside", cliponaxis=False,
        textfont=dict(color=k["text"]),
        customdata=d[["raw"]], width=0.55,
        hovertemplate="<b>%{y}</b><br>value %{customdata[0]}<br>"
                      "more dangerous than %{x:.0f}% of rated places<extra></extra>"))
    fig.add_vline(x=50, line=dict(color=k["axis"], width=1, dash="dot"))
    fig.update_xaxes(range=[0, 115], title="Danger percentile (50 = median)",
                     tickvals=[0, 25, 50, 75, 100])
    fig.update_layout(showlegend=False, bargap=0.35)
    return _style(fig, dark, 330)


def expected_levels(div: pd.DataFrame, iso3: str, dark: bool = False) -> go.Figure:
    """Per issuer: the actual level vs the level measured harm supports (harm lens) and
    the level harm + political stability supports (full lens). 0-3 scale; the UK's 2 and 3
    are merged (Phase 8)."""
    k, s = INK[dark], SERIES[dark]
    d = div[div["iso3"] == iso3].set_index("issuer").reindex(list(ISSUERS))
    y = [ISSUERS[i] for i in d.index]
    fig = go.Figure()
    marks = [("expected_harm", "Supported by measured harm", s[1], "diamond"),
             ("expected_full", "... plus political stability", s[2], "square"),
             ("actual", "Actual level", s[0], "circle")]
    for col, name, color, symbol in marks:
        fig.add_trace(go.Scatter(
            x=d[col], y=y, mode="markers", name=name,
            marker=dict(size=14 if col == "actual" else 12, color=color, symbol=symbol,
                        line=dict(width=2, color=k["surface"])),
            hovertemplate=f"<b>%{{y}}</b><br>{name}: %{{x:.2f}}<extra></extra>"))
    for issuer, r in d.iterrows():
        if pd.notna(r["actual"]) and pd.notna(r["expected_harm"]):
            fig.add_shape(type="line", x0=r["expected_harm"], x1=r["actual"],
                          y0=ISSUERS[issuer], y1=ISSUERS[issuer],
                          line=dict(color=k["axis"], width=2), layer="below")
    fig.update_xaxes(range=[-0.2, 3.2], tickvals=[0, 1, 2, 3],
                     title="Common 0-3 scale (UK: 2 = levels 2-3)")
    fig.update_yaxes(autorange="reversed")
    return _style(fig, dark, 260)


def mix_bars(mix: pd.DataFrame, iso3: str, dark: bool = False) -> go.Figure | None:
    """How Americans died there vs what each advisory's text covers, over the same five
    fatal categories (100% bars, fixed category order). None if no US death mix."""
    k, s = INK[dark], SERIES[dark]
    d = mix[mix["iso3"] == iso3]
    if not (d["source"] == "US deaths").any():
        return None
    order = ["US deaths", "Canada text", "US text", "UK text"]
    rows = [o for o in order if (d["source"] == o).any()]
    fig = go.Figure()
    for i, (cat, label) in enumerate(CATEGORY_TEXT.items()):
        g = d[d["category"] == cat].set_index("source").reindex(rows)
        unit = ["deaths" if r == "US deaths" else "text chunks" for r in rows]
        fig.add_trace(go.Bar(
            y=rows, x=g["share"], name=label, orientation="h",
            marker=dict(color=s[i], line=dict(width=2, color=k["surface"])),
            text=[f"{v:.0%}" if v >= 0.08 else "" for v in g["share"].fillna(0)],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color=INSIDE_INK[dark][i]),
            customdata=np.c_[g["n"].fillna(0).astype(int), unit],
            hovertemplate=f"<b>%{{y}}</b><br>{label}: %{{x:.0%}}"
                          "<br>based on %{customdata[0]} %{customdata[1]}<extra></extra>"))
    fig.update_layout(barmode="stack", bargap=0.35, legend=dict(traceorder="normal"))
    fig.update_xaxes(range=[0, 1], tickformat=".0%", title="Share of the five fatal categories")
    fig.update_yaxes(autorange="reversed")
    return _style(fig, dark, 300)


def divergence_map(consensus: pd.DataFrame, column: str = "mean_resid_harm",
                   dark: bool = False) -> go.Figure:
    """World map of the mean residual over the three issuers: red = rated above what
    measured harm supports, blue = below, gray = in line."""
    k = INK[dark]
    lo, hi = DIVERGE[dark]
    scale = [[0.0, lo], [0.5, k["mid"]], [1.0, hi]]
    c = consensus.copy()
    c["levels"] = c.apply(lambda r: " / ".join(
        "-" if pd.isna(r[f"level_{i}"]) else str(int(r[f"level_{i}"]))
        for i in ["canada", "us", "uk"]), axis=1)
    fig = go.Figure(go.Choropleth(
        locations=c["iso3"], z=c[column].clip(-2, 2), zmin=-2, zmax=2, zmid=0,
        colorscale=scale, marker_line_color=k["surface"], marker_line_width=0.5,
        colorbar=dict(title=dict(text="levels", font=dict(color=k["muted"])),
                      tickvals=[-2, -1, 0, 1, 2],
                      ticktext=["-2 below", "-1", "0 in line", "+1", "+2 above"],
                      tickfont=dict(color=k["muted"]), len=0.8),
        customdata=c[["name", "levels", column]],
        hovertemplate="<b>%{customdata[0]}</b><br>levels CA / US / UK: %{customdata[1]}"
                      "<br>mean residual: %{customdata[2]:+.2f}<extra></extra>"))
    _geo(fig, k)
    return _style(fig, dark, 460)


def archetype_multiples(countries: pd.DataFrame, dark: bool = False) -> go.Figure:
    """Small multiples on the two axes: each panel shows one archetype in the accent
    color over every other rated place in gray (five hues on one scatter would not stay
    distinguishable)."""
    k, s = INK[dark], SERIES[dark]
    c = countries.dropna(subset=["serious_index", "perceived_index"])
    order = ["Low risk", "Middling", "Road danger", "Violent crime", "Armed conflict"]
    present = {a.split(" + ")[0]: a for a in set(c["archetype"]) if not a.startswith("No ")}
    names = [present[o] for o in order if o in present]
    size = countries["archetype"].value_counts()
    short = lambda n: n.replace(" + high perceived", "")
    fig = make_subplots(rows=2, cols=3, subplot_titles=[f"{short(n)} ({size[n]} places)"
                                                        for n in names],
                        shared_xaxes=True, shared_yaxes=True,
                        horizontal_spacing=0.04, vertical_spacing=0.12)
    for i, name in enumerate(names):
        r, col = divmod(i, 3)
        rest, sel = c[c["archetype"] != name], c[c["archetype"] == name]
        fig.add_trace(go.Scatter(x=rest["serious_index"], y=rest["perceived_index"],
                                 mode="markers", marker=dict(size=6, color=k["context"]),
                                 hoverinfo="skip", showlegend=False), r + 1, col + 1)
        fig.add_trace(go.Scatter(
            x=sel["serious_index"], y=sel["perceived_index"], mode="markers",
            marker=dict(size=8, color=s[0], line=dict(width=1, color=k["surface"])),
            customdata=sel[["name"]], showlegend=False,
            hovertemplate="<b>%{customdata[0]}</b><br>counted deaths %{x:+.2f}, feels unsafe %{y:+.2f}"
                          "<extra></extra>"), r + 1, col + 1)
    fig.update_annotations(font=dict(size=12, color=k["text"]))
    fig.update_xaxes(title_text="Counted deaths (0 = typical)", row=2)
    fig.update_yaxes(title_text="Feels unsafe (0 = typical)", col=1)
    return _style(fig, dark, 560)


def archetype_map(countries: pd.DataFrame, archetype: str, dark: bool = False) -> go.Figure:
    """World map: the chosen archetype in the accent color, other rated places gray."""
    k, s = INK[dark], SERIES[dark]
    c = countries.copy()
    c["in"] = (c["archetype"] == archetype).astype(int)
    fig = go.Figure(go.Choropleth(
        locations=c["iso3"], z=c["in"], zmin=0, zmax=1,
        colorscale=[[0, k["context"]], [1, s[0]]], showscale=False,
        marker_line_color=k["surface"], marker_line_width=0.5,
        customdata=c[["name", "archetype"]],
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>"))
    _geo(fig, k)
    return _style(fig, dark, 420)


def level_text(issuer: str, level: float | None) -> str:
    if level is None or pd.isna(level):
        return "no advisory"
    return LEVEL_TEXT[issuer][int(level)]
