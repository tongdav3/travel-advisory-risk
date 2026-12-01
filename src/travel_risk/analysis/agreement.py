"""Phase 4: do the three issuers agree? Cross-tabs plus inter-rater agreement.

Pairwise weighted Cohen's kappa (Canada/US/UK) and 3-way Fleiss kappa on the harmonized
0-3 scale; list and map the disagreements, since even close allies rate differently.

Every statistic carries a bootstrap 95% interval (countries resampled with replacement),
so differences between pairs can be judged against noise at n ~ 200.

Kappa weights: unweighted treats any disagreement as total; linear and quadratic give
partial credit for being one level off (quadratic penalizes two- and three-level gaps
most, and is the headline because the scale is ordinal). Fleiss kappa is nominal (no
partial credit), so it is a lower bound on ordinal three-way agreement.
"""
from __future__ import annotations

import itertools

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import cohen_kappa_score
from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa

from travel_risk.config import load_config, resolve

CFG = load_config()
FIGURES = resolve("figures", CFG)
ISSUERS = {"ca_level": "Canada", "us_level": "US", "uk_level": "UK"}
LEVELS = [0, 1, 2, 3]
# sensitivity scale: merge 'normal' and 'caution' (the UK has no national caution tier)
COLLAPSE_LOW = {0: 0, 1: 0, 2: 1, 3: 2}


def rated(df: pd.DataFrame) -> pd.DataFrame:
    """Integer levels for places rated by all three issuers."""
    return df[list(ISSUERS)].dropna().astype(int)


def _boot(fn, data: pd.DataFrame, n_boot: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    vals = []
    idx = np.arange(len(data))
    for _ in range(n_boot):
        s = data.iloc[rng.choice(idx, size=len(idx), replace=True)]
        try:
            vals.append(fn(s))
        except (ValueError, ZeroDivisionError):
            continue
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return round(float(lo), 3), round(float(hi), 3)


def crosstabs(labels: pd.DataFrame) -> dict[tuple[str, str], pd.DataFrame]:
    """Level-by-level cross-tab for each issuer pair (rows = first issuer)."""
    out = {}
    for a, b in itertools.combinations(ISSUERS, 2):
        ct = pd.crosstab(labels[a], labels[b]).reindex(index=LEVELS, columns=LEVELS,
                                                       fill_value=0)
        ct.index.name, ct.columns.name = ISSUERS[a], ISSUERS[b]
        out[(a, b)] = ct
    return out


def pairwise_kappa(labels: pd.DataFrame, n_boot: int = 2000,
                   mapping: dict | None = None) -> pd.DataFrame:
    """Weighted Cohen's kappa for each issuer pair on the harmonized scale.

    `labels` may include places one issuer does not rate; each pair uses the places both
    rate. `mapping` recodes levels first (sensitivity scales).
    """
    seed = CFG["seed"]
    # fixed label set: weighted kappa measures distance by label position, so a level
    # missing from a bootstrap resample must not shrink the scale
    levels = sorted(set(mapping.values())) if mapping else LEVELS
    rows = []
    for a, b in itertools.combinations(ISSUERS, 2):
        d = labels[[a, b]].dropna().astype(int)
        if mapping:
            d = d.replace(mapping)
        row = {"pair": f"{ISSUERS[a]}-{ISSUERS[b]}", "n": len(d),
               "exact_agree": round((d[a] == d[b]).mean(), 3),
               "within_one": round(((d[a] - d[b]).abs() <= 1).mean(), 3),
               "first_stricter": round((d[a] > d[b]).mean(), 3),
               "second_stricter": round((d[a] < d[b]).mean(), 3),
               "mean_diff": round((d[a] - d[b]).mean(), 3)}
        for w in (None, "linear", "quadratic"):
            name = f"kappa_{w or 'unweighted'}"
            f = (lambda s, w=w: cohen_kappa_score(s[a], s[b], labels=levels, weights=w))
            row[name] = round(f(d), 3)
            row[f"{name}_ci"] = _boot(f, d, n_boot, seed)
        rows.append(row)
    return pd.DataFrame(rows)


def fleiss(labels: pd.DataFrame, n_boot: int = 2000, mapping: dict | None = None) -> dict:
    """Fleiss kappa across all three issuers (nominal; places rated by all three)."""
    d = rated(labels)
    if mapping:
        d = d.replace(mapping)

    def f(s):
        table, _ = aggregate_raters(s.values)
        return fleiss_kappa(table, method="fleiss")

    return {"n": len(d), "fleiss_kappa": round(f(d), 3),
            "ci": _boot(f, d, n_boot, CFG["seed"]),
            "all_three_agree": round((d.nunique(axis=1) == 1).mean(), 3)}


def strictness(labels: pd.DataFrame) -> pd.DataFrame:
    """Level distribution and mean level per issuer, on the places all three rate."""
    d = rated(labels)
    dist = pd.DataFrame({ISSUERS[c]: d[c].value_counts().reindex(LEVELS, fill_value=0)
                         for c in ISSUERS}).astype(float)
    dist.loc["mean"] = d.mean().rename(ISSUERS).round(3)
    dist.loc["share_above_0"] = (d > 0).mean().rename(ISSUERS).round(3)
    return dist


def disagreements(df: pd.DataFrame, min_spread: int = 2) -> pd.DataFrame:
    """Places where the issuers' levels span at least `min_spread` levels."""
    d = rated(df)
    spread = d.max(axis=1) - d.min(axis=1)
    keep = spread[spread >= min_spread].index
    cols = ["name", "region", "ca_regional", "uk_regional", "ind_conflict_total",
            "ind_homicide", "ind_political_stability"]
    out = df.loc[keep, cols].join(d.loc[keep]).assign(spread=spread[keep])
    out["low_issuer"] = d.loc[keep].idxmin(axis=1).map(ISSUERS)
    out["high_issuer"] = d.loc[keep].idxmax(axis=1).map(ISSUERS)
    return out.sort_values(["spread", "ind_conflict_total"], ascending=False)


def plot(labels: pd.DataFrame, kappas: pd.DataFrame) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    tabs = crosstabs(rated(labels))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    for ax, ((a, b), ct) in zip(axes, tabs.items()):
        sns.heatmap(ct, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax)
        ax.set_title(f"{ISSUERS[a]} vs {ISSUERS[b]}")
    fig.suptitle("Advisory level cross-tabs (0-3), places rated by all three")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_crosstabs.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.2))
    for i, w in enumerate(["unweighted", "linear", "quadratic"]):
        y = np.arange(len(kappas)) + (i - 1) * 0.22
        k = kappas[f"kappa_{w}"].to_numpy()
        ci = np.array(kappas[f"kappa_{w}_ci"].tolist())
        ax.errorbar(k, y, xerr=[k - ci[:, 0], ci[:, 1] - k], fmt="o", capsize=3, label=w)
    ax.set_yticks(range(len(kappas)), kappas["pair"])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Cohen's kappa (bootstrap 95% CI)")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), title="weights")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES / "04_kappa.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- UK sensitivity

