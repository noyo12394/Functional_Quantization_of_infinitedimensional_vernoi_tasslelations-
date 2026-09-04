from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.cluster import AgglomerativeClustering, KMeans, MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import KDTree, NearestNeighbors
from sklearn.random_projection import GaussianRandomProjection

from applications.seismic_hazard.geometry import R_GRID, points_xy
from applications.seismic_hazard.simulation import simulate_maps


METHODS = [
    "LX",
    "LE",
    "LK",
    "HT",
    "KN",
    "KM",
    "EM/GMM",
    "ANN-FQ",
    "RP-ANN-FQ",
    "KD-ANN-FQ",
    "MB",
    "HK",
    "MR-FQ",
    "Ultra-Fast",
    "CE-LE",
    "CE-MB",
    "SVD-CE-LE",
    "RP-CE-LE",
]

N_QUANTA = 50
N_SIM = 1000
N_MC = 3000
MAX_ITER = 20
SEED = 20260702


def sse_labels(X: np.ndarray, centers: np.ndarray, labels: np.ndarray) -> float:
    diff = X - centers[labels]
    return float(np.sum(diff * diff))


def assign(X: np.ndarray, centers: np.ndarray) -> tuple[np.ndarray, float]:
    x2 = np.sum(X * X, axis=1, keepdims=True)
    c2 = np.sum(centers * centers, axis=1, keepdims=True).T
    d2 = np.maximum(x2 + c2 - 2.0 * (X @ centers.T), 0.0)
    labels = np.argmin(d2, axis=1)
    return labels, float(np.sum(d2[np.arange(X.shape[0]), labels]))


