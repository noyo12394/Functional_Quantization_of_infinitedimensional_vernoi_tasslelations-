# Seismic Hazard Application

Run `notebooks/02_seismic_hazard.ipynb` for a small visual demonstration or `python scripts/run_seismic.py --N 50 200` to generate new FQ-IDCVT quantizers for the Southern California spatially correlated $S_a$ application.

The implementation preserves the correction notes from Sena's email: `B_EPS_KM = 8.5`, correlation `exp(-3h/b)`, quantizer sizes `N = 50` and `N = 200`, and latitude/longitude axes for map plots.

This path does not reproduce the manuscript's Table 7 or full seismic figure set. It does not run alternative methods, a 50,000-sample Monte Carlo reference, or exceedance-error comparisons. Each command-line run writes `run_metadata.json` with its environment, thread state, configuration, and seeds.
