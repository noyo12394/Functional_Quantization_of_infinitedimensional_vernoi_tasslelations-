# ER paper revision audit

Updated: 2026-09-04

## Bottom line

Of Sena Mursel's 14 requested revision items, **7 are implemented, 7 are partially implemented and explicitly documented, and 0 are wholly absent**. The package is ready for a revision meeting, but it is **not submission-ready** because the exact historical Table 2 provenance and a corrected multi-seed high-fidelity seismic rerun are unavailable.

## Request-by-request status

| # | Requested revision | Status | What is now in the package | Remaining limitation |
|---|---|---|---|---|
| 1 | Verify every number in Conclusions and Practical Guidelines | Implemented | All specific times, speedups, ranks, and RD values were recalculated against manuscript tables. Unsupported HT/ANN/Ultra-Fast claims were corrected. | Table 2 itself remains a compiled table with incomplete provenance. |
| 2 | Check Fig. 2 hyperparameters against Tables 2/7 and Fig. 5 | Partial | Fig. 2 is explicitly labeled as an analytical operating point; Appendix A separates analytical, archived, legacy seismic, and new screening settings. A retained-code mismatch was surfaced: the timed Ultra-Fast implementation was RP + MiniBatch, not the earlier continuation/Elkan-burst prose. | Exact original Table 2 and legacy Table 7 run configurations were not retained, so they cannot be reconstructed or silently inferred. |
| 3 | Verify HAZUS Eq. 21 and Abrahamson--Silva Eq. 23/coefficient list | Implemented | HAZUS strike-slip regression is correct. AS97 now uses `a2=0.512` for `M<=6.4` and `a4=-0.144` for `M>6.4`; equation, local code, tests, and draft PR agree. | Legacy high-fidelity seismic results predate the AS97 code correction and need regeneration. |
| 4 | Complete Ezugwu, Omohundro, Shinozuka--Deodatis references | Implemented | Year, venue/report, volume/pages, and DOI/report details are present in the BibTeX database. | None identified. |
| 5 | Add seismic time--accuracy Pareto plot | Implemented as screening | Two-panel seismic Pareto plot covers all 18 method labels and uses RD vs. LX plus maximum exceedance error. The Ultra-Fast row was rerun with the retained RP + MiniBatch definition and end-to-end screening timer. | One deterministic ensemble/seed configuration; not a high-fidelity confidence-interval analysis. |
| 6 | Add M1 and M3 fidelity Pareto panels | Implemented | Two panels use saved 100-seed M1/M3 outputs for the 15 methods with retained fidelity data; no new benchmark run was invented. | Three methods lack retained M1/M3 data. |
| 7 | Extend Table 7 with CE-LE, Ultra-Fast, KN, RP-ANN-FQ | Partial | Table 7 is now a two-panel table: archived high-fidelity results plus the four requested methods and LX in a corrected common screening configuration. | Panels use different N, ensembles, seeds, and GMM code; a comparable corrected high-fidelity rerun is still required. |
| 8 | Extend scaling curves to R about 1e6 | Implemented with caveat | Power-law fits over R=2,048--16,384 are extrapolated to R=1e6; fitted exponents and timer-scope caveats are in the legend/CSV. | Projection-method historical timers are incomplete; projections are not measurements or end-to-end guarantees. |
| 9 | Profile peak memory for LX, MB, CE-MB, HT, HK | Partial | Isolated-process peak RSS is reported for all five methods; the manuscript weakens the memory claim because MB/CE-MB did not save total RSS with the full matrix resident. | HT/HK were feasible only at R=4,096 in the retained heavy-method run; each profile is one run and not a streaming pipeline. |
| 10 | Extend N-sensitivity beyond LK | Implemented as screening | LK, KN, and RP-ANN-FQ are reported at N=50, 100, 200 under a common corrected screening setup. | One seed and fixed Nsim=1,000; not comparable with the archived LK panel. |
| 11 | Document timing environment | Partial | Apple M2, 8 cores, 8 GB RAM, exact Python/library versions, and single-thread environment variables are documented for new revision analyses. Replacement runs in PR #2 now emit machine-readable CPU/RAM/version/thread metadata. | Original Table 2 machine and threading metadata are absent from supplied files. |
| 12 | Report Table 2 repetitions/mean-vs-median/SD | Partial | Table 2 is explicitly identified as means. A separate five-method, two-resolution mean+sample-SD subset from the saved 100-seed notebook is added to Appendix A and CSV with source SHA-256. | Those saved values do not match Table 2, so they are not misrepresented as Table 2 uncertainty. Original repetitions/seeds/raw values remain unavailable. |
| 13 | Public repository, README, and Zenodo DOI | Partial | Public GitHub repo exists. Draft PR #2 now consolidates the complete Overleaf package, 21 figures, reviewed PDF, exact baseline source, revision data, retained notebook/input, portable revision scripts, corrected AS97 code, all 18 method labels, tests, provenance, and a repository map. | PR is still draft/unmerged. Historical runs remain unrecoverable where noted. No tagged release or Zenodo DOI exists. |
| 14 | Consolidate algorithm hyperparameters | Partial | Appendix A now contains experiment-level provenance plus an 18-row method-specific table for the executed corrected screening, including leaf size, covariance regularization, batch size, projections, coarse/fine caps, and implementation differences. | Original Table 2 and legacy Table 7 method settings were not retained and are labeled unknown. |

