"""Phase 9 (support): unsupervised outlier cross-check on the risk-indicator space.

Complements the supervised residual divergence by flagging countries that are statistical
outliers regardless of any advisory model, using an Isolation Forest on the standardized
indicators. Countries flagged here that are also residual outliers are the robust
anomalies worth interpreting.
"""
from __future__ import annotations

# TODO (Phase 9)


def isolation_forest(X, contamination="auto"):
    """Return per-country Isolation Forest anomaly scores."""
    raise NotImplementedError
