"""Phase 11: interactive dashboard (Streamlit).

Pick a country and see its two-axis risk profile against the Canada/US/UK advisories,
plus the divergence list and the archetype map.

Run: streamlit run src/travel_risk/viz/dashboard.py
(reads data/processed/dashboard_*.csv; build them with
 python -c "from travel_risk.viz import data; data.build()")
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from travel_risk.viz import charts
from travel_risk.viz import data as vd

st.set_page_config(page_title="Travel advisories vs measured risk", layout="wide")

LABEL_HELP = {
    "in line": "The rating is within what the evidence supports.",
    "above harm and stability": "Rated higher than measured harm AND political stability "
                                "support: the rating rests on risks outside the data "
                                "(detention, hostility to the issuing state, regional threats).",
    "above harm, in line with stability": "Rated higher than measured harm supports, but in "
                                          "line once political instability is counted.",
    "below harm and stability": "Rated lower than measured harm and stability support.",
    "below harm, in line with stability": "Rated lower than measured harm supports; the "
                                          "place is politically stable, which is what the "
                                          "ratings mostly track.",
    "above the full model only": "In line with measured harm, but higher than harm plus "
                                 "stability would predict.",
    "below the full model only": "In line with measured harm, but lower than harm plus "
                                 "stability would predict.",
    "insufficient evidence": "Too few measures (3+ of 5 missing) to judge.",
}


@st.cache_data
def _load() -> dict[str, pd.DataFrame]:
    return vd.load()


def _dark() -> bool:
    """Chart mode: an explicitly configured theme (theme.base) wins; otherwise follow the
    theme the viewer's browser is showing."""
    base = st.get_option("theme.base")
    if base in ("light", "dark"):
        return base == "dark"
    try:
        return st.context.theme.type == "dark"
    except Exception:
        return False


def _plot(fig, key: str) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, key=key,
                    config={"displayModeBar": False, "scrollZoom": False})


def country_tab(d: dict, iso3: str, dark: bool) -> None:
    c = d["countries"].set_index("iso3").loc[iso3]
    st.header(c["name"])
    st.caption(f"{c['region']} · {c['income_group']} · archetype: **{c['archetype']}**"
               + (" (uncertain assignment)" if str(c.get("uncertain")) == "True" else ""))

    cols = st.columns(3)
    for col, (issuer, name) in zip(cols, vd.ISSUERS.items()):
        lv = c[vd.LEVEL_COL[issuer]]
        regional = {"canada": c["ca_regional"], "uk": c["uk_regional"]}.get(issuer)
        col.metric(name, "-" if pd.isna(lv) else f"{int(lv)} / 3")
        col.caption(charts.level_text(issuer, lv)
                    + (" · plus regional warnings" if str(regional) == "True" else ""))
    if isinstance(c["us_tags"], str) and c["us_tags"]:
        st.caption(f"US risk tags: {c['us_tags']}")

    left, right = st.columns(2)
    with left:
        st.subheader("Where it sits on the two risk axes")
        _plot(charts.axes_scatter(d["countries"], iso3, dark), "axes")
        st.caption("Serious counted harm (homicide, road and conflict deaths per 100k) and "
                   "perceived danger (Gallup, Numbeo) are kept as separate axes, never "
                   "averaged. 0 = typical rated place.")
    with right:
        st.subheader("Measured profile")
        _plot(charts.profile_bars(d["countries"], iso3, dark), "profile")
        st.caption("Bar = how much more dangerous than other rated places (percentile); "
                   "label = the measured value. Stability and voice & accountability are "
                   "flipped, so a long bar means less stable or less free.")

    st.subheader("Rating vs what the evidence supports")
    _plot(charts.expected_levels(d["divergence"], iso3, dark), "expected")
    dv = d["divergence"][d["divergence"]["iso3"] == iso3].set_index("issuer")
    for issuer, name in vd.ISSUERS.items():
        if issuer in dv.index:
            lab = dv.at[issuer, "label"]
            note = "" if str(dv.at[issuer, "check_agrees"]) != "False" or lab == "in line" \
                else " *(depends on the model: the tree model disagrees)*"
            st.markdown(f"**{name}:** {lab}{note}. {LABEL_HELP.get(lab, '')}")
    st.caption("Expected levels come from ordinal logistic models fitted on the other "
               "countries (out of fold). 'Measured harm' = homicide, road deaths, conflict "
               "deaths and perceived danger.")

    st.subheader("How Americans died there vs what the advisories write about")
    fig = charts.mix_bars(d["mix"], iso3, dark)
    if fig is None:
        st.info("Fewer than 10 US deaths in the five fatal categories (2002-2023), so no "
                "cause mix is shown.")
    else:
        _plot(fig, "mix")
        st.caption("US deaths: State Department deaths-abroad archive, 2002-2023 (US "
                   "citizens, residents included). Text: share of each advisory's "
                   "country-specific passages about each risk. Hover for counts; the US "
                   "text often rests on a handful of passages.")

    with st.expander("Data for this country"):
        st.dataframe(dv, width="stretch")
        st.dataframe(d["mix"][d["mix"]["iso3"] == iso3].pivot_table(
            index="source", columns="category", values="share").round(2),
            width="stretch")


