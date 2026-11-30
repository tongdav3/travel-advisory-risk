"""Phase 8: prediction modeling. Predict the advisory level from the risk indicators.

Target: the harmonized ordinal rating (0-3), a single target with no binary reframe.
Models: ordinal logistic regression (interpretable headline) and XGBoost (flexible check,
feeds SHAP, supports early stopping).
Validation: stratified k-fold (see config.model); class-weighted for imbalance.
"""
from __future__ import annotations

# TODO (Phase 8)


def build_models():
    """Instantiate ordinal logistic regression and an XGBoost classifier."""
    raise NotImplementedError


def cross_validate(model, X, y, stratify=True):
    """Stratified k-fold cross-validation; return per-fold scores."""
    raise NotImplementedError


if __name__ == "__main__":
    build_models()
