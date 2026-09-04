"""Diagonal-covariance Gaussian-mixture clustering used in the manuscript."""

import time

import numpy as np
from sklearn.mixture import GaussianMixture

from fq.core import centroids_from_labels, compute_sse

from .base import FQAlgorithm


class GMM(FQAlgorithm):
    """Fit a diagonal Gaussian mixture and use cluster cell means as quanta."""

    name = "EM/GMM"

    def step(self, Xr: np.ndarray, seed: int) -> dict:
        model = GaussianMixture(
            n_components=self.K,
            covariance_type="diag",
            max_iter=self.max_iter,
            reg_covar=1e-6,
            random_state=seed,
        )
        t0 = time.perf_counter()
        model.fit(Xr)
        labels = model.predict(Xr)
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
