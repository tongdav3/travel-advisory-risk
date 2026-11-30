"""Phase 9: interpretation, divergence, error and bias analysis.

SHAP and partial dependence for feature importance; model residuals to flag over-warned
(rated high, low measured risk) and under-warned (rated low, high measured risk)
countries; error analysis by region and income group.
"""
from __future__ import annotations

# TODO (Phase 9)


def shap_importance(model, X):
    """SHAP values and summary ranking of feature importance."""
    raise NotImplementedError


def divergence(y_true, y_pred, meta):
    """Rank over-warned and under-warned countries from model residuals."""
    raise NotImplementedError


def bias_report(df):
    """Systematic error and bias by region and income group."""
    raise NotImplementedError
