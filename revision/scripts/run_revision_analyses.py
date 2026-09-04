from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import hq_screening as hq
from applications.seismic_hazard.geometry import R_GRID, fault_segs, points_xy, pt_to_seg_dist, rupture_endpoints
from applications.seismic_hazard.gmm import as97_ln_sa, rupture_length_km
from applications.seismic_hazard.simulation import cholesky_factor

FIG = ROOT / "paper" / "Final Figures"
DATA = ROOT / "revision" / "data"
FIG.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)


def simulate_maps_fast(nsim: int, seed: int) -> np.ndarray:
    """Vectorized-residual equivalent of the repository seismic simulator."""
    rng = np.random.default_rng(seed)
    L = cholesky_factor()
    X = np.empty((int(nsim), R_GRID), dtype=float)
    for i in range(int(nsim)):
        seg = "AB" if rng.uniform() < 0.5 else "CD"
        p0, p1 = fault_segs[seg]
        epi = (1.0 - (t := rng.uniform())) * p0 + t * p1
        M = float(rng.triangular(5.5, 6.0, 6.5))
        depth = float(rng.triangular(2.0, 4.0, 6.0))
        rs, re = rupture_endpoints(epi, seg, rupture_length_km(M))
        horizontal = pt_to_seg_dist(points_xy, rs, re)
        X[i] = as97_ln_sa(M, np.sqrt(horizontal**2 + depth**2))
    # Residuals are independent of the event parameters, so a batched draw is
    # distributionally identical and much faster than one matrix-vector call/map.
    X += rng.standard_normal((nsim, R_GRID)) @ L.T
    return X


