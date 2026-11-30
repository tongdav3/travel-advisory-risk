"""Phase 3: profiling, distributions, outliers, correlation.

profile():     missingness per variable and tier, and whether missingness tracks the
               advisory level (missing-not-at-random check).
univariate():  distributions, skew, kurtosis; histogram grid.
outliers():    IQR and z-score flags (interpreted further in analysis/anomaly.py).
correlation(): Spearman advisory-vs-indicator and indicator matrix (pairwise n kept),
               heatmap, and multicollinearity (VIF) on the predictor sets.

All functions take the Phase 2 feature table (data/processed/features.csv) and return
DataFrames; figures go to outputs/figures/03_*.png.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from travel_risk.config import load_config, resolve

CFG = load_config()
FIGURES = resolve("figures", CFG)

ADVISORY = ["ca_level", "us_level", "uk_level"]
INDICATORS = ["ind_homicide", "ind_homicide_log", "ind_road_deaths",
              "ind_political_stability", "ind_conflict_total", "ind_conflict_state",
              "ind_conflict_nonstate", "ind_conflict_onesided"]
# Raw counts (usd_n, ukc_*_mid) are kept only to show the exposure problem; composition
# shares are the usable counted evidence.
RAW_COUNTS = ["usd_n", "ukc_deaths_mid", "ukc_detentions_mid", "ukc_hospitalisations_mid",
              "ukc_crime_victims_mid"]
COUNTED = ["usd_share_road", "usd_share_homicide", "usd_share_terrorism_conflict",
           "ukc_deaths_share", "ukc_detentions_share", "ukc_hospitalisations_share",
           "ukc_crime_victims_share"] + RAW_COUNTS
PERCEIVED = ["per_gallup_loi", "per_numbeo_crime"]
TIERS = {"advisory": ADVISORY, "indicator": INDICATORS, "counted": COUNTED,
         "perceived": PERCEIVED}
# predictor sets for VIF: the objective spine (+ income), adding conflict, then perception
_SPINE = ["ind_homicide_log", "ind_road_deaths", "ind_political_stability", "income_ord"]
VIF_SETS = {
    "spine": _SPINE,
    "spine+conflict": _SPINE + ["ind_conflict_total_log"],
    "spine+conflict+perceived": _SPINE + ["ind_conflict_total_log", "per_gallup_loi",
                                          "per_numbeo_crime"],
}


def load(path=None) -> pd.DataFrame:
    path = path or resolve("processed", CFG) / "features.csv"
    return pd.read_csv(path, index_col="iso3", keep_default_na=False, na_values=[""])


def analysis_set(df: pd.DataFrame) -> pd.DataFrame:
    """Countries rated by all three issuers (the population every later phase studies)."""
    return df[df[ADVISORY].notna().all(axis=1)]


def _save(fig, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"03_{name}.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- profile

def profile(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return a data-quality profile: missingness, coverage, dtypes, and an MNAR check.

    `mnar`: for each source, the mean advisory level (average of the three issuers) among
    rated countries that HAVE the measure vs those that LACK it, with a Mann-Whitney
    p-value. A large gap means the measure is missing not at random, so complete-case
    analyses shift toward safer (or riskier) countries.
    """
    a = analysis_set(df)
    rows = []
    for tier, cols in TIERS.items():
        for c in cols:
            s = a[c]
            rows.append({"tier": tier, "variable": c, "n": int(s.notna().sum()),
                         "missing_pct": round(s.isna().mean() * 100, 1),
                         "unique": int(s.nunique())})
    prof = pd.DataFrame(rows)

    level = a[ADVISORY].mean(axis=1)
    mn = []
    for c in ["ind_homicide", "ind_road_deaths", "ind_political_stability",
              "ind_conflict_total", "usd_share_road", "ukc_deaths_share", "per_gallup_loi",
              "per_numbeo_crime"]:
        has = a[c].notna()
        p = stats.mannwhitneyu(level[has], level[~has]).pvalue if (~has).sum() >= 3 else np.nan
        mn.append({"variable": c, "n_have": int(has.sum()), "n_missing": int((~has).sum()),
                   "mean_level_have": round(level[has].mean(), 2),
                   "mean_level_missing": round(level[~has].mean(), 2),
                   "mannwhitney_p": round(p, 4)})
    mnar = pd.DataFrame(mn)

    cols = [c for t in TIERS.values() for c in t]
    fig, ax = plt.subplots(figsize=(10, 6))
    order = level.sort_values().index
    sns.heatmap(a.loc[order, cols].isna().T, cbar=False, cmap=["#3b75af", "#e6e6e6"], ax=ax)
    ax.set(xticks=[], xlabel="countries, sorted by mean advisory level (low -> high)",
           title="Missingness (grey = missing), countries rated by all three issuers")
    _save(fig, "missingness")
    return {"profile": prof, "mnar": mnar}


