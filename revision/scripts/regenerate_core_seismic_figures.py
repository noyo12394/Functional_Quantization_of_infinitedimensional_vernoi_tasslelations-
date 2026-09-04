from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.cluster import KMeans

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from applications.seismic_hazard.geometry import (
    FAULT_TABLE,
    NX,
    NY,
    R_GRID,
    fault_segs,
    latlon_to_xy,
    points_xy,
    pt_to_seg_dist,
    rupture_endpoints,
    to_2d,
)
from applications.seismic_hazard.gmm import as97_ln_sa, rupture_length_km
from applications.seismic_hazard.simulation import cholesky_factor


OUT = ROOT / "paper" / "Final Figures"


def simulate_maps_fast(nsim: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    chol = cholesky_factor()
    X = np.empty((nsim, R_GRID), dtype=float)
    for i in range(nsim):
        seg = "AB" if rng.uniform() < 0.5 else "CD"
        p0, p1 = fault_segs[seg]
        t = rng.uniform()
        epi = (1 - t) * p0 + t * p1
        magnitude = float(rng.triangular(5.5, 6.0, 6.5))
        depth = float(rng.triangular(2.0, 4.0, 6.0))
        rs, re = rupture_endpoints(epi, seg, rupture_length_km(magnitude))
        horizontal = pt_to_seg_dist(points_xy, rs, re)
        X[i] = as97_ln_sa(magnitude, np.sqrt(horizontal**2 + depth**2))
    X += rng.standard_normal((nsim, R_GRID)) @ chol.T
    return X


def stripe_acf(maps: np.ndarray, weights: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    values = np.exp(maps).reshape(len(maps), NY, NX)[:, NY // 2, :]
    if weights is None:
        weights = np.full(len(values), 1.0 / len(values))
    else:
        weights = np.asarray(weights, float) / np.sum(weights)
    means = np.sum(values * weights[:, None], axis=0)
    centered = values - means
    variances = np.sum(centered**2 * weights[:, None], axis=0)
    correlations = []
    for lag in range(NX):
        terms = []
        for left in range(NX - lag):
            right = left + lag
            denom = np.sqrt(max(variances[left] * variances[right], 1e-15))
            terms.append(np.sum(weights * centered[:, left] * centered[:, right]) / denom)
        correlations.append(float(np.mean(terms)))
    spacing = float(np.mean(np.diff(to_2d(points_xy[:, 0])[NY // 2])))
    return np.arange(NX) * spacing, np.asarray(correlations)


def fit_lk(X: np.ndarray, n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    init = X[rng.choice(len(X), n, replace=False)]
    model = KMeans(
        n,
        init=init,
        n_init=1,
        max_iter=20,
        tol=1e-4,
        algorithm="lloyd",
        random_state=seed,
    ).fit(X)
    weights = np.bincount(model.labels_, minlength=n).astype(float) / len(X)
    return model.cluster_centers_, weights


def fault_geometry(X_mc: np.ndarray) -> None:
    rng = np.random.default_rng(20260819)
    epicenters = []
    for _ in range(120):
        seg = "AB" if rng.uniform() < 0.5 else "CD"
        p0, p1 = fault_segs[seg]
        t = rng.uniform()
        epicenters.append((1 - t) * p0 + t * p1)
    epicenters = np.asarray(epicenters)

    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    field = ax.contourf(
        to_2d(points_xy[:, 0]),
        to_2d(points_xy[:, 1]),
        to_2d(np.exp(X_mc[0])),
        levels=18,
        cmap="YlOrRd",
        alpha=0.82,
    )
    for seg, (p0, p1) in fault_segs.items():
        ax.plot([p0[0], p1[0]], [p0[1], p1[1]], "k-", lw=2.4, label=f"Fault {seg}")
    ax.scatter(epicenters[:, 0], epicenters[:, 1], s=8, c="#2166ac", alpha=0.55, label="120 sampled epicenters")
    for label, (lat, lon) in FAULT_TABLE.items():
        x, y = latlon_to_xy(lat, lon)
        ax.text(float(x) + 0.25, float(y) + 0.25, label, fontsize=9, weight="bold")
    fig.colorbar(field, ax=ax, label=r"$S_a(T=0.1\,\mathrm{s})$ (g)")
    ax.set_xlabel("Local east coordinate (km)")
    ax.set_ylabel("Local north coordinate (km)")
    ax.set_title("Corrected seismic-model geometry and one simulated IM map")
    ax.legend(loc="upper right", fontsize=8, framealpha=0.9)
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    fig.savefig(OUT / "fig11_fault_geometry.pdf", bbox_inches="tight")
    plt.close(fig)


def representative_maps(X: np.ndarray, X_mc: np.ndarray) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    fit50 = fit_lk(X, 50, 20261050)
    fit200 = fit_lk(X, 200, 20261200)
    sample = X_mc[0]
    selected = [sample]
    for centers, _ in [fit50, fit200]:
        idx = np.argmin(np.sum((centers - sample) ** 2, axis=1))
        selected.append(centers[idx])

    vals = np.exp(np.stack(selected))
    vmin, vmax = np.percentile(vals, [2, 98])
    titles = ["(a) Corrected-model MCS realization", "(b) Nearest LK quantum, N=50", "(c) Nearest LK quantum, N=200"]
    fig, axes = plt.subplots(1, 3, figsize=(11.4, 3.5), constrained_layout=True)
    for ax, field, title in zip(axes, vals, titles):
        im = ax.contourf(to_2d(points_xy[:, 0]), to_2d(points_xy[:, 1]), to_2d(field), levels=18, cmap="YlOrRd", vmin=vmin, vmax=vmax)
        for p0, p1 in fault_segs.values():
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]], "k-", lw=1.2)
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("East (km)")
        ax.set_aspect("equal", adjustable="box")
    axes[0].set_ylabel("North (km)")
    fig.colorbar(im, ax=axes, shrink=0.82, label=r"$S_a$ (g)")
    fig.savefig(OUT / "fig13_sample_im_maps.pdf", bbox_inches="tight")
    plt.close(fig)
    return fit50, fit200


def acf_figure(X_mc: np.ndarray, fit50: tuple[np.ndarray, np.ndarray], fit200: tuple[np.ndarray, np.ndarray]) -> None:
    lag, ref = stripe_acf(X_mc)
    _, acf50 = stripe_acf(fit50[0], fit50[1])
    _, acf200 = stripe_acf(fit200[0], fit200[1])
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.7), constrained_layout=True)
    axes[0].plot(lag, ref, "k-", lw=2, label="MCS reference")
    axes[0].plot(lag, acf50, "--", lw=1.7, label="LK N=50")
    axes[0].plot(lag, acf200, ":", lw=2, label="LK N=200")
    axes[0].set_xlabel("Separation distance (km)")
    axes[0].set_ylabel("Mean spatial correlation")
    axes[0].set_title("(a) Spatial-correlation diagnostic")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.25)
    axes[1].axhspan(-0.02, 0.02, color="0.85", label=r"$\pm0.02$ reference band")
    axes[1].plot(lag, acf50 - ref, "--", lw=1.7, label="N=50 minus MCS")
    axes[1].plot(lag, acf200 - ref, ":", lw=2, label="N=200 minus MCS")
    axes[1].axhline(0, color="k", lw=0.8)
    axes[1].set_xlabel("Separation distance (km)")
    axes[1].set_ylabel("Correlation difference")
    axes[1].set_title("(b) Quantizer minus reference")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.25)
    fig.savefig(OUT / "fig14_autocorrelation_corrected_screening.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    X = simulate_maps_fast(1000, 20260817)
    X_mc = simulate_maps_fast(3000, 20260818)
    fault_geometry(X_mc)
    fit50, fit200 = representative_maps(X, X_mc)
    acf_figure(X_mc, fit50, fit200)


if __name__ == "__main__":
    main()
