"""Phase 8: hyperparameter optimization and experiment tracking.

Optuna search (TPE) for XGBoost, with trials persisted in the Optuna study (or a results
CSV) so tuning is reproducible and comparable. Early stopping on a validation fold. Keep
the search modest given small n, and report that gains may be noise.
"""
from __future__ import annotations

# TODO (Phase 8)


def tune(X, y, n_trials=50):
    """Run an Optuna study for XGBoost; persist trials; return the best params."""
    raise NotImplementedError
