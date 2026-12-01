"""Phase 9: interpretation, divergence, error and bias analysis.

SHAP and partial dependence for feature importance; model residuals to flag over-warned
(rated high, low measured risk) and under-warned (rated low, high measured risk)
countries; error analysis by region and income group.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# TODO (Phase 9): divergence, bias_report


def shap_values(model, X: pd.DataFrame) -> np.ndarray:
    """TreeSHAP values of a fitted train.XGBLevel (XGBoost's exact implementation, the same
    algorithm as shap.TreeExplainer): places x classes x features, in log-odds."""
    import xgboost as xgb
    d = xgb.DMatrix(np.asarray(X, float), feature_names=model.feature_names_)
    contrib = model.booster_.predict(d, pred_contribs=True)     # n x K x (p + 1 bias)
    return contrib[..., :-1]


def shap_importance(model, X: pd.DataFrame) -> pd.Series:
    """Mean |SHAP| per feature, averaged over places and levels (log-odds units)."""
    sv = shap_values(model, X)
    return pd.Series(np.abs(sv).mean(axis=(0, 1)), index=X.columns).sort_values(ascending=False)


def divergence(y_true, y_pred, meta):
    """Rank over-warned and under-warned countries from model residuals."""
    raise NotImplementedError


def bias_report(df):
    """Systematic error and bias by region and income group."""
    raise NotImplementedError
