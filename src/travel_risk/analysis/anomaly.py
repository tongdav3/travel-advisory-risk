"""Phase 9 (support): unsupervised outlier cross-check on the risk-indicator space.

Complements the supervised residual divergence by flagging countries that are statistical
outliers regardless of any advisory model, using an Isolation Forest on the standardized
indicators. Countries flagged here that are also residual outliers are the robust
anomalies worth interpreting; residual outliers with an ordinary profile are divergences
the models are not extrapolating to produce.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from travel_risk.config import load_config

CFG = load_config()
ICFG = CFG["divergence"]["isolation_forest"]


def standardized(X: pd.DataFrame) -> pd.DataFrame:
    """z-scores vs the rated places; missing values set to 0 (typical), so a gap can
    never make a place look anomalous."""
    z = (X - X.mean()) / X.std()
    return z.fillna(0.0)


def isolation_forest(X: pd.DataFrame, contamination="auto") -> pd.DataFrame:
    """Per-country Isolation Forest anomaly score (higher = more isolated), a flag for the
    top `flag_share`, the number of missing features, and the most extreme feature."""
    z = standardized(X)
    f = IsolationForest(n_estimators=ICFG["n_estimators"], contamination=contamination,
                        random_state=CFG["seed"]).fit(z)
    score = -f.score_samples(z)
    out = pd.DataFrame({"anomaly_score": np.round(score, 4)}, index=X.index)
    out["anomaly_flag"] = out["anomaly_score"].rank(ascending=False, pct=True) <= ICFG["flag_share"]
    out["n_missing"] = X.isna().sum(axis=1)
    top = z.abs().idxmax(axis=1)
    out["most_extreme"] = top
    out["most_extreme_z"] = [round(z.at[i, c], 2) for i, c in zip(z.index, top)]
    return out.sort_values("anomaly_score", ascending=False)
