# CLAUDE.md

Persistent context for the travel-advisory-risk project. Read this and the README first;
the full plan is in PROMPT.md.

## What this is

A layered EDA testing whether Canada / US / UK travel advisories match the real risk
travelers face, across all countries with data. "Danger" is treated as two separate axes,
serious counted harm and perceived nuisance, never blended into one score.

## Objectives

1. Collect Canada/US/UK advisory ratings plus real risk measures for every country.
2. Measure whether the three governments agree.
3. Keep serious risk (death, detention) and nuisance risk (theft, harassment) as two axes.
4. Find countries rated higher or lower than the data supports.
5. Group countries by the kind of danger, not just the amount.
6. Compare what each advisory emphasizes (text) vs what actually harms travelers.
7. Deliver an interactive dashboard of each country's profile vs the three ratings.

Dropped 2026-11-30: comparing how safe men and women feel (no sex-disaggregated data available).

## Hard rules

- Join everything on ISO3; log unmatched names, never drop silently.
- Counted outcomes and perceived measures are standardized within their own tier, never
  averaged across tiers.
- No per-visit normalization; use per-100k rate indicators as the spine. Raw consular and
  death counts measure traveler volume (Phase 3), so never use them as risk, ranked or
  not; use only within-country composition (cause-of-death and case-type shares).
- Small n (~150-190): stratified k-fold CV, modest tuning, flag differences within noise,
  favor the interpretable model.
- Cache raw downloads and record source vintage. If a domain is blocked, stop and ask;
  expect a manual drop in data/raw.

## Out of scope (considered and cut; do not add)

CNN/LSTM/GAN/Diffusion; random forest; SVM; ensembling; AutoML; a binary target with
PR/ROC curves; t-SNE/UMAP; MLflow; any deployment/serving/drift-monitoring. The only
neural component is the zero-shot transformer for text.

## Where things live

config/config.yaml = sources, indicator codes, params. Phase-to-notebook map in
notebooks/README.md. Full plan in PROMPT.md. Keep logic in src/travel_risk/, not notebooks.
