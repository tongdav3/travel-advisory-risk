# Notebooks

One notebook per phase, each kept thin: it calls functions in `travel_risk` and records
findings. Keep the logic in `src/travel_risk/`, not in the notebooks.

| Notebook | Phase | Covers |
|---|---|---|
| 01_ingest.ipynb | 1 | pull sources, harmonize to ISO3, coverage table |
| 02_clean_encode.ipynb | 2 | common 0-3 scale, feature matrix, UK censoring |
| 03_eda.ipynb | 3 | profiling, distributions, outliers, correlation, VIF |
| 04_agreement.ipynb | 4 | issuer agreement (Cohen's / Fleiss kappa) |
| 05_indices.ipynb | 5 | two standardized risk axes, PCA coherence check |
| 06_clustering.ipynb | 6 | k-means archetypes, plotted on the risk axes |
| 07_text.ipynb | 7 | zero-shot risk-factor tagging |
| 08_modeling.ipynb | 8 | ordinal logit + XGBoost, CV, tuning, SHAP |
| 09_divergence.ipynb | 9 | residual over/under-warning + Isolation Forest check |
| 10_advisory_vs_harm.ipynb | 10 | advisory emphasis vs cause-of-death mix |
| 11_synthesis.ipynb | 11 | findings + dashboard build |
| 12_extensions.ipynb | 12-14 | data reliability, how the three governments differ, tourism check |
