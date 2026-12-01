"""Phase 8: evaluation (ordinal) and model comparison.

Metrics for the ordinal target: quadratic weighted kappa, macro-F1, ordinal MAE, and the
confusion matrix. Compares the model families on the same folds with the corrected
resampled t-test (Nadeau & Bengio 2003), which accounts for overlapping training sets in
repeated k-fold, and flags differences within noise.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score

METRICS = ["qwk", "macro_f1", "mae"]


def evaluate_ordinal(y_true, y_pred, labels=None) -> dict:
    """Quadratic weighted kappa, macro-F1, ordinal MAE (levels), confusion matrix."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    labels = np.unique(np.r_[y_true, y_pred]) if labels is None else labels
    qwk = cohen_kappa_score(y_true, y_pred, labels=labels, weights="quadratic")
    return {"scores": {"qwk": 0.0 if np.isnan(qwk) else float(qwk),
                       "macro_f1": float(f1_score(y_true, y_pred, labels=labels,
                                                  average="macro", zero_division=0)),
                       "mae": float(np.abs(y_true - y_pred).mean())},
            "confusion": pd.DataFrame(confusion_matrix(y_true, y_pred, labels=labels),
                                      index=pd.Index(labels, name="actual"),
                                      columns=pd.Index(labels, name="predicted"))}


def summary(scores: pd.DataFrame) -> pd.DataFrame:
    """Mean and SD over folds, per issuer and model."""
    g = scores.groupby(["issuer", "model"], sort=False)[METRICS]
    out = g.mean().round(3).join(g.std().round(3), rsuffix="_sd")
    return out[[c for m in METRICS for c in (m, f"{m}_sd")]]


def corrected_ttest(diff: np.ndarray, n_train: int, n_test: int) -> tuple[float, float, float]:
    """Nadeau-Bengio corrected resampled t-test on per-fold differences.
    Returns (mean, 95% CI half-width, p)."""
    J = len(diff)
    var = diff.var(ddof=1) * (1 / J + n_test / n_train)
    se = np.sqrt(var)
    t = diff.mean() / se if se > 0 else 0.0
    p = 2 * stats.t.sf(abs(t), J - 1)
    return float(diff.mean()), float(stats.t.ppf(0.975, J - 1) * se), float(p)


def compare(scores: pd.DataFrame, a: str, b: str, n: int, k: int = 5) -> pd.DataFrame:
    """Paired fold-by-fold difference b - a per issuer and metric (lower MAE is better, so
    for MAE a positive difference favours a). 'within noise' when the CI spans zero."""
    rows = []
    for issuer, g in scores.groupby("issuer", sort=False):
        w = g.pivot_table(index=["repeat", "fold"], columns="model", values=METRICS)
        for m in METRICS:
            d = (w[(m, b)] - w[(m, a)]).dropna().to_numpy()
            mean, half, p = corrected_ttest(d, n_train=n * (k - 1) // k, n_test=n // k)
            rows.append({"issuer": issuer, "metric": m, "comparison": f"{b} - {a}",
                         "diff": round(mean, 3), "ci_low": round(mean - half, 3),
                         "ci_high": round(mean + half, 3), "p": round(p, 4),
                         "within_noise": bool(mean - half <= 0 <= mean + half)})
    return pd.DataFrame(rows)


def confusion(oof: pd.DataFrame, issuer: str, model: str) -> pd.DataFrame:
    """Confusion matrix of the out-of-fold predictions (probabilities averaged over
    repeats, then the most probable level)."""
    o = oof[(oof["issuer"] == issuer) & (oof["model"] == model)]
    labels = np.sort(o["actual"].unique())
    return evaluate_ordinal(o["actual"], o["pred"], labels)["confusion"]
