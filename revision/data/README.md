# Revision data inventory

| File | Role | Evidence status |
|---|---|---|
| `table2_compiled.csv` | Values transcribed from manuscript Table 2 | Historical aggregate; raw timing runs unavailable |
| `table5_compiled.csv` | Revised composite ranking | Recalculated from compiled manuscript inputs |
| `table7_archived_high_fidelity.csv` | Legacy Table 7(a) | Predates corrected AS97 branch |
| `table7_corrected_screening.csv` | Requested CE-LE, Ultra-Fast, KN, RP-ANN-FQ rows plus LX | Corrected one-seed screen |
| `hq_all18_revision_metrics.csv` | Common 18-method seismic screening | Corrected one-seed screen |
| `hq_all18_run_config.json` | Exact screening configuration and seed policy | Executed revision configuration |
| `seismic_quantizer_size_screening.csv` | LK, KN, RP-ANN-FQ at N=50,100,200 | Corrected one-seed screen |
| `fidelity_pareto_R1024.csv` | M1/M3 Pareto inputs | Retained 100-seed summaries for 15 methods |
| `scaling_projection_R1e6.csv` | Fitted exponents and projected times | Projection, not measurement |
| `peak_memory_profile.csv` | Isolated-process RSS measurements | One run per method |
| `archived_100seed_timing_subset.csv` | Available mean and sample SD subset | Separate notebook; not Table 2 uncertainty |
| `samples.csv.gz` | Saved input used by the memory worker | Compressed CSV; pandas reads it directly |

The legacy `hq_all18_metrics_legacy.csv` is retained only to document the earlier July screen and must not replace the corrected revision metrics.
