"""Phase 6: risk-profile archetypes.

k-means on the standardized risk dimensions; choose k via silhouette and the elbow
method; profile and name the archetypes (for example high-nuisance / low-lethal vs
low-nuisance / high-lethal) and check where each cluster sits on the advisory scale.
Visualize the clusters on the two risk axes built in features/build.py; no separate
projection is needed.

Dimensions (config `clustering.dims`): the three serious components separately (homicide,
road, conflict; Phase 5 showed they are distinct kinds of danger) plus the perceived index
(one coherent dimension). All are z-scores against the rated population, clipped at +/-3 so
the two extreme conflict cases (Palestine, Ukraine) cannot form singleton clusters.

Places with all dimensions are clustered; places missing exactly one are then assigned to
the nearest centroid on the dimensions they have (flagged `assigned_partial`).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from travel_risk.config import load_config, resolve
from travel_risk.features import build

CFG = load_config()
CCFG = CFG["clustering"]
FIGURES = resolve("figures", CFG)
ARCHETYPES = resolve("processed", CFG) / "archetypes.csv"
SHORT = {"serious_z_ind_homicide_log": "homicide", "serious_z_ind_road_deaths_log": "road",
         "serious_z_ind_conflict_total_log": "conflict", "perceived_index": "perceived"}


def load() -> pd.DataFrame:
    f = pd.read_csv(build.FEATURES, index_col="iso3", keep_default_na=False, na_values=[""])
    i = pd.read_csv(build.INDICES, index_col="iso3", keep_default_na=False, na_values=[""])
    return f.join(i)[build._reference(f)]


def design(a: pd.DataFrame) -> pd.DataFrame:
    """Clustering dimensions (short names), clipped; may contain missing values."""
    clip = CCFG["clip"]
    return a[CCFG["dims"]].rename(columns=SHORT).clip(-clip, clip)


def _stability(X: pd.DataFrame, k: int, n_boot: int, seed: int) -> float:
    """Median adjusted Rand index between the full-data clustering and clusterings fit
    on bootstrap resamples (then applied to all places)."""
    ref = KMeans(k, n_init=50, random_state=seed).fit_predict(X)
    rng = np.random.default_rng(seed)
    aris = []
    for b in range(n_boot):
        idx = rng.choice(len(X), len(X), replace=True)
        km = KMeans(k, n_init=10, random_state=b).fit(X.iloc[idx])
        aris.append(adjusted_rand_score(ref, km.predict(X)))
    return float(np.median(aris))


def choose_k(X: pd.DataFrame, k_range=None, n_boot: int = 100) -> pd.DataFrame:
    """Pick a cluster count using silhouette and the elbow method.

    Returns inertia (elbow), silhouette, cluster sizes, and bootstrap stability (median
    adjusted Rand index) for each k; saves the elbow/silhouette figure.
    """
    k_range = k_range or range(*CCFG["k_range"])
    seed = CFG["seed"]
    rows = []
    for k in k_range:
        km = KMeans(k, n_init=50, random_state=seed).fit(X)
        rows.append({"k": k, "inertia": round(km.inertia_, 1),
                     "silhouette": round(silhouette_score(X, km.labels_), 3),
                     "sizes": sorted(np.bincount(km.labels_).tolist(), reverse=True),
                     "stability_ari": round(_stability(X, k, n_boot, seed), 3)})
    res = pd.DataFrame(rows)

    fig, ax1 = plt.subplots(figsize=(7, 3.5))
    ax1.plot(res["k"], res["inertia"], "o-", color="#3b75af", label="inertia (elbow)")
    ax1.set(xlabel="k", ylabel="inertia")
    ax2 = ax1.twinx()
    ax2.plot(res["k"], res["silhouette"], "s--", color="#d95f02", label="silhouette")
    ax2.plot(res["k"], res["stability_ari"], "^:", color="#1b9e77", label="bootstrap ARI")
    ax2.set_ylabel("silhouette / ARI")
    fig.legend(loc="upper right", bbox_to_anchor=(0.88, 0.88), fontsize=8)
    ax1.axvline(CCFG["k"], color="grey", lw=0.6)
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "06_choose_k.png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return res


LEAD_DIM = {"Armed conflict": "conflict", "Violent crime": "homicide", "Road danger": "road"}


def name_archetype(centroid: pd.Series) -> str:
    """Rule-based name from a centroid (z units), so names are reproducible.

    - every dimension below 0: 'Low risk'
    - nothing beyond +/-0.5: 'Middling'
    - otherwise named by the dominant serious dimension (conflict / homicide / road),
      with '+ high perceived' when the perceived index is also >= 0.5
    """
    serious = centroid[["homicide", "road", "conflict"]]
    if (centroid < 0).all():
        return "Low risk"
    if (centroid.abs() < 0.5).all():
        return "Middling"
    lead = {"conflict": "Armed conflict", "homicide": "Violent crime",
            "road": "Road danger"}[serious.idxmax()]
    return lead + (" + high perceived" if centroid["perceived"] >= 0.5 else "")


def cluster(X: pd.DataFrame, k: int | None = None) -> dict:
    """Fit k-means; return labels and per-cluster risk profiles.

    `X` may contain missing values: complete rows are clustered, rows missing exactly one
    dimension are assigned to the nearest centroid on the dimensions they have.
    """
    k = k or CCFG["k"]
    dims = list(X.columns)
    full = X.dropna()
    km = KMeans(k, n_init=50, random_state=CFG["seed"]).fit(full)
    cent = pd.DataFrame(km.cluster_centers_, columns=dims)
    # order clusters by mean serious level so ids are stable and readable
    order = cent[["homicide", "road", "conflict"]].mean(axis=1).sort_values().index
    remap = {old: new for new, old in enumerate(order)}
    labels = pd.Series(km.labels_, index=full.index).map(remap)
    cent = cent.loc[order].reset_index(drop=True)
    cent["name"] = [name_archetype(cent.loc[c, dims]) for c in cent.index]
    lead = {c: LEAD_DIM.get(cent.at[c, "name"].split(" + ")[0]) for c in cent.index}

    # partial rows: nearest centroid on the dimensions present, but only among archetypes
    # the place's own data supports: the defining dimension must be present (no homicide
    # data -> not 'Violent crime') and at least average (road z < 0 -> not 'Road danger')
    partial = X[X.notna().sum(axis=1) == len(dims) - 1]
    margin = pd.Series(dtype=float)
    for iso, row in partial.iterrows():
        have = row.dropna().index
        allowed = [c for c in cent.index
                   if lead[c] is None or (lead[c] in have and row[lead[c]] >= 0)]
        d = ((cent.loc[allowed, have] - row[have]) ** 2).sum(axis=1).sort_values()
        labels[iso] = int(d.index[0])
        margin[iso] = d.iloc[1] - d.iloc[0]
    uncertain = margin[margin < CCFG["uncertain_margin"]].index

    cent["n_core"] = [int((labels[full.index] == c).sum()) for c in cent.index]
    cent["n_assigned"] = [int((labels[partial.index] == c).sum()) for c in cent.index]
    idx = labels.sort_index().index
    return {"labels": labels.sort_index(), "centroids": cent,
            "assigned_partial": pd.Series(idx.isin(partial.index), index=idx),
            "assignment_margin": margin.reindex(idx),
            "uncertain": pd.Series(idx.isin(uncertain), index=idx),
            "silhouette": round(silhouette_score(full, labels[full.index]), 3)}


def profile(a: pd.DataFrame, labels: pd.Series, centroids: pd.DataFrame) -> pd.DataFrame:
    """Per-archetype profile, including variables NOT used to cluster (external check):
    advisory levels, WGI, income, the US death cause mix and the UK consular mix."""
    d = a.loc[labels.index].assign(cluster=labels)
    g = d.groupby("cluster")
    tags = [c for c in a.columns if c.startswith("us_tag_")]
    prof = pd.DataFrame({
        "name": centroids["name"],
        "n": g.size(),
        "ca_level": g["ca_level"].mean(), "us_level": g["us_level"].mean(),
        "uk_level": g["uk_level"].mean(),
        "political_stability": g["ind_political_stability"].mean(),
        "income_ord": g["income_ord"].mean(),
        "usd_share_road": g["usd_share_road"].mean(),
        "usd_share_homicide": g["usd_share_homicide"].mean(),
        "usd_share_terrorism_conflict": g["usd_share_terrorism_conflict"].mean(),
        "n_with_us_cause_mix": g["usd_share_road"].count(),
        "ukc_crime_victims_share": g["ukc_crime_victims_share"].mean(),
        "ukc_detentions_share": g["ukc_detentions_share"].mean(),
    })
    for t in ["us_tag_crime", "us_tag_terrorism", "us_tag_armed_conflict",
              "us_tag_wrongful_detention"]:
        if t in tags:
            prof[t] = g[t].apply(lambda s: s.dropna().astype(bool).mean())
    prof["top_region"] = g["region"].agg(lambda s: s.value_counts().index[0])
    prof["top_region_share"] = g["region"].agg(lambda s: s.value_counts(normalize=True).iloc[0])
    return prof.round(3)


def nesting(X: pd.DataFrame, k_coarse: int, k_fine: int) -> pd.DataFrame:
    """Cross-tab of a coarse and a fine clustering (complete rows): is the fine one a
    refinement of the coarse one?"""
    full = X.dropna()
    a = KMeans(k_coarse, n_init=50, random_state=CFG["seed"]).fit_predict(full)
    b = cluster(X, k_fine)
    return pd.crosstab(pd.Series(a, index=full.index, name=f"k={k_coarse}"),
                       b["centroids"]["name"].reindex(b["labels"][full.index]).set_axis(
                           full.index).rename(f"k={k_fine}"))


def plot(a: pd.DataFrame, res: dict) -> None:
    """Archetypes on the two Phase 5 risk axes, plus a centroid heatmap."""
    lab, cent = res["labels"], res["centroids"]
    d = a.loc[lab.index].assign(cluster=lab)
    fig, ax = plt.subplots(figsize=(9, 7))
    colors = plt.cm.tab10(np.arange(len(cent)))
    for c, row in cent.iterrows():
        s = d[(d["cluster"] == c)].dropna(subset=["serious_index", "perceived_index"])
        part = res["assigned_partial"][s.index]
        ax.scatter(s.loc[~part, "serious_index"], s.loc[~part, "perceived_index"], s=40,
                   color=colors[c], edgecolor="k", linewidth=0.3,
                   label=f"{c}: {row['name']} (n={row['n_core'] + row['n_assigned']})")
        ax.scatter(s.loc[part, "serious_index"], s.loc[part, "perceived_index"], s=40,
                   facecolor="none", edgecolor=colors[c], linewidth=1.2)
        for iso in s.index:
            if abs(s.at[iso, "serious_index"]) > 1.5 or abs(s.at[iso, "perceived_index"]) > 1.8:
                ax.annotate(iso, (s.at[iso, "serious_index"], s.at[iso, "perceived_index"]),
                            fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.axhline(0, color="grey", lw=0.5)
    ax.axvline(0, color="grey", lw=0.5)
    ax.set(xlabel="serious counted index (SD units)", ylabel="perceived nuisance index (SD units)",
           title="Risk archetypes on the two axes (hollow = assigned with one dimension missing)")
    ax.legend(fontsize=8, loc="lower right")
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "06_archetypes_axes.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.2))
    m = cent.set_index("name")[["homicide", "road", "conflict", "perceived"]]
    im = ax.imshow(m.values, cmap="RdBu_r", vmin=-2.5, vmax=2.5, aspect="auto")
    ax.set_xticks(range(m.shape[1]), m.columns)
    ax.set_yticks(range(m.shape[0]), m.index)
    for r in range(m.shape[0]):
        for c in range(m.shape[1]):
            ax.text(c, r, f"{m.values[r, c]:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, label="centroid (z)")
    ax.set_title("Archetype centroids")
    fig.tight_layout()
    fig.savefig(FIGURES / "06_centroids.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


def assign(new: pd.DataFrame) -> pd.Series:
    """Kind of danger for places outside the clustered set (display only): the nearest
    centroid of the k-means fit on the rated places, by the same rules as cluster(): a
    complete row takes the nearest centroid; a row missing one dimension only those whose
    defining dimension it has and is at least average; more missing -> no kind."""
    res = cluster(design(load()))
    cent = res["centroids"]
    dims = [c for c in cent.columns if c in SHORT.values()]
    lead = {c: LEAD_DIM.get(cent.at[c, "name"].split(" + ")[0]) for c in cent.index}
    out = {}
    for iso, row in design(new).iterrows():
        have = row.dropna().index
        if len(have) < len(dims) - 1:
            continue
        allowed = list(cent.index) if len(have) == len(dims) else             [c for c in cent.index if lead[c] is None or (lead[c] in have and row[lead[c]] >= 0)]
        d = ((cent.loc[allowed, have] - row[have]) ** 2).sum(axis=1)
        out[iso] = cent.at[d.idxmin(), "name"]
    return pd.Series(out, dtype=object)


def run() -> dict:
    a = load()
    X = design(a)
    res = cluster(X)
    out = pd.DataFrame({"cluster": res["labels"],
                        "archetype": res["centroids"]["name"].reindex(res["labels"]).values,
                        "assigned_partial": res["assigned_partial"],
                        "assignment_margin": res["assignment_margin"].round(3),
                        "uncertain": res["uncertain"]})
    out.to_csv(ARCHETYPES)
    res["table"] = out
    return res


def rating_contrasts(a: pd.DataFrame, table: pd.DataFrame, baseline: str = "Middling",
                     n_boot: int = 2000) -> pd.DataFrame:
    """Does each issuer rate an archetype higher than the baseline archetype?

    Difference in mean level (archetype - baseline) with a bootstrap 95% CI and a
    Mann-Whitney p-value, per issuer. Answers 'do the ratings distinguish this kind of
    danger?' with honest uncertainty at these group sizes.

    Computed on two samples: 'all' (every place with an archetype) and 'core' (only the
    places clustered on all four dimensions, excluding the nearest-centroid assignments),
    so a conclusion that depends on the partial assignments is visible.
    """
    from scipy import stats
    samples = {"all": table, "core": table[~table["assigned_partial"].astype(bool)]}
    rows = []
    for sample, t in samples.items():
        rng = np.random.default_rng(CFG["seed"])
        d = a.loc[t.index].assign(archetype=t["archetype"])
        base = d[d["archetype"] == baseline]
        for arch in t["archetype"].unique():
            if arch == baseline:
                continue
            g = d[d["archetype"] == arch]
            for lvl, issuer in [("ca_level", "Canada"), ("us_level", "US"), ("uk_level", "UK")]:
                x, y = g[lvl].to_numpy(), base[lvl].to_numpy()
                boots = [rng.choice(x, len(x)).mean() - rng.choice(y, len(y)).mean()
                         for _ in range(n_boot)]
                lo, hi = np.percentile(boots, [2.5, 97.5])
                rows.append({"sample": sample, "archetype": arch, "issuer": issuer,
                             "n": len(x), "n_baseline": len(y),
                             "diff_vs_baseline": round(float(x.mean() - y.mean()), 2),
                             "ci_low": round(float(lo), 2), "ci_high": round(float(hi), 2),
                             "mannwhitney_p": round(float(stats.mannwhitneyu(x, y).pvalue), 4)})
    return pd.DataFrame(rows).sort_values(["sample", "archetype", "issuer"])
