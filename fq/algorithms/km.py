"""Standard k-means with k-means++ initialization."""

import numpy as np

from .base import FQAlgorithm
from .lx import _kmeans_step


class KM(FQAlgorithm):
    """Run Lloyd k-means from scikit-learn's k-means++ initializer."""

    name = "KM"

    def step(self, Xr: np.ndarray, seed: int) -> dict:
        return _kmeans_step(
            Xr,
            seed,
            self.K,
            self.max_iter,
            self.tol,
            algorithm="lloyd",
            init="k-means++",
        )
