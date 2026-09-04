"""Random-projection plus MiniBatch implementation retained as Ultra-Fast."""

import time

import numpy as np
from sklearn.cluster import MiniBatchKMeans
from sklearn.random_projection import GaussianRandomProjection

from fq.core import centroids_from_labels, compute_sse

from .base import FQAlgorithm


class UltraFast(FQAlgorithm):
    """Project, cluster in 64 dimensions, and reconstruct full-space quanta.

    The timer includes projection, clustering, and full-space centroid
    reconstruction. This differs from the historical Table 2 timer, which
    started after projection.
    """

    name = "Ultra-Fast"

    def step(self, Xr: np.ndarray, seed: int) -> dict:
        n_components = min(64, Xr.shape[0] - 1, Xr.shape[1])
        t0 = time.perf_counter()
        projected = GaussianRandomProjection(
            n_components=n_components,
            random_state=seed,
        ).fit_transform(Xr)
        model = MiniBatchKMeans(
            n_clusters=self.K,
            init="k-means++",
            n_init=1,
            max_iter=max(self.max_iter, 40),
            batch_size=min(512, Xr.shape[0]),
            random_state=seed,
        ).fit(projected)
        labels = model.labels_
        centers = centroids_from_labels(
            Xr,
            labels,
            self.K,
            np.random.default_rng(seed),
        )
        elapsed = time.perf_counter() - t0
        return {
            "time": float(elapsed),
            "sse": float(compute_sse(Xr, centers, labels)),
            "iter": int(model.n_iter_),
            "centers": centers,
        }
