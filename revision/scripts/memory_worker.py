from __future__ import annotations

import argparse
import json
import sys
import resource
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans, MiniBatchKMeans


def interpolate(X: np.ndarray, resolution: int) -> np.ndarray:
    old = np.linspace(0.0, 1.0, X.shape[1])
    new = np.linspace(0.0, 1.0, resolution)
    out = np.empty((X.shape[0], resolution), dtype=float)
    for i, row in enumerate(X):
        out[i] = np.interp(new, old, row)
    return out


def fit(method: str, X: np.ndarray) -> None:
    common = dict(n_clusters=50, n_init=1, random_state=20260817)
    if method == "LX":
        KMeans(init="random", max_iter=20, tol=1e-4, algorithm="lloyd", **common).fit(X)
    elif method == "MB":
        MiniBatchKMeans(init="k-means++", max_iter=20, batch_size=512, **common).fit(X)
    elif method == "CE-MB":
        Xc = interpolate(X, 256)
        coarse = MiniBatchKMeans(init="k-means++", max_iter=40, batch_size=512, **common).fit(Xc)
        init = interpolate(coarse.cluster_centers_, X.shape[1])
        MiniBatchKMeans(n_clusters=50, init=init, n_init=1, max_iter=12, batch_size=512, random_state=20260817).fit(X)
    elif method in {"HT", "HK"}:
        labels = AgglomerativeClustering(n_clusters=50, linkage="ward").fit_predict(X)
        if method == "HK":
            init = np.vstack([X[labels == k].mean(axis=0) for k in range(50)])
            KMeans(init=init, max_iter=20, tol=1e-4, algorithm="lloyd", **common).fit(X)
    else:
        raise ValueError(method)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method")
    parser.add_argument("resolution", type=int)
    parser.add_argument("data")
    args = parser.parse_args()
    base = pd.read_csv(Path(args.data), header=None).values[:3000].astype(float)
    X = interpolate(base, args.resolution)
    t0 = time.perf_counter()
    fit(args.method, X)
    elapsed = time.perf_counter() - t0
    raw_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports KiB.
    peak_mib = raw_rss / 1024**2 if sys.platform == "darwin" else raw_rss / 1024
    print(json.dumps({"method": args.method, "R": args.resolution, "elapsed_sec": elapsed, "peak_rss_mib": peak_mib}))