def weighted_cov(maps: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    if weights is None:
        centered = maps - maps.mean(axis=0)
        return centered.T @ centered / max(len(maps) - 1, 1)
    mean = np.average(maps, axis=0, weights=weights)
    centered = maps - mean
    return centered.T @ (centered * weights[:, None])


def cov_pattern_r(reference: np.ndarray, estimate: np.ndarray) -> float:
    iu = np.triu_indices_from(reference, k=1)
    return float(np.corrcoef(reference[iu], estimate[iu])[0, 1])


def exceedance_errors(item: dict, X_mc: np.ndarray, thresholds=(0.2, 0.4, 0.6)) -> tuple[float, float]:
    errors = []
    for threshold in thresholds:
        pred = hq.exceedance_map(item["centers"], threshold, item["weights"])
        ref = hq.exceedance_map(X_mc, threshold)
        errors.append(np.abs(pred - ref))
    stacked = np.stack(errors)
    return float(stacked.max()), float(stacked.mean())


def run_seismic_screening() -> pd.DataFrame:
    (DATA / "hq_all18_run_config.json").write_text(
        json.dumps(
            {
                "N_quanta": 50,
                "N_sim_training": 1000,
                "N_mc_reference": 3000,
                "R_GRID": int(R_GRID),
                "training_seed": 20260817,
                "reference_seed": 20260818,
                "method_seed_rule": "20260900 + zero_based_method_index",
                "quantizer_sensitivity_seed_rule": "20261000 + N",
                "ground_motion_model": "corrected_piecewise_AS97",
                "ultra_fast_implementation": "GaussianRandomProjection(d=64) + MiniBatchKMeans(B=512,max_iter=40,n_init=1); full-space centroid reconstruction",
                "timing_scope": "end-to-end fit_method branch including projection and reconstruction",
            },
            indent=2,
        )
        + "\n"
    )
    X = simulate_maps_fast(1000, 20260817)
    X_mc = simulate_maps_fast(3000, 20260818)
    total_ss = float(np.sum((X - X.mean(axis=0)) ** 2))
    ref_cov = weighted_cov(np.exp(X_mc))
    rows = []
    results = []
    hq.N_QUANTA = 50
    for i, method in enumerate(hq.METHODS):
        item = hq.fit_method(method, X, 20260900 + i)
        max_err, mean_err = exceedance_errors(item, X_mc)
        acf_ref = hq.acf_curve(X_mc)[1]
        acf_est = hq.acf_curve(item["centers"], item["weights"])[1]
        item["acf_rmse"] = float(np.sqrt(np.nanmean((acf_est - acf_ref) ** 2)))
        item["exceedance_mae"] = mean_err
        results.append(item)
        rows.append(
            {
                "method": method,
                "elapsed_sec": item["elapsed"],
                "sse": item["sse"],
                "relative_distortion_vs_lx_pct": np.nan,
                "n_iter": item["n_iter"],
                "variance_captured_pct": 100.0 * (1.0 - item["sse"] / total_ss),
                "max_exceedance_error": max_err,
                "mean_exceedance_error": mean_err,
                "acf_rmse": item["acf_rmse"],
                "cov_pattern_r": cov_pattern_r(ref_cov, weighted_cov(np.exp(item["centers"]), item["weights"])),
            }
        )
    df = pd.DataFrame(rows)
    lx = float(df.loc[df.method == "LX", "sse"].iloc[0])
    df["relative_distortion_vs_lx_pct"] = 100.0 * (df.sse - lx) / lx
    df.to_csv(DATA / "hq_all18_revision_metrics.csv", index=False)
    hq.plot_runtime(df, FIG / "fig16_hq_runtime_all18_methods_updated.pdf")
    hq.plot_acf(results, X_mc, FIG / "fig17_hq_acf_all18_methods_updated.pdf")
    hq.plot_exceedance_error(results, X_mc, FIG / "fig18_hq_exceedance_error_all18_methods.pdf")
    hq.plot_im_maps(results, X_mc, FIG / "fig19_hq_representative_im_all18_methods.pdf")

    # Quantizer-size screening for Table 8. It is intentionally kept separate
    # from the paper's larger N_sim=100N validation runs.
    ns_rows = []
    for method in ["LK", "KN", "RP-ANN-FQ"]:
        for N in [50, 100, 200]:
            hq.N_QUANTA = N
            item = hq.fit_method(method, X, 20261000 + N)
            max_err, _ = exceedance_errors(item, X_mc)
            ns_rows.append(
                {
                    "method": method,
                    "N": N,
                    "runtime_sec": item["elapsed"],
                    "variance_captured_pct": 100.0 * (1.0 - item["sse"] / total_ss),
                    "max_exceedance_error": max_err,
                    "cov_pattern_r": cov_pattern_r(
                        ref_cov,
                        weighted_cov(np.exp(item["centers"]), item["weights"]),
                    ),
                }
            )
    pd.DataFrame(ns_rows).to_csv(DATA / "seismic_quantizer_size_screening.csv", index=False)
    return df


def pareto_mask(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    keep = np.ones(len(x), dtype=bool)
    for i in range(len(x)):
        keep[i] = not np.any((x <= x[i]) & (y <= y[i]) & ((x < x[i]) | (y < y[i])))
    return keep


def annotate_panel(
    ax,
    df: pd.DataFrame,
    xcol: str,
    ycol: str,
    title: str,
    ylabel: str,
    label_methods: set[str] | None = None,
    label_pareto: bool = True,
) -> None:
    x = df[xcol].to_numpy(float)
    y = df[ycol].to_numpy(float)
    mask = pareto_mask(x, y)
    ax.scatter(x[~mask], y[~mask], s=28, color="#7A8A99", alpha=0.72)
    ax.scatter(x[mask], y[mask], s=52, color="#C0392B", zorder=3, label="Pareto-efficient")
    order = np.argsort(x[mask])
    ax.plot(x[mask][order], y[mask][order], color="#C0392B", lw=1.2, alpha=0.8)
    labels = set(df.loc[mask, "method"]) if label_pareto else set()
    labels.update(label_methods or set())
    offsets = {
        "LX": (4, -10), "LE": (4, 5), "LK": (4, 10), "KN": (4, -12),
        "CE-LE": (4, 7), "Ultra-Fast": (4, -2), "RP-ANN-FQ": (4, 8),
        "ANN-FQ": (4, 5), "KD-ANN-FQ": (4, -10), "MB": (4, 5),
    }
    for _, row in df[df["method"].isin(labels)].iterrows():
        ax.annotate(
            row["method"],
            (row[xcol], row[ycol]),
            xytext=offsets.get(row["method"], (4, 4)),
            textcoords="offset points",
            fontsize=6.8,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Wall-clock time (s, log scale)")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, which="both", alpha=0.24)


def make_seismic_pareto(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0), constrained_layout=True)
    annotate_panel(
        axes[0], df, "elapsed_sec", "relative_distortion_vs_lx_pct",
        "(a) Time vs. seismic relative distortion", "RD vs. LX (%)",
        {"LX", "CE-LE", "Ultra-Fast", "KN", "RP-ANN-FQ"}, False,
    )
    annotate_panel(
        axes[1], df, "elapsed_sec", "max_exceedance_error",
        "(b) Time vs. worst exceedance error", "Maximum absolute exceedance error",
        {"LX", "CE-LE", "Ultra-Fast", "KN", "RP-ANN-FQ"}, False,
    )
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Seismic HQ time-accuracy Pareto screening (N=50, R=1,116)", fontsize=12)
    fig.savefig(FIG / "fig20_hq_pareto_time_accuracy.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fidelity_pareto() -> None:
    # Values are the saved 100-seed R=1024 output from
    # FQ_Clustering_FinalBenchmark-2.ipynb.
    rows = [
        ("LX", 0.0320, 0.24822, 0.13106), ("LE", 0.0330, 0.24822, 0.13106),
        ("HT", 1.0176, 0.27765, 0.12501), ("KN", 0.0046, 0.27831, 0.08247),
        ("LK", 0.2116, 0.24767, 0.13105), ("HK", 1.0339, 0.24384, 0.14497),
        ("MB", 0.4072, 0.25315, 0.12091), ("ANN-FQ", 0.0054, 0.27840, 0.08234),
        ("RP-ANN-FQ", 0.0086, 0.28135, 0.07064), ("KD-ANN-FQ", 0.1066, 0.27831, 0.08247),
        ("MR-FQ", 0.2330, 0.24766, 0.13103), ("CE-LE", 0.0142, 0.24729, 0.13066),
        ("CE-MB", 0.0966, 0.24478, 0.12998), ("SVD-CE-LE", 0.1594, 0.24612, 0.13456),
        ("RP-CE-LE", 0.2662, 0.27686, 0.09825),
    ]
    df = pd.DataFrame(rows, columns=["method", "elapsed_sec", "M1", "M3"])
    df.to_csv(DATA / "fidelity_pareto_R1024.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0), constrained_layout=True)
    focus = {"LX", "KN", "CE-LE", "RP-ANN-FQ", "MB"}
    annotate_panel(axes[0], df, "elapsed_sec", "M1", "(a) Time vs. mean PDF error", r"$M_1$", focus)
    annotate_panel(axes[1], df, "elapsed_sec", "M3", "(b) Time vs. mean ACF error", r"$M_3$", focus)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Fidelity-based Pareto comparison at R=1,024 (100 seeds)", fontsize=12)
    fig.savefig(FIG / "fig21_fidelity_pareto_M1_M3.pdf", bbox_inches="tight")
    plt.close(fig)


def make_scaling_projection() -> None:
    R = np.array([128, 256, 512, 1024, 2048, 4096, 8192, 16384], float)
    measured = {
        "LX": [0.0197, 0.0276, 0.0402, 0.0559, 0.1139, 0.2228, 0.4485, 0.8724],
        "CE-LE": [0.0307, 0.0209, 0.0288, 0.0503, 0.0797, 0.1563, 0.2846, 0.5568],
        "KN": [0.00567, 0.00581, 0.00681, 0.00795, 0.01416, 0.02313, 0.04599, 0.07558],
        "RP-ANN-FQ": [0.1962, 0.4406, 0.4632, 0.4617, 0.5583, 0.9724, 1.4671, 1.9036],
        "Ultra-Fast": [0.3174, 0.2807, 0.2844, 0.3183, 0.3252, 0.3180, 0.3139, 0.2957],
    }
    timing_scope = {
        "LX": "compiled timer",
        "CE-LE": "compiled timer",
        "KN": "compiled timer",
        "RP-ANN-FQ": "historical setup boundary unverified",
        "Ultra-Fast": "clustering kernel only; projection excluded",
    }
    colors = dict(zip(measured, ["#1f77b4", "#d62728", "#ff7f0e", "#9467bd", "#2ca02c"]))
    Rp = np.geomspace(R[-1], 1e6, 160)
    fig, ax = plt.subplots(figsize=(8.8, 5.8), constrained_layout=True)
    projection_rows = []
    for name, vals in measured.items():
        y = np.asarray(vals)
        fit = R >= 2048
        exponent, log_intercept = np.polyfit(np.log(R[fit]), np.log(y[fit]), 1)
        ax.loglog(R, y, "o-", color=colors[name], lw=1.7, ms=4.5, label=f"{name}: fit p={exponent:.2f}")
        yp = np.exp(log_intercept) * Rp ** exponent
        ax.loglog(Rp, yp, "--", color=colors[name], lw=1.7, alpha=0.85)
        projection_rows.append((name, exponent, y[-1], float(yp[-1]), timing_scope[name]))
    ax.axvline(R[-1], color="0.3", ls=":", lw=1.2)
    ax.text(R[-1] * 1.08, 0.005, "projection begins", rotation=90, va="bottom", fontsize=8)
    ax.set_xlabel("Discretization R")
    ax.set_ylabel("Wall-clock time (s)")
    ax.set_title("Measured scaling and fitted projection to R=1,000,000")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(ncol=2, fontsize=7.5, frameon=False)
    fig.savefig(FIG / "fig22_scaling_projection_R1e6.pdf", bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(projection_rows, columns=["method", "fitted_exponent_R2048_to_R16384", "time_at_16384_sec", "projected_time_at_1e6_sec", "timer_scope_caveat"]).to_csv(
        DATA / "scaling_projection_R1e6.csv", index=False
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Regenerate the explicitly labeled revision analyses."
    )
    parser.add_argument(
        "--targets",
        nargs="+",
        choices=("seismic", "fidelity", "scaling"),
        default=("seismic", "fidelity", "scaling"),
        help="Analyses to run; the seismic target is the expensive one-seed screening.",
    )
    args = parser.parse_args()
    start = time.perf_counter()
    if "seismic" in args.targets:
        seismic = run_seismic_screening()
        make_seismic_pareto(seismic)
    if "fidelity" in args.targets:
        make_fidelity_pareto()
    if "scaling" in args.targets:
        make_scaling_projection()
    print(f"Revision analyses completed in {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    main()
