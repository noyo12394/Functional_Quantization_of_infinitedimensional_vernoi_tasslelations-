# Integration note for Sena

The revised manuscript contains the requested numerical audit, coefficient and reference corrections, new Pareto figures, screening extensions, scaling projection, memory profile, environment/provenance section, and consolidated appendix tables.

## Safe to merge directly

- Recalculated numerical claims in Conclusions and Practical Guidelines.
- Corrected and source-checked HAZUS-MH and Abrahamson-Silva equations, including the `a4 = -0.144` branch for `M > 6.4`.
- Completed the Ezugwu, Omohundro, and Shinozuka-Deodatis bibliography entries.
- Added the M1/M3 fidelity Pareto panels.
- Added the clearly labeled `R = 10^6` projection and its machine-readable fit data.
- Added the settings/provenance and method-hyperparameter appendix tables.

## Merge with the stated limitations

- The new seismic Pareto analysis and Table 7(b) are a corrected one-seed screening configuration, not a replacement high-fidelity study.
- Table 8(b) is also a one-seed common-configuration screen.
- Peak RSS was measured once per method. HT and HK used `R = 4,096`, the largest retained feasible resolution for those heavy methods; the results do not establish a streaming-memory advantage.
- The historical Table 2 machine, seed count, timing boundaries, raw runs, and standard deviations were not retained. A separate archived 100-seed subset is reported without attributing it to Table 2.
- Legacy Table 7(a) and Fig. 12 predate the corrected Abrahamson-Silva branch and require a corrected multi-seed rerun before final submission.
