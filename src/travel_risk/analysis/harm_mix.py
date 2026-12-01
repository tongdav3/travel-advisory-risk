"""Phase 10: advisory vs actual harm, normalization-free.

For each country, the MIX of how US citizens died there (road, homicide, terrorism and
conflict, drowning, disaster; State Department deaths-abroad archive) is compared with the
mix of what each advisory's text emphasizes over the same categories (Phase 7 tags). Both
are within-country shares renormalized over the same five categories, so no traveler
denominator is needed (CLAUDE.md: composition only, never raw counts).

Text mix: per advisory, the number of chunks tagged with each category's labels, divided
by their sum. Model tags (all issuers) and, as a model-free check, the issuer's own topic
headings (Canada, UK). The rating itself is compared with the death mix too.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from travel_risk.config import load_config, resolve
from travel_risk.text import zero_shot as z

CFG = load_config()
HCFG = CFG["harm_mix"]
CATS = list(HCFG["categories"])
INTERIM = resolve("interim", CFG)
REPORTS = resolve("reports", CFG)
FIGURES = resolve("figures", CFG)
LEVEL = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}


# --------------------------------------------------------------------------- mixes

def death_counts(window: str = "primary") -> pd.DataFrame:
    """US deaths per country in the five categories, for a configured year window."""
    y0, y1 = CFG["sources"]["outcomes"]["us_deaths"]["window"][window]
    d = pd.read_csv(INTERIM / "us_deaths_clean.csv", keep_default_na=False, na_values=[""])
    d = d.dropna(subset=["iso3"])
    d = d[d["year"].between(y0, y1)]
    cause_to_cat = {c: cat for cat, (causes, _) in HCFG["categories"].items() for c in causes}
    d["cat"] = d["cause"].map(cause_to_cat)
    return (d.dropna(subset=["cat"]).groupby(["iso3", "cat"]).size()
             .unstack("cat", fill_value=0).reindex(columns=CATS, fill_value=0))


def death_mix(window: str = "primary", min_deaths: int | None = None) -> pd.DataFrame:
    """Shares of the five categories among a country's US deaths in them; places with
    fewer than `min_deaths` such deaths are left out. Adds n_deaths."""
    n_min = HCFG["min_deaths"] if min_deaths is None else min_deaths
    c = death_counts(window)
    n = c.sum(axis=1)
    out = c.div(n, axis=0)[n >= n_min]
    out["n_deaths"] = n[n >= n_min]
    return out


def _passages() -> pd.DataFrame:
    return pd.read_csv(z.PASSAGES, keep_default_na=False, na_values=[""])


def chunk_tags(shift: float = 0.0, p: pd.DataFrame | None = None) -> pd.DataFrame:
    """0/1 per chunk and category from the Phase 7 model tags (cached scores)."""
    p = _passages() if p is None else p
    t = z.tagged(z.tag_risk_factors(p["text"]), shift)
    out = pd.DataFrame({cat: t[labels].max(axis=1)
                        for cat, (_, labels) in HCFG["categories"].items()})
    return out.join(p[["issuer", "iso3"]])


def heading_tags(p: pd.DataFrame | None = None) -> pd.DataFrame:
    """0/1 per chunk and category from the issuer's own heading (Canada, UK only)."""
    p = _passages() if p is None else p
    p = p[p["issuer"].isin(["canada", "uk"])]
    out = pd.DataFrame({cat: p["silver"].isin(labels).astype(float)
                        for cat, (_, labels) in HCFG["categories"].items()})
    return out.join(p[["issuer", "iso3"]])


def text_mix(tags: pd.DataFrame) -> pd.DataFrame:
    """Per (issuer, iso3): shares of the five categories among the advisory's chunks
    tagged with any of them; n_chunks = that total (0 -> no shares)."""
    c = tags.groupby(["issuer", "iso3"])[CATS].sum()
    n = c.sum(axis=1)
    out = c.div(n.where(n > 0), axis=0)
    out["n_chunks"] = n
    return out


