"""Phases 4 and 6: profiling, distributions, outliers, correlation.

profile():     missingness matrix, per-source coverage, dtypes, country overlap count.
univariate():  distributions, skew, log-transform candidates.
outliers():    IQR and z-score flags (interpreted further in analysis/anomaly.py).
correlation(): Spearman advisory-vs-indicator, indicator heatmap, multicollinearity (VIF).
"""
from __future__ import annotations

# TODO (Phases 4, 6)


def profile(df):
    """Return a data-quality profile: missingness, coverage, dtypes."""
    raise NotImplementedError


def univariate(df):
    """Plot and summarize per-feature distributions."""
    raise NotImplementedError


def outliers(df):
    """Flag univariate outliers via IQR and z-score."""
    raise NotImplementedError


def correlation(df):
    """Spearman correlations, heatmap, and VIF for multicollinearity."""
    raise NotImplementedError
