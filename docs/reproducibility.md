# Replacement-Run and Archive-Limitations Guide

This guide describes how to execute new benchmark and seismic-quantizer runs from a clean clone. It does not claim byte-for-byte or numerical reproduction of the compiled manuscript tables. The original timing machine, raw timing archive, and complete seed records were not retained. The committed images under `results/sample/` are deliberately small software checks, not final paper results.

## What is and is not rebuildable

| Artifact | Current status |
|---|---|
| Table 2 | A new 15-path timing summary can be generated. Historical values and their exact environment are unrecoverable. Per-method timing boundaries also require validation before replacement values are compared scientifically. |
| Table 5 | The reviewed manuscript table is retained in `revision/data/table5_compiled.csv`; new-run SSE checkpoints and an RD utility exist. The historical raw run remains unavailable. |
| Table 7 | The corrected one-seed screening extension is retained and regenerable under `revision/`; the archived high-fidelity panel is not rebuildable end-to-end and predates the AS97 correction. |

The registry contains all 18 manuscript method labels, including KM, diagonal EM/GMM, and the retained random-projection plus MiniBatch definition of Ultra-Fast. Although the `CE-*` classes advertise warm-start support, the current benchmark runner does not transfer centers between resolutions. Treat replacement-run implementations as research scaffolding until each path is validated against the authors' source algorithms.

## 1. Create the environment

```bash
conda env create -f environment.yml
conda activate fq-rf
pip install -e ".[dev]"
```

If conda is unavailable, a virtual environment also works:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## 2. Verify the repository

```bash
pytest tests/ -q
jupyter nbconvert --to script notebooks/01_algorithm_benchmark.ipynb
jupyter nbconvert --to script notebooks/02_seismic_hazard.ipynb
```

## 3. Run a lightweight sample

Use this when checking a fresh clone, testing a pull request, or refreshing the visible GitHub gallery.

```bash
python scripts/make_sample_gallery.py
```

The sample intentionally uses fewer experiments, fewer simulations, and fewer resolutions than the paper. It is a software check, not a scientific result.

## 4. Record a replacement timing environment

Both command-line runners write `run_metadata.json` before computation and update it on success or failure. The JSON includes:

- CPU architecture/model when available, physical and logical core counts, and total RAM;
- exact Python and dependency versions plus the Git revision and dirty flag;
- known BLAS/OpenMP thread environment variables and loaded thread-pool sizes;
- the complete command configuration and deterministic seed policy;
- output paths, completion status, and timing summary convention.

Unset thread variables mean library defaults, not disabled multithreading. For a new single-thread timing campaign, set all known controls explicitly:

```bash
OMP_NUM_THREADS=1 \
OPENBLAS_NUM_THREADS=1 \
MKL_NUM_THREADS=1 \
VECLIB_MAXIMUM_THREADS=1 \
NUMEXPR_NUM_THREADS=1 \
BLIS_NUM_THREADS=1 \
python scripts/run_benchmark.py --help
```

This records the new machine faithfully; it cannot recover the historical machine.

## 5. Run a full replacement benchmark

The following command follows the documented paper-scale parameter sweep and produces a new result set:

```bash
python scripts/run_benchmark.py \
  --n_exp 100 \
  --nsim 3000 \
  --n-quanta 50 \
  --max-iter 20 \
  --tol 1e-4 \
  --data-seed 0 \
  --seed-start 0 \
  --R 128 256 512 1024 2048 4096 8192 16384 \
  --methods LX LE LK HT KN KM EM/GMM ANN-FQ RP-ANN-FQ KD-ANN-FQ MB HK MR-FQ Ultra-Fast CE-LE CE-MB SVD-CE-LE RP-CE-LE \
  --results results/runtime/benchmark_full
```

The output directory contains per-method pickle checkpoints, `master_summary.csv`, and `run_metadata.json`. Table-style timing columns use the arithmetic mean and sample standard deviation (`ddof=1`). Heavy methods such as hierarchical Ward clustering and Elkan variants may take substantially longer at high resolution. Keep large pickle checkpoints in `results/runtime/`; do not commit result `.pkl` files or large generated artifacts.

The command uses the synthetic fallback data generator. It does not select an archived original CSV. Method implementations currently time different internal boundaries—for example, some preprocessing occurs outside a method's reported timer—so standardize and validate timing scope before adopting a replacement Table 2.

## 6. Generate replacement seismic quantizers

```bash
python scripts/run_seismic.py \
  --N 50 200 \
  --max_iter 150 \
  --tol 1e-4 \
  --nsim-factor 100 \
  --npsim-factor 1000 \
  --seed-base 42 \
  --out results/runtime/seismic_full
```

The seismic modules preserve the domain-specific corrections used by the project:

- `B_EPS_KM = 8.5` for Jayaram and Baker (2009) at `T = 0.1 s`.
- The spatial correlation is `exp(-3h/b)`.
- The quantizer sizes are `N = 50` and `N = 200`.
- Contour figures use latitude/longitude axes for map interpretation.

The command writes quantizer `.npz` files and `run_metadata.json`; by itself it does **not** reproduce Table 7. The separate `revision/scripts/run_revision_analyses.py --targets seismic` workflow runs the corrected 18-method one-seed screening, Monte Carlo reference, exceedance-error calculation, and exports the revised screening data. That screening is not a replacement for the archived multi-seed high-fidelity panel. The corrected Abrahamson-Silva magnitude branch changes simulated events above `M=6.4`, so prior seismic outputs must not be mixed with new ones.

## 7. Audit and regenerate revision artifacts

The final Overleaf source, all 21 figures, manuscript-transcribed tables, retained notebook, new-screening CSVs, and revision-specific scripts are under `paper/` and `revision/`. Start with `revision/README.md` and `revision/REVISION_AUDIT.md`. These directories preserve both the usable artifacts and the evidence limitations instead of presenting replacement runs as recovered historical runs.

## 8. Artifact policy

Commit:

- source code,
- notebooks,
- small CSV summaries,
- small curated PNGs that make the repository readable.

Do not commit:

- large `.pkl` checkpoints,
- full runtime directories,
- generated notebooks from smoke execution,
- raw unpublished result sets unless the authors explicitly approve them.

This policy keeps the repository useful for reviewers and students while avoiding stale or oversized artifacts.