def divergence_tab(d: dict, dark: bool) -> None:
    st.header("Rated above or below what measured harm supports")
    st.markdown("Mean over the three issuers of *actual level minus the level measured "
                "harm supports*. Red = rated higher than the data support, blue = lower. "
                "Read red as 'risk outside the measured data' (detention, hostility, "
                "regional threats), not as proof of over-warning.")
    _plot(charts.divergence_map(d["consensus"], dark=dark), "divmap")
    con = d["consensus"].copy()
    way = st.radio("Show", ["All", "Rated above harm", "Rated below harm"], horizontal=True)
    if way == "Rated above harm":
        con = con[con["mean_resid_harm"] > 0].sort_values("mean_resid_harm", ascending=False)
    elif way == "Rated below harm":
        con = con[con["mean_resid_harm"] < 0].sort_values("mean_resid_harm")
    else:
        con = con.reindex(con["mean_resid_harm"].abs().sort_values(ascending=False).index)
    cols = {"name": "place", "mean_resid_harm": "mean residual (logit)",
            "mean_resid_harm_check": "mean residual (check model)",
            "n_above": "issuers flagging above", "n_below": "issuers flagging below",
            "level_canada": "Canada level", "level_us": "US level",
            "level_uk": "UK level (2 = levels 2-3)", "label_canada": "Canada",
            "label_us": "US", "label_uk": "UK"}
    show = con[[c for c in cols if c in con.columns]].rename(columns=cols)
    st.dataframe(show, width="stretch", hide_index=True)
    st.caption("Flags need the model to give under 10% probability to a level that high "
               "(or low). Level 0 holds 40% of places, so low ratings are rarely flagged; "
               "the continuous residual is the fairer view of under-rating. Where the two "
               "models disagree (Dominican Republic, Palestine), the result depends on "
               "extrapolating extreme values.")


def archetype_tab(d: dict, dark: bool) -> None:
    st.header("Kinds of danger: five archetypes")
    st.markdown("k-means on homicide, road deaths, conflict deaths and perceived danger "
                "(Phase 6). The ratings separate armed-conflict places sharply but barely "
                "distinguish road-danger from violent-crime places.")
    _plot(charts.archetype_multiples(d["countries"], dark), "multiples")
    names = [a for a in d["countries"]["archetype"].unique() if not a.startswith("No ")]
    pick = st.selectbox("Map one archetype", sorted(names))
    _plot(charts.archetype_map(d["countries"], pick, dark), "archmap")
    c = d["countries"]
    lv = c.groupby("archetype")[["ca_level", "us_level", "uk_level"]].mean().round(2)
    lv["places"] = c.groupby("archetype").size()
    st.dataframe(lv.rename(columns={"ca_level": "Canada mean level", "us_level": "US",
                                    "uk_level": "UK"}), width="stretch")


def findings_tab() -> None:
    p = vd.REPORTS / "11_synthesis.md"
    if p.exists():
        st.markdown(p.read_text(encoding="utf-8"))
    else:
        st.info("reports/findings/11_synthesis.md not found.")


def main() -> None:
    d = _load()
    dark = _dark()
    c = d["countries"].sort_values("name")
    names = dict(zip(c["name"], c["iso3"]))
    st.sidebar.title("Travel advisories vs measured risk")
    default = list(names).index("Thailand") if "Thailand" in names else 0
    iso3 = names[st.sidebar.selectbox("Country", list(names), index=default)]
    st.sidebar.caption("209 places rated by Canada, the US and the UK. Levels on a common "
                       "0-3 scale. Data: UNODC, WHO, UCDP, WGI, Gallup, Numbeo, US State "
                       "Department deaths abroad, UK FCDO consular data.")
    t1, t2, t3, t4 = st.tabs(["Country profile", "Divergence", "Archetypes", "Findings"])
    with t1:
        country_tab(d, iso3, dark)
    with t2:
        divergence_tab(d, dark)
    with t3:
        archetype_tab(d, dark)
    with t4:
        findings_tab()


main()