# --------------------------------------------------------------------------- univariate

def univariate(df: pd.DataFrame) -> pd.DataFrame:
    """Plot and summarize per-feature distributions."""
    a = analysis_set(df)
    cols = INDICATORS + COUNTED + PERCEIVED
    desc = a[cols].describe().T[["count", "mean", "std", "min", "50%", "max"]]
    desc["skew"] = a[cols].skew()
    desc["kurtosis"] = a[cols].kurt()
    desc["zeros_pct"] = (a[cols] == 0).mean() * 100
    desc = desc.round(3)

    plot_cols = ADVISORY + cols
    n = len(plot_cols)
    rows = int(np.ceil(n / 4))
    fig, axes = plt.subplots(rows, 4, figsize=(14, 2.6 * rows))
    for ax, c in zip(axes.flat, plot_cols):
        s = a[c].dropna()
        if c in ADVISORY:
            s.value_counts().sort_index().plot.bar(ax=ax, color="#3b75af")
        else:
            ax.hist(s, bins=25, color="#3b75af")
        ax.set_title(f"{c} (n={len(s)})", fontsize=9)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.tight_layout()
    _save(fig, "distributions")
    return desc


# --------------------------------------------------------------------------- outliers

def outliers(df: pd.DataFrame, k: float = 1.5, z: float = 3.0) -> pd.DataFrame:
    """Flag univariate outliers via IQR (k x IQR beyond the quartiles) and |z| > z.

    Raw counts (usd_n, ukc_*) are flagged on log1p: they are rank-based evidence, and on
    the raw scale every large tourist destination is an 'outlier' by construction.
    Homicide is flagged on its log scale only.
    """
    a = analysis_set(df)
    rows = []
    for c in INDICATORS + COUNTED + PERCEIVED:
        if c == "ind_homicide":
            continue
        s = a[c].dropna()
        x = np.log1p(s) if (c in RAW_COUNTS or c.startswith("ind_conflict")) else s
        q1, q3 = x.quantile([0.25, 0.75])
        lo, hi = q1 - k * (q3 - q1), q3 + k * (q3 - q1)
        zs = (x - x.mean()) / x.std()
        for iso in s.index:
            iqr_flag = bool(x[iso] < lo or x[iso] > hi)
            z_flag = bool(abs(zs[iso]) > z)
            if iqr_flag or z_flag:
                rows.append({"iso3": iso, "name": a.at[iso, "name"], "variable": c,
                             "value": round(float(s[iso]), 3),
                             "side": "high" if x[iso] > x.median() else "low",
                             "iqr": iqr_flag, "z": z_flag, "z_score": round(float(zs[iso]), 2)})
    return pd.DataFrame(rows).sort_values(["variable", "z_score"], ascending=[True, False])


# --------------------------------------------------------------------------- correlation

def _spearman_table(a: pd.DataFrame, xs: list[str], ys: list[str]) -> pd.DataFrame:
    rows = []
    for x in xs:
        for y in ys:
            if x == y:
                rows.append({"x": x, "y": y, "n": int(a[x].notna().sum()), "rho": 1.0, "p": 0.0})
                continue
            d = a[[x, y]].dropna()
            rho, p = stats.spearmanr(d[x], d[y]) if len(d) > 3 else (np.nan, np.nan)
            rows.append({"x": x, "y": y, "n": len(d), "rho": round(float(rho), 3), "p": p})
    return pd.DataFrame(rows)