## Important corrections made after the earlier revision task

- Corrected two contradictory method claims: HT is not the highest-distortion method, and ANN-FQ is not one of the fastest high-resolution methods in Table 2.
- Corrected the seismic "Ultra-Fast" implementation from a mislabeled five-iteration full-dimensional KMeans proxy to the retained Gaussian-random-projection + MiniBatch implementation.
- Regenerated the 18-method seismic metrics and Pareto plot. The corrected Ultra-Fast screening row is approximately 0.0343 s, 4.66% RD vs. LX, 0.264 maximum exceedance error, and 0.832 covariance-pattern correlation.
- Disclosed that the historical Ultra-Fast timer begins after projection, so its nearly constant Table 2 row is a clustering-kernel timing, not end-to-end runtime.
- Replaced assumed scaling exponents with fitted log--log power laws over the four largest compiled resolutions.
- Combined the legacy and requested screening method rows into one clearly separated two-panel Table 7.
- Added a retained 100-seed timing mean+SD subset without attributing it to Table 2.
- Fixed duplicated/missing seismic figure panel labels, reduced Pareto-label collisions, added PDF metadata, consolidated settings, and inserted a float barrier before the seismic derivation.

## Reproducibility repository status

- Public repository: https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-
- Draft correction/reproducibility PR: https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-/pull/2
- All-in-one revision branch: https://github.com/noyo12394/Functional_Quantization_of_infinitedimensional_vernoi_tasslelations-/tree/agent/fix-as97-piecewise
- Validation before push: 65 tests passed locally; the lightweight fidelity/scaling regeneration and the complete 61-page LaTeX build passed.

The PR intentionally says what can and cannot be reproduced. It does not claim that the historical Tables 2, 5, or 7 can be recreated exactly from the current public repo.

## Decisions/data needed from Sena and the authors

1. Recover the original Table 2 raw timing archive and machine record, or approve a standardized full rerun that replaces Table 2 and dependent figures.
2. Approve a corrected multi-seed high-fidelity seismic rerun to replace legacy Table 7/Fig. 12 and resolve the N_MCS provenance conflict.
3. Decide whether to retain the name "Ultra-Fast CVT" for the RP + MiniBatch implementation or rename it more literally.
4. Decide whether a streaming memory claim is needed; if yes, implement/profile a streaming input pipeline.
5. Review and merge PR #2, tag a release, connect Zenodo, mint the DOI, and update the Data Availability Statement.

## Primary retained source artifacts

- Manuscript source: `paper/main.tex`
- Saved 100-seed notebook: `revision/archive/FQ_Clustering_FinalBenchmark-2.ipynb` (SHA-256 `ee134b0ab67e51d6f7ad1e6f9e8100a198a008cc756983dba21e3e8abd50c37d`)
- Corrected seismic data: `revision/data/hq_all18_revision_metrics.csv`
- Quantizer-size data: `revision/data/seismic_quantizer_size_screening.csv`
- Scaling projection data: `revision/data/scaling_projection_R1e6.csv`
- Memory data: `revision/data/peak_memory_profile.csv`
- Archived timing subset: `revision/data/archived_100seed_timing_subset.csv`

## Submission blockers (do not hide these)

- Legacy Table 7/Fig. 12 predate the corrected AS97 branch.
- Exact Table 2 provenance and uncertainty are missing.
- New seismic extensions are one-seed screening results.
- Draft PR #2 is not merged and no DOI has been minted.