def compare(dm: pd.DataFrame, tm: pd.DataFrame) -> pd.DataFrame:
    """Long table: issuer, iso3, category, death share, text share, gap (text - death),
    for places with both a death mix and a text mix."""
    rows = []
    for issuer, t in tm.groupby(level="issuer"):
        t = t.droplevel("issuer")
        both = dm.index.intersection(t.index[t["n_chunks"] > 0])
        for cat in CATS:
            rows.append(pd.DataFrame({"issuer": issuer, "iso3": both, "category": cat,
                                      "death_share": dm.loc[both, cat].to_numpy(),
                                      "text_share": t.loc[both, cat].to_numpy()}))
    out = pd.concat(rows, ignore_index=True)
    out["gap"] = out["text_share"] - out["death_share"]
    return out


# --------------------------------------------------------------------------- results

def common_places(cmp: pd.DataFrame) -> pd.Index:
    """Places every issuer in `cmp` covers."""
    k = cmp.groupby("iso3")["issuer"].nunique()
    return k.index[k == cmp["issuer"].nunique()]


def pooled(cmp: pd.DataFrame, common: bool = True) -> pd.DataFrame:
    """Mean death share and mean text share per issuer and category (each country counts
    once), and their ratio (text per unit of death share). common=True restricts to the
    places every issuer in `cmp` covers, so issuers are compared on the same countries."""
    if common:
        cmp = cmp[cmp["iso3"].isin(common_places(cmp))]
    g = cmp.groupby(["issuer", "category"], sort=False)
    out = g[["death_share", "text_share"]].mean()
    out["ratio"] = out["text_share"] / out["death_share"]
    out["n"] = g.size()
    return out.round(3)


def dominance(cmp: pd.DataFrame, a: str = "road", b: str = "terrorism_conflict") -> pd.DataFrame:
    """Within each country, is a larger than b among deaths, and in the text? Counts per
    issuer: places where deaths say a > b, and how many of those the text reverses."""
    w = cmp.pivot_table(index=["issuer", "iso3"], columns="category",
                        values=["death_share", "text_share"])
    d_ab = w[("death_share", a)] > w[("death_share", b)]
    t_ab = w[("text_share", a)] > w[("text_share", b)]
    t_ba = w[("text_share", b)] > w[("text_share", a)]
    df = pd.DataFrame({"deaths_a_gt_b": d_ab, "text_a_gt_b": t_ab, "text_b_gt_a": t_ba})
    g = df.groupby(level="issuer")
    return pd.DataFrame({
        "places": g.size(),
        f"deaths: {a} > {b}": g["deaths_a_gt_b"].sum(),
        f"of those, text: {b} > {a}": g.apply(lambda x: (x["deaths_a_gt_b"] & x["text_b_gt_a"]).sum()),
        f"deaths: {b} > {a}": g.apply(lambda x: (~x["deaths_a_gt_b"]).sum()),
        f"of those, text: {a} > {b}": g.apply(lambda x: (~x["deaths_a_gt_b"] & x["text_a_gt_b"]).sum()),
    })


def tracking(cmp: pd.DataFrame) -> pd.DataFrame:
    """Across countries, does more of a cause among deaths come with more of it in the text?
    Spearman per issuer and category."""
    from scipy import stats
    rows = []
    for (issuer, cat), g in cmp.groupby(["issuer", "category"], sort=False):
        rho, p = stats.spearmanr(g["death_share"], g["text_share"])
        rows.append({"issuer": issuer, "category": cat, "n": len(g),
                     "rho": round(float(rho), 3), "p": round(float(p), 4)})
    return pd.DataFrame(rows)


def rating_vs_mix(dm: pd.DataFrame) -> pd.DataFrame:
    """Spearman between each issuer's level and each death share (rated places)."""
    from scipy import stats
    from travel_risk.models import train
    a = train.load()
    d = dm.join(a[list(LEVEL.values())], how="inner")
    rows = []
    for issuer, col in LEVEL.items():
        for cat in CATS:
            x = d[[cat, col]].dropna()
            rho, p = stats.spearmanr(x[cat], x[col])
            rows.append({"issuer": issuer, "category": cat, "n": len(x),
                         "rho": round(float(rho), 3), "p": round(float(p), 4)})
    return pd.DataFrame(rows)


