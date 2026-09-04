# Revision evidence and regeneration guide

This directory connects Sena Mursel's 14 revision requests to the exact source, data summaries, and scripts retained for the August 2026 manuscript revision.

## Status

- 7 requests are fully implemented.
- 7 requests are partially implemented with explicit limitations.
- 0 requests were ignored.

See `REVISION_AUDIT.md` for the item-by-item evidence and blockers.

## Directory map

- `data/`: manuscript-transcribed tables, retained 100-seed summaries, corrected one-seed seismic screening output, quantizer-size screening, scaling-fit output, and memory measurements.
- `scripts/run_revision_analyses.py`: regenerates the corrected seismic screen and Pareto plot, the M1/M3 Pareto figure, and the `R = 10^6` projection.
- `scripts/regenerate_core_seismic_figures.py`: regenerates corrected-model geometry, representative-map, and spatial-correlation figures.
- `scripts/profile_memory.py`: launches isolated workers for LX, MB, CE-MB, HT, and HK and regenerates the memory CSV/figure.
- `scripts/fix_fig12_labels.py`: reproduces the label-only correction to the retained legacy diagnostic.
- `archive/FQ_Clustering_FinalBenchmark-2.ipynb`: immutable retained 100-seed notebook used only where its saved output is explicitly identified.
- `archive/fig12_exceedance_correlation_latest.pdf`: source for the label repair.

## Commands

Install the repository and revision dependencies:

```bash
conda env create -f environment.yml
conda activate fq-rf
pip install -e ".[dev,paper]"
```

Regenerate the lightweight, data-backed plots without rerunning seismic clustering:

```bash
python revision/scripts/run_revision_analyses.py --targets fidelity scaling
```

Run the corrected one-seed seismic screening and its figures:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
python revision/scripts/run_revision_analyses.py --targets seismic
```

Regenerate the corrected core seismic figures:

```bash
python revision/scripts/regenerate_core_seismic_figures.py
```

Repeat the isolated-process memory profile using the committed compressed input:

```bash
python revision/scripts/profile_memory.py
```

Compile the manuscript:

```bash
cd paper
tectonic --keep-logs --reruns 2 main.tex
```

## Reproducibility boundary

The committed revision outputs are auditable, but the repository cannot recreate evidence that was never retained. In particular, it cannot recover the original Table 2 hardware, raw timing repetitions, or exact legacy Table 7 configuration. New runs must be treated as replacement experiments and must retain `run_metadata.json`, seeds, and timing boundaries.