def centroids_from_labels(X: np.ndarray, labels: np.ndarray, k: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    centers = np.empty((k, X.shape[1]))
    for j in range(k):
        members = X[labels == j]
        centers[j] = members.mean(axis=0) if len(members) else X[rng.integers(0, X.shape[0])]
    return centers


def subset_centers(X: np.ndarray, k: int, seed: int, factor: int = 4) -> np.ndarray:
    rng = np.random.default_rng(seed)
    subset_size = min(X.shape[0], factor * k)
    subset = X[rng.choice(X.shape[0], subset_size, replace=False)]
    return subset[rng.choice(subset.shape[0], k, replace=False)]


def interp_cols(X: np.ndarray, r_new: int) -> np.ndarray:
    r_old = X.shape[1]
    if r_old == r_new:
        return X.copy()
    old = np.linspace(0.0, 1.0, r_old)
    new = np.linspace(0.0, 1.0, r_new)
    out = np.empty((X.shape[0], r_new))
    for i in range(X.shape[0]):
        out[i] = np.interp(new, old, X[i])
    return out


def fit_method(method: str, X: np.ndarray, seed: int) -> dict:
    k = N_QUANTA
    t0 = time.perf_counter()
    n_iter = 0

    if method == "LX":
        model = KMeans(k, init="random", n_init=1, max_iter=MAX_ITER, tol=1e-4, algorithm="lloyd", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "LE":
        model = KMeans(k, init="random", n_init=1, max_iter=MAX_ITER, tol=1e-4, algorithm="elkan", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "LK":
        init = subset_centers(X, k, seed)
        model = KMeans(k, init=init, n_init=1, max_iter=MAX_ITER, tol=1e-4, algorithm="lloyd", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "HT":
        labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        centers = centroids_from_labels(X, labels, k, seed)
    elif method == "KN":
        centers = subset_centers(X, k, seed)
        labels, _ = assign(X, centers)
        n_iter = 1
    elif method == "KM":
        model = KMeans(k, init="k-means++", n_init=1, max_iter=MAX_ITER, tol=1e-4, algorithm="lloyd", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "EM/GMM":
        model = GaussianMixture(n_components=k, covariance_type="diag", max_iter=MAX_ITER, random_state=seed, reg_covar=1e-6).fit(X)
        labels = model.predict(X)
        centers = centroids_from_labels(X, labels, k, seed)
        n_iter = model.n_iter_
    elif method == "ANN-FQ":
        rng = np.random.default_rng(seed)
        centers = X[rng.choice(X.shape[0], k, replace=False)]
        nn = NearestNeighbors(n_neighbors=1, algorithm="auto").fit(centers)
        labels = nn.kneighbors(X, return_distance=False)[:, 0]
        n_iter = 1
    elif method == "RP-ANN-FQ":
        rng = np.random.default_rng(seed)
        centers = X[rng.choice(X.shape[0], k, replace=False)]
        d = min(64, X.shape[1])
        P = rng.normal(size=(X.shape[1], d)) / np.sqrt(d)
        labels, _ = assign(X @ P, centers @ P)
        n_iter = 1
    elif method == "KD-ANN-FQ":
        centers = subset_centers(X, k, seed)
        labels = KDTree(centers, leaf_size=40).query(X, k=1, return_distance=False)[:, 0]
        n_iter = 1
    elif method == "MB":
        model = MiniBatchKMeans(k, init="k-means++", n_init=1, max_iter=MAX_ITER, batch_size=512, random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "HK":
        hlabels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        init = centroids_from_labels(X, hlabels, k, seed)
        model = KMeans(k, init=init, n_init=1, max_iter=MAX_ITER, tol=1e-4, algorithm="lloyd", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = model.n_iter_
    elif method == "MR-FQ":
        Xc = interp_cols(X, 256)
        coarse = KMeans(k, init="k-means++", n_init=1, max_iter=10, tol=1e-4, algorithm="lloyd", random_state=seed).fit(Xc)
        init = interp_cols(coarse.cluster_centers_, X.shape[1])
        model = KMeans(k, init=init, n_init=1, max_iter=5, tol=1e-4, algorithm="lloyd", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = coarse.n_iter_ + model.n_iter_
    elif method == "Ultra-Fast":
        # Match the retained benchmark implementation: random projection plus
        # MiniBatch k-means.  Unlike the archived benchmark cell, the outer
        # timer here includes projection and reconstruction of full-space
        # centroids so the screening time is end-to-end.
        d = min(64, X.shape[0] - 1, X.shape[1])
        projected = GaussianRandomProjection(n_components=d, random_state=seed).fit_transform(X)
        model = MiniBatchKMeans(
            k,
            init="k-means++",
            n_init=1,
            max_iter=40,
            batch_size=512,
            random_state=seed,
        ).fit(projected)
        labels = model.labels_
        centers = centroids_from_labels(X, labels, k, seed)
        n_iter = model.n_iter_
    elif method == "CE-LE":
        Xc = interp_cols(X, 256)
        coarse = KMeans(k, init="k-means++", n_init=1, max_iter=30, tol=1e-4, algorithm="elkan", random_state=seed).fit(Xc)
        init = interp_cols(coarse.cluster_centers_, X.shape[1])
        model = KMeans(k, init=init, n_init=1, max_iter=8, tol=1e-4, algorithm="elkan", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = coarse.n_iter_ + model.n_iter_
    elif method == "CE-MB":
        Xc = interp_cols(X, 256)
        coarse = MiniBatchKMeans(k, init="k-means++", n_init=1, max_iter=40, batch_size=512, random_state=seed).fit(Xc)
        init = interp_cols(coarse.cluster_centers_, X.shape[1])
        model = MiniBatchKMeans(k, init=init, n_init=1, max_iter=12, batch_size=512, random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = coarse.n_iter_ + model.n_iter_
    elif method == "SVD-CE-LE":
        zdim = min(32, X.shape[0] - 1, X.shape[1] - 1)
        svd = TruncatedSVD(n_components=zdim, n_iter=5, random_state=seed)
        Z = svd.fit_transform(X)
        zkm = KMeans(k, init="k-means++", n_init=1, max_iter=30, tol=1e-4, algorithm="elkan", random_state=seed)
        zlabels = zkm.fit_predict(Z)
        init = centroids_from_labels(X, zlabels, k, seed)
        model = KMeans(k, init=init, n_init=1, max_iter=5, tol=1e-4, algorithm="elkan", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = zkm.n_iter_ + model.n_iter_
    elif method == "RP-CE-LE":
        rng = np.random.default_rng(seed)
        d = min(64, X.shape[1])
        P = rng.normal(size=(X.shape[1], d)) / np.sqrt(d)
        Z = X @ P
        zkm = KMeans(k, init="k-means++", n_init=1, max_iter=20, tol=1e-4, algorithm="lloyd", random_state=seed)
        zlabels = zkm.fit_predict(Z)
        init = centroids_from_labels(X, zlabels, k, seed)
        model = KMeans(k, init=init, n_init=1, max_iter=3, tol=1e-4, algorithm="elkan", random_state=seed).fit(X)
        centers = model.cluster_centers_
        labels = model.labels_
        n_iter = zkm.n_iter_ + model.n_iter_
    else:
        raise ValueError(method)

    elapsed = time.perf_counter() - t0
    if method not in {"LX", "LE", "LK", "KM", "MB", "HK", "MR-FQ", "Ultra-Fast", "CE-LE", "CE-MB", "SVD-CE-LE", "RP-CE-LE"}:
        labels, _ = assign(X, centers)
    sse = sse_labels(X, centers, labels)
    weights = np.bincount(labels, minlength=k).astype(float) / X.shape[0]
    return {"method": method, "centers": centers, "labels": labels, "weights": weights, "sse": sse, "elapsed": elapsed, "n_iter": n_iter}


def acf_curve(maps: np.ndarray, weights: np.ndarray | None = None, n_bins: int = 20) -> tuple[np.ndarray, np.ndarray]:
    X = maps - np.average(maps, axis=0, weights=weights)
    if weights is None:
        cov = (X.T @ X) / max(X.shape[0] - 1, 1)
    else:
        cov = X.T @ (X * weights[:, None])
    std = np.sqrt(np.maximum(np.diag(cov), 1e-12))
    corr = cov / np.outer(std, std)
    diff = points_xy[:, None, :] - points_xy[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    iu = np.triu_indices_from(dist, k=1)
    dvals = dist[iu]
    cvals = corr[iu]
    bins = np.linspace(0, dvals.max(), n_bins + 1)
    mids = 0.5 * (bins[:-1] + bins[1:])
    out = np.full(n_bins, np.nan)
    for i in range(n_bins):
        mask = (dvals >= bins[i]) & (dvals < bins[i + 1])
        if np.any(mask):
            out[i] = np.nanmean(cvals[mask])
    return mids, out


def exceedance_map(maps: np.ndarray, threshold: float, weights: np.ndarray | None = None) -> np.ndarray:
    vals = (np.exp(maps) > threshold).astype(float)
    if weights is None:
        return vals.mean(axis=0)
    return weights @ vals


def grid_image(values: np.ndarray) -> np.ndarray:
    side = int(np.sqrt(R_GRID))
    if side * side == R_GRID:
        return values.reshape(side, side)
    return values.reshape(31, 36)


def plot_runtime(metrics: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.8))
    order = metrics.sort_values("elapsed_sec")["method"]
    vals = metrics.set_index("method").loc[order, "elapsed_sec"]
    ax.bar(np.arange(len(order)), vals, color="#4C78A8")
    ax.set_yscale("log")
    ax.set_ylabel("Runtime (s, log scale)")
    ax.set_title("HQ Runtime Comparison for All 18 Methods")
    ax.set_xticks(np.arange(len(order)))
    ax.set_xticklabels(order, rotation=55, ha="right", fontsize=8)
    ax.grid(axis="y", which="both", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_acf(results: list[dict], X_mc: np.ndarray, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.2))
    d_ref, c_ref = acf_curve(X_mc)
    ax.plot(d_ref, c_ref, color="black", linewidth=2.4, label="MC reference")
    for item in results:
        d, c = acf_curve(item["centers"], item["weights"])
        ax.plot(d, c, marker="o", markersize=2.2, linewidth=1.0, alpha=0.82, label=item["method"])
    ax.set_xlabel("Inter-site distance (km)")
    ax.set_ylabel("Correlation")
    ax.set_title("Spatial Correlation Preservation for All 18 HQ Methods")
    ax.grid(alpha=0.25)
    ax.legend(ncol=3, fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_exceedance_error(results: list[dict], X_mc: np.ndarray, path: Path) -> None:
    threshold = 0.4
    ref = exceedance_map(X_mc, threshold)
    fig, axes = plt.subplots(3, 6, figsize=(13.5, 7.2), constrained_layout=True)
    vmax = 0.35
    for ax, item in zip(axes.ravel(), results):
        pred = exceedance_map(item["centers"], threshold, item["weights"])
        im = ax.imshow(grid_image(pred - ref), cmap="RdBu_r", vmin=-vmax, vmax=vmax, origin="lower")
        ax.set_title(item["method"], fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.82, label="HQ - MC exceedance probability")
    fig.suptitle(r"Exceedance Error Maps for All 18 HQ Methods, $P[S_a(T=0.1s)>0.4g]$", fontsize=12)
    fig.savefig(path)
    plt.close(fig)


def plot_im_maps(results: list[dict], X_mc: np.ndarray, path: Path) -> None:
    fig, axes = plt.subplots(3, 6, figsize=(13.5, 7.2), constrained_layout=True)
    vmin = np.percentile(np.exp(X_mc), 5)
    vmax = np.percentile(np.exp(X_mc), 95)
    for ax, item in zip(axes.ravel(), results):
        idx = int(np.argmax(item["weights"]))
        im = ax.imshow(grid_image(np.exp(item["centers"][idx])), cmap="YlOrRd", vmin=vmin, vmax=vmax, origin="lower")
        ax.set_title(item["method"], fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.82, label=r"$S_a(T=0.1s)$ (g)")
    fig.suptitle("Representative High-Weight IM Map for Each of the 18 HQ Methods", fontsize=12)
    fig.savefig(path)
    plt.close(fig)


__all__ = [
    "METHODS",
    "N_QUANTA",
    "fit_method",
    "acf_curve",
    "exceedance_map",
    "plot_runtime",
    "plot_acf",
    "plot_exceedance_error",
    "plot_im_maps",
]
