"""Phase 6: risk-profile archetypes.

k-means on the standardized risk dimensions; choose k via silhouette and the elbow
method; profile and name the archetypes (for example high-nuisance / low-lethal vs
low-nuisance / high-lethal) and check where each cluster sits on the advisory scale.
Visualize the clusters on the two risk axes built in features/build.py; no separate
projection is needed.
"""
from __future__ import annotations

# TODO (Phase 6)


def choose_k(X, k_range=range(2, 9)):
    """Pick a cluster count using silhouette and the elbow method."""
    raise NotImplementedError


def cluster(X, k=None):
    """Fit k-means; return labels and per-cluster risk profiles."""
    raise NotImplementedError