def vif(a: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """VIF_j = 1 / (1 - R^2_j), regressing each standardized predictor on the others
    (complete cases)."""
    X = a[cols].dropna()
    X = (X - X.mean()) / X.std()
    out = []
    for c in cols:
        y = X[c].values
        others = np.column_stack([np.ones(len(X)), X.drop(columns=c).values])
        beta, *_ = np.linalg.lstsq(others, y, rcond=None)
        r2 = 1 - ((y - others @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        out.append({"variable": c, "vif": round(1 / (1 - r2), 2), "n": len(X)})
    return pd.DataFrame(out)


def correlation(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Spearman correlations, heatmap, and VIF for multicollinearity."""
    a = analysis_set(df)
    measures = [c for c in INDICATORS if c != "ind_homicide_log"] + COUNTED + PERCEIVED + \
        ["income_ord"]
    t = _spearman_table(a, ADVISORY, measures)
    adv_vs = t.pivot(index="y", columns="x", values="rho").loc[measures, ADVISORY]
    adv_vs["n_min"] = t.groupby("y")["n"].min().loc[measures]
    adv_vs["p_max"] = t.groupby("y")["p"].max().loc[measures]
    cols = ADVISORY + measures
    long = _spearman_table(a, cols, cols)
    matrix = long.pivot(index="x", columns="y", values="rho").loc[cols, cols]

    fig, ax = plt.subplots(figsize=(11, 9))
    sns.heatmap(matrix.astype(float), cmap="RdBu_r", center=0, vmin=-1, vmax=1,
                annot=True, fmt=".2f", annot_kws={"size": 6}, ax=ax)
    ax.set_title("Spearman correlation, rated countries (pairwise complete)")
    _save(fig, "spearman_heatmap")

    vifs = pd.concat([vif(a, c).assign(set=name) for name, c in VIF_SETS.items()])
    return {"advisory_vs_measures": adv_vs, "matrix": matrix, "pairs": long, "vif": vifs}


# --------------------------------------------------------------------------- follow-ups

def partial_spearman(a: pd.DataFrame, x: str, y: str, z: str) -> tuple[float, int]:
    """Spearman correlation of x and y after removing a linear rank effect of z."""
    r = a[[x, y, z]].dropna().rank()
    rx = r[x] - np.polyval(np.polyfit(r[z], r[x], 1), r[z])
    ry = r[y] - np.polyval(np.polyfit(r[z], r[y], 1), r[z])
    return round(float(np.corrcoef(rx, ry)[0, 1]), 3), len(r)


def partials(df: pd.DataFrame) -> pd.DataFrame:
    """Does each indicator track the ratings beyond its obvious confounder?"""
    a = analysis_set(df)
    rows = []
    for x, z in [("ind_homicide", "ind_political_stability"), ("ind_road_deaths", "income_ord"),
                 ("ind_political_stability", "income_ord"), ("per_numbeo_crime", "income_ord"),
                 # is the WGI index more than realized violence, and vice versa?
                 ("ind_political_stability", "ind_conflict_total"),
                 ("ind_conflict_total", "ind_political_stability")]:
        for lvl in ADVISORY:
            raw = a[[x, lvl]].dropna()
            rows.append({"x": x, "controlling_for": z, "issuer": lvl,
                         "rho": round(stats.spearmanr(raw[x], raw[lvl])[0], 3),
                         "partial_rho": partial_spearman(a, x, lvl, z)[0]})
    return pd.DataFrame(rows)


def exposure_check(df: pd.DataFrame) -> pd.DataFrame:
    """Do raw outcome counts measure risk or traveler volume?

    UK emergency travel documents (pooled 2019-2024) are a pure volume proxy: they track
    how many British nationals are in a country, not how dangerous it is. A count that
    correlates with them near 1 is mostly exposure, even after ranking.
    """
    from travel_risk.data.ingest import read_tidy
    a = analysis_set(df)
    k = read_tidy("outcome_uk_consular")
    etd = (k[k["category_raw"].str.contains("Emergency Travel Document|Emergency Passport",
                                            regex=True)]
           .groupby("iso3")["count"].sum().rename("uk_emergency_travel_docs"))
    rows = []
    for c in ["ukc_deaths_mid", "ukc_detentions_mid", "ukc_hospitalisations_mid",
              "ukc_crime_victims_mid", "usd_n"]:
        d = pd.concat([a[c], etd], axis=1, join="inner").dropna()
        rho_vol = stats.spearmanr(d[c], d["uk_emergency_travel_docs"])[0]
        rho_lvl = np.mean([stats.spearmanr(*a[[c, l]].dropna().T.values)[0] for l in ADVISORY])
        rows.append({"count": c, "rho_with_volume_proxy": round(rho_vol, 3),
                     "mean_rho_with_ratings": round(rho_lvl, 3), "n": len(d)})
    return pd.DataFrame(rows)
