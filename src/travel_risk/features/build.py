"""Phases 2 and 5: clean, harmonize, encode, and build the modeling table + indices.

clean():         map the three advisory scales to a common 0-3 ordinal; join all sources
                 on ISO3; treat UK counts of 5 or fewer as censored, not zero.
encode():        ordinal-encode advisory levels; one-hot or target-encode region and
                 World Bank income group; log-transform skewed rate indicators.
build_indices(): z-standardize WITHIN each tier and build two indices, a serious counted
                 axis and a perceived nuisance axis, each a standardized mean of its
                 measures. Use PCA only to check that each axis is coherent, not to weight it.

Counted and perceived measures are standardized within their own tier and never blended.
"""
from __future__ import annotations

# TODO (Phases 2, 5)


def clean():
    """Harmonize scales and assemble one country-level table keyed by ISO3."""
    raise NotImplementedError


def encode():
    """Encode categoricals and transform skewed features; return the feature matrix."""
    raise NotImplementedError


def build_indices():
    """Return the two standardized risk indices (serious counted, perceived nuisance)."""
    raise NotImplementedError


if __name__ == "__main__":
    clean()
    encode()
    build_indices()
