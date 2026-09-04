"""Run isolated peak-RSS measurements and regenerate the memory figure."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "revision" / "data" / "samples.csv.gz"
DEFAULT_CSV = ROOT / "revision" / "data" / "peak_memory_profile.csv"
DEFAULT_FIGURE = ROOT / "paper" / "Final Figures" / "fig23_peak_memory_profile.pdf"

METHOD_RESOLUTION = {
    "LX": 16384,
    "MB": 16384,
    "CE-MB": 16384,
    "HT": 4096,
    "HK": 4096,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--figure", type=Path, default=DEFAULT_FIGURE)
    args = parser.parse_args()

    worker = Path(__file__).with_name("memory_worker.py")
    env = os.environ.copy()
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        env[name] = "1"

    rows = []
    for method, resolution in METHOD_RESOLUTION.items():
        completed = subprocess.run(
            [sys.executable, str(worker), method, str(resolution), str(args.input)],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        rows.append(json.loads(completed.stdout.strip().splitlines()[-1]))

    frame = pd.DataFrame(rows)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.csv, index=False)

    colors = ["#1f77b4", "#2ca02c", "#17becf", "#9467bd", "#8c564b"]
    fig, ax = plt.subplots(figsize=(8.8, 5.5), constrained_layout=True)
    bars = ax.bar(frame["method"], frame["peak_rss_mib"], color=colors)
    for bar, resolution in zip(bars, frame["R"]):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(frame["peak_rss_mib"]) * 0.025,
            f"R={int(resolution):,}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    ax.set_ylabel("Peak process RSS (MiB)")
    ax.set_title("Peak-memory profile (single process, single thread)")
    ax.grid(axis="y", alpha=0.25)
    args.figure.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.figure, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