def distance(cmp: pd.DataFrame) -> pd.DataFrame:
    """Per issuer and place: total-variation distance between the death mix and the text
    mix (0 = identical, 1 = disjoint), and the most over- and under-weighted category."""
    w = cmp.pivot_table(index=["issuer", "iso3"], columns="category", values="gap")[CATS]
    out = pd.DataFrame({"tv_distance": 0.5 * w.abs().sum(axis=1),
                        "most_overweighted": w.idxmax(axis=1),
                        "overweight": w.max(axis=1),
                        "most_underweighted": w.idxmin(axis=1),
                        "underweight": w.min(axis=1)})
    return out.round(3)


def robustness(dm: pd.DataFrame) -> pd.DataFrame:
    """Text/death ratio per category and issuer under alternative constructions: model
    thresholds -0.1 / +0.1, at least 30 deaths, the 2018-2023 window, and heading-based
    text (Canada, UK)."""
    p = _passages()
    base = text_mix(chunk_tags(p=p))
    variants = {
        "main": (dm, base),
        "thresholds -0.1": (dm, text_mix(chunk_tags(-0.1, p))),
        "thresholds +0.1": (dm, text_mix(chunk_tags(+0.1, p))),
        f">= {HCFG['robust_min_deaths']} deaths": (death_mix(min_deaths=HCFG["robust_min_deaths"]), base),
        "2018-2023 deaths": (death_mix("sensitivity"), base),
        "issuer headings": (dm, text_mix(heading_tags(p))),
    }
    out = []
    for name, (d, t) in variants.items():
        r = pooled(compare(d, t), common=False)["ratio"].rename(name)
        out.append(r)
    return pd.concat(out, axis=1)


def uk_consular_check() -> pd.DataFrame:
    """Supplementary: the UK's own consular case mix (2019-2024) vs UK text emphasis
    (Phase 7). Crime-victim share vs crime emphasis; detention share vs detention."""
    from scipy import stats
    from travel_risk.models import train
    a = train.load()
    e = z.load_emphasis().loc["uk"]
    pairs = [("ukc_crime_victims_share", "emph_crime"),
             ("ukc_detentions_share", "emph_arbitrary_detention"),
             ("ukc_deaths_share", "emph_road_safety")]
    rows = []
    for case, emph in pairs:
        d = pd.concat([a[case], e[emph]], axis=1, join="inner").dropna()
        rho, p = stats.spearmanr(d[case], d[emph])
        rows.append({"uk_case_share": case, "uk_text": emph, "n": len(d),
                     "rho": round(float(rho), 3), "p": round(float(p), 4)})
    return pd.DataFrame(rows)


def plot_pooled(pool: pd.DataFrame, heading_pool: pd.DataFrame | None = None) -> None:
    """100% bars: the death mix next to each issuer's text mix (and heading mix)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = {"US deaths": pool.xs("us", level="issuer")["death_share"]}
    for issuer in ["canada", "us", "uk"]:
        rows[f"{issuer} text (model)"] = pool.xs(issuer, level="issuer")["text_share"]
    if heading_pool is not None:
        for issuer in ["canada", "uk"]:
            rows[f"{issuer} headings"] = heading_pool.xs(issuer, level="issuer")["text_share"]
    m = pd.DataFrame(rows).T[CATS]
    m = m.div(m.sum(axis=1), axis=0)
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(m) + 1.2))
    left = np.zeros(len(m))
    colors = ["#4c72b0", "#c44e52", "#8172b2", "#64b5cd", "#ccb974"]
    for cat, col in zip(CATS, colors):
        ax.barh(range(len(m)), m[cat], left=left, color=col, label=cat.replace("_", " / "))
        for i, (l, v) in enumerate(zip(left, m[cat])):
            if v > 0.06:
                ax.text(l + v / 2, i, f"{v:.0%}", ha="center", va="center", fontsize=8, color="w")
        left += m[cat].to_numpy()
    ax.set_yticks(range(len(m)), m.index)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("share of the five fatal categories (country mean, same countries)")
    ax.legend(ncol=5, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    ax.set_title("How Americans died vs what the advisories write about")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "10_mix.png", dpi=130, bbox_inches="tight")
    plt.close(fig)
