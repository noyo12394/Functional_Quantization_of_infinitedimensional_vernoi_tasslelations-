# Different clustering algorithms for the functional quantization of random fields

Sena Mursel, Daniel Conus, Wei-Min Huang, Manuel Miranda, and Paolo Bocchini. Journal target: *Applied Mathematics and Computation*.

Functional quantization (FQ) replaces a random field by a small weighted set of representative fields. This repository provides an executable research-code scaffold for new benchmark and seismic-quantizer runs. The surviving archive does **not** reproduce the paper's compiled numerical tables byte-for-byte; the limits are documented below.

[![CI](https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-/actions/workflows/ci.yml/badge.svg)](https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-/actions/workflows/ci.yml) [![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue)](#) [![License MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE) [![DOI pending](https://img.shields.io/badge/DOI-pending-lightgrey)](#)

![Pareto teaser](results/sample/figures/pareto_R4096.png)

## Visible sample results

The repository includes a lightweight pre-run sample under `results/sample/` so the figures render immediately on GitHub before a full paper-scale run. These images are smoke-test artifacts, not a substitute for the final paper results; regenerate paper-scale figures with the commands below after the updated result set is ready.

| Benchmark samples | Timing and distortion |
|---|---|
| ![Sample random-field realizations](results/sample/figures/fig2_sample_realizations.png) | ![Mean computational time](results/sample/figures/fig6_mean_time.png) |
| ![Relative distortion boxplots](results/sample/figures/fig3_rd_boxplots.png) | ![Relative distortion trend](results/sample/figures/fig4_rd_trend.png) |
| ![Iterations to CVT](results/sample/figures/fig8_iter_cvt.png) | ![M1-M4 accuracy metrics](results/sample/figures/fig9_accuracy.png) |
| ![Pareto plot](results/sample/figures/pareto_R256.png) | ![Pareto teaser](results/sample/figures/pareto_R4096.png) |

| Seismic application samples | Correction checks |
|---|---|
| ![Seismic geometry](results/sample/figures/seismic_geometry.png) | ![Jayaram and Baker correlation decay](results/sample/figures/seismic_correlation_decay.png) |
| ![Sample exceedance contour](results/sample/figures/seismic_exceedance_sample.png) | |

## What this repo contains

The package registers 15 clustering code paths for timing, sum-of-squared-error (SSE), and iteration experiments. The lightweight benchmark notebook executes four of them (`LX`, `LK`, `KN`, and `MB`); the command-line runner can invoke all registered paths for a new run. These are replacement experiments, not recovered paper artifacts.

The seismic code generates FQ-IDCVT quantizers and small demonstration maps over a Southern California domain using Abrahamson and Silva (1997) ground-motion coefficients and Jayaram and Baker (2009) spatial correlation. It does not currently build the paper's multi-method Table 7, its Monte Carlo error columns, or the complete seismic figure set.

## Quick-start (5 commands)

```bash
git clone https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-.git
cd Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-
conda env create -f environment.yml && conda activate fq-rf
pip install -e .
jupyter lab notebooks/01_algorithm_benchmark.ipynb
```

## Executable replacement-run workflow

The commands in this section create a new result set on the current machine. They do not reconstruct the historical timing environment or certify agreement with the compiled manuscript tables.

Run the lightweight checks first:

```bash
make setup
make test
make smoke
```

Run a compact sample that updates `results/sample/`:

```bash
make sample
```

Run paper-scale jobs when you are ready to spend the compute time:

```bash
python scripts/run_benchmark.py --n_exp 100 --nsim 3000 --n-quanta 50 --max-iter 20 --tol 1e-4 --data-seed 0 --seed-start 0 --R 128 256 512 1024 2048 4096 8192 16384 --methods LX LE HT KN LK HK MB ANN-FQ RP-ANN-FQ KD-ANN-FQ MR-FQ CE-LE CE-MB SVD-CE-LE RP-CE-LE --results results/runtime/benchmark_full
python scripts/run_seismic.py --N 50 200 --max_iter 150 --tol 1e-4 --nsim-factor 100 --npsim-factor 1000 --seed-base 42 --out results/runtime/seismic_full
```

### Paper artifact map

- **Table 2 (mean timings): replacement scaffold only.** The benchmark command writes `master_summary.csv` with arithmetic means and sample standard deviations plus `run_metadata.json`. The manuscript values cannot be recovered because the original timing archive, exact machine, and seed list were not retained.
- **Table 5 (time–quality ranking): partial utilities only.** Benchmark checkpoints retain SSE values and `fq.analysis.relative_distortion` can derive paired RD values. No committed command assembles the published ranking, and no final Table 5 artifact is included.
- **Table 7 (seismic comparison): not reproduced.** `scripts/run_seismic.py` generates only FQ-IDCVT quantizers for requested `N`. It does not run the multi-method comparison, 50,000-sample Monte Carlo reference, exceedance-error calculation, or table export. The Abrahamson–Silva correction also requires any legacy seismic results to be regenerated.

Every new command-line run writes a machine-readable `run_metadata.json` containing hardware, Python and library versions, Git revision, thread settings and loaded thread pools, full configuration, and seeds. See [docs/reproducibility.md](docs/reproducibility.md) for a single-thread example and limitations.

See [docs/reproducibility.md](docs/reproducibility.md) for the full clean-clone workflow, compute notes, and artifact policy.

## Methods table


| Code | Full name | Paper section | Big-O complexity | Achieves CVT | Novel in this paper |
|------|-----------|---------------|-----------------|--------------|---------------------|
| LX | Lloyd exhaustive (random init) | 2.2.1 | O(N_sim · N · R · n_iter) | Yes | No |
| LE | Lloyd + Elkan triangle inequality | 2.2.2 | O(N_sim · N · R + N² · R · n_iter) | Yes | No |
| HT | Agglomerative hierarchical (Ward) | 2.2.3 | O((N_sim − N)² · R) | No | No |
| KN | Exhaustive k-NN one-pass | 2.2.5 | O(N_sim · N · R) | No | No |
| LK | Lloyd with k-means++ init | 2.2.7 | O(N_sim · N · R · n_iter) | Yes | Yes (hybrid) |
| HK | Hierarchical-init → Lloyd refine | — | O((N_sim−N)²·R + N_sim·N·R·n_iter) | Yes | Yes |
| MB | MiniBatch k-means | — | O(N_sim · N · R) | Approx | No |
| ANN-FQ | NearestNeighbors one-pass | — | O(N_sim · N · R) | No | No |
| RP-ANN-FQ | Random Projection + ANN | — | O(N_sim · R · d + N_sim · N · d) | No | Yes |
| KD-ANN-FQ | KDTree ANN one-pass | — | O(N_sim · N · R) | No | No |
| MR-FQ | Multi-resolution FQ | — | O(N_sim·N·R_coarse + N_sim·N·R·n_fine) | Yes | Yes |
| CE-LE | Continuation Elkan across R | — | O(N_sim · N · R · n_iter) warm | Yes | Yes |
| CE-MB | Continuation MiniBatch across R | — | O(N_sim · N · R) warm | Approx | Yes |
| SVD-CE-LE | TruncatedSVD + Elkan refine | — | O(N_sim · p · R + N_sim · N · R · 2) | Yes | Yes |
| RP-CE-LE | Random Projection + Continuation Elkan | — | O(N_sim · R · d + N_sim · N · d · n_iter) | Yes | Yes |

The method labels mirror the intended paper variants, but they should not be treated as validation of algorithmic equivalence. In particular, the current runner does not transfer centers between resolutions, so code paths labelled `CE-*` do not yet perform cross-resolution continuation.

## Sample-output interpretation

**Figs. 3-4 (Relative Distortion):** Relative distortion (RD) measures the fractional SSE increase relative to LX at the same resolution and experiment seed. Lloyd-family methods such as LE, LK, HK, MR-FQ, and continuation methods are expected to match LX most closely because they iterate toward CVT states.

**Fig. 6 (Computational time):** KN is fastest because it performs one nearest-center pass; HT is slowest because Ward clustering scales quadratically in the number of simulations; LK nearly matches LX speed while improving initialization.

**Fig. 7 (Analytical vs numerical complexity):** The dashed analytical curves scale the Big-O formulas in the table to the first measured point and confirm the observed numerical growth trends.

**Fig. 8 (Iterations to CVT):** LK consistently requires fewer iterations than LX because k-means++ initialization starts closer to stable centroids.

**Fig. 9 (M1-M4 accuracy):** FQ-based iterative methods outperform one-pass methods on probability density function (PDF) and autocorrelation function (ACF) fidelity because their centroids better represent tassel means.

**Seismic application:** the committed gallery contains a small simulation-based contour for software inspection. The manuscript's `<0.01` maximum-exceedance-error statement has no retained supporting run in this repository and is not independently verified here.

## Adding a new algorithm

Start with `notebooks/03_add_your_own_method.ipynb`. A minimal method follows the same interface:

```python
# fq/algorithms/my_method.py
from .base import FQAlgorithm
import numpy as np, time

class MyMethod(FQAlgorithm):
    name = "MY"
    heavy = False   # set True to cap at R_MAX_HEAVY

    def step(self, Xr: np.ndarray, seed: int) -> dict:
        t0 = time.perf_counter()
        # --- your clustering logic here ---
        centers = ...
        labels  = ...
        # ----------------------------------
        sse = float(np.sum((Xr - centers[labels])**2))
        return dict(time=time.perf_counter()-t0, sse=sse,
                    iter=1, centers=centers)

# register in fq/algorithms/__init__.py:
# from .my_method import MyMethod
# ALGORITHMS["MY"] = MyMethod
```

## Data

**Benchmark:** the command-line runner always generates the documented synthetic fallback using `fq.data.synthesize_paper_data()`. A CSV loader is available for custom workflows, but the original input archive is not selected by the provided command.

**Seismic:** all inputs are fully parameterised (fault coordinates, AS97 coefficients, J&B 2009 correlation length). No external data download needed.

See [data/README.md](data/README.md) for where to place optional external CSV inputs and which result files should remain uncommitted.

## Figure-related code coverage

| Figure | Current repository coverage |
|--------|-----------------------------|
| Fig. 2 | Partial: sample realizations; no complete published spectra panel |
| Figs. 3-4 | RD plotting functions for newly generated checkpoints |
| Fig. 5 | No dedicated time-boxplot implementation |
| Fig. 6 | Mean-time plotting function for new runs |
| Fig. 7 | Scaled analytical-guide plotting function; no $R\approx10^6$ projection |
| Fig. 8 | Iteration plotting function for selected methods |
| Fig. 9 | M1-M4 smoke plot for runs that explicitly retain centers; the full CLI does not currently retain them |
| Figs. 2.8-2.13 | Not implemented as complete paper figures |
| Fig. 2.14 | Small style demonstration only; not the retained paper-scale result |

## Citation

```bibtex
@article{mursel2024fq,
  title   = {Different clustering algorithms for the functional quantization of random fields},
  author  = {Mursel, Sena and Conus, Daniel and Huang, Wei-Min and Miranda, Manuel and Bocchini, Paolo},
  journal = {Applied Mathematics and Computation},
  year    = {2024},
  note    = {Preprint submitted October 2023}
}
```
