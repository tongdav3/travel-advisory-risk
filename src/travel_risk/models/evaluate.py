"""Phase 8: evaluation (ordinal) and model comparison.

Metrics for the ordinal target: quadratic weighted kappa, macro-F1, ordinal MAE, and the
confusion matrix. Compares the two model families (ordinal logit vs XGBoost) on the same
folds and reports which to trust, favoring the interpretable model when they are close.
"""
from __future__ import annotations

# TODO (Phase 8)


def evaluate_ordinal(y_true, y_pred):
    """Quadratic weighted kappa, macro-F1, ordinal MAE, confusion matrix."""
    raise NotImplementedError


def compare(results):
    """Tabulate the model families on shared folds."""
    raise NotImplementedError