def uk_alt_level(alert_status: str | float, rule: str) -> int:
    """Alternative UK scorings for partial warnings (the primary is features.build.uk_level).

    The primary scores any parts-only warning as 1. But several conflict countries (Ukraine,
    Sudan, Somalia, Iraq, ...) carry 'against all travel to parts' AND 'all but essential
    to parts', which together may cover the whole country.
      rule 'A': any 'against all travel to parts' -> 2
      rule 'B': both kinds of partial warning present -> 2
    """
    s = set(alert_status.split(";")) if isinstance(alert_status, str) and alert_status else set()
    if "avoid_all_travel_to_whole_country" in s:
        return 3
    if "avoid_all_but_essential_travel_to_whole_country" in s:
        return 2
    aat_p = "avoid_all_travel_to_parts" in s
    abe_p = "avoid_all_but_essential_travel_to_parts" in s
    if (rule == "A" and aat_p) or (rule == "B" and aat_p and abe_p):
        return 2
    return 1 if (aat_p or abe_p) else 0


def uk_mapping_sensitivity(df: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    """Quadratic kappa of Canada-UK and US-UK under the primary and alternative UK scorings."""
    from travel_risk.data.ingest import read_tidy
    r = rated(df)
    uk = (read_tidy("advisory_uk").dropna(subset=["iso3"]).set_index("iso3")["alert_status"]
          .groupby(level=0).first())
    rows = []
    for rule in ("primary", "A", "B"):
        u = r["uk_level"] if rule == "primary" else \
            uk.reindex(r.index).map(lambda s: uk_alt_level(s, rule))
        d = r.assign(uk_level=u)
        k = pairwise_kappa(d, n_boot=n_boot)
        for _, row in k[k["pair"].str.contains("UK")].iterrows():
            rows.append({"uk_scoring": rule, "pair": row["pair"],
                         "kappa_quadratic": row["kappa_quadratic"],
                         "ci": row["kappa_quadratic_ci"],
                         "uk_lower": row["first_stricter"], "uk_higher": row["second_stricter"],
                         "uk_level_counts": u.value_counts().sort_index().to_dict()})
    return pd.DataFrame(rows)


def worst_region_agreement(df: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    """Pairwise agreement on each issuer's strictest level anywhere in the country
    (national or regional, Phase 2 `*_worst`) next to the national levels, on the places
    all three rate. Separates real differences from how each scale folds regional
    warnings into one national level. The US 2026 format often names no level for its
    higher-risk areas (`us_unnamed_areas`), so its worst level is a lower bound."""
    base = rated(df)
    worst = df.loc[base.index, [c.replace("_level", "_worst") for c in ISSUERS]]
    worst.columns = list(ISSUERS)
    nat = pairwise_kappa(base, n_boot).assign(levels="national")
    wr = pairwise_kappa(worst.astype(int), n_boot).assign(levels="strictest anywhere")
    return pd.concat([nat, wr], ignore_index=True)
