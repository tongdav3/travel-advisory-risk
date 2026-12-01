# Phase 8 findings: what drives each rating (modeling)

Outputs: `data/processed/model_oof.csv` (out-of-fold probabilities, predicted and expected
level per issuer, model and place: the Phase 9 input); tables `08_*.csv` (Optuna trials
persisted in `08_optuna_trials.csv`); figure `08_drivers.png`.

## Design

- **Target:** each issuer's own level, one model per issuer, on the 209 places all three
  rate. Canada 84/88/15/22 and US 79/80/26/24 across levels 0-3. The UK has 140/56/2/11,
  so its levels 2 and 3 are merged (13), because 2 places cannot fill 5 stratified folds.
- **Features:** homicide (log), road deaths, conflict deaths (log) per 100k, WGI
  political stability, and the Phase 5 perceived index (one column for the perceived
  tier, never averaged with counted outcomes). Missing values are kept: homicide is
  missing for 50 places, perceived for 46, road for 24, conflict and stability for 8.
- **Models:**
  - Ordinal logit (proportional odds): class-weighted, mild ridge (l2 = 1 on standardized
    features), median imputation with missing indicators fitted inside each fold.
  - XGBoost (multiclass): native missing values, class-weighted, number of rounds by early
    stopping in a 3-fold CV inside the training fold.
  - Baselines: the majority level, and a logit on the two Phase 5 indices.
- **Validation:** stratified 5-fold x 5 repeats, identical folds for every model.
  Differences use the corrected resampled t-test (Nadeau-Bengio), which widens the CI for
  overlapping training sets. Optuna (TPE, 50 trials) is nested: tuned inside each outer
  training fold on inner 3-fold log loss, scored on the outer fold (repeat 0).

## Cross-validated performance (mean over 25 folds)

| Model | Canada QWK | US QWK | UK QWK | Canada MAE | US MAE | UK MAE |
|---|---|---|---|---|---|---|
| Majority level | 0.00 | 0.00 | 0.00 | 0.68 | 0.79 | 0.39 |
| Logit, two Phase 5 indices | 0.59 | 0.59 | 0.46 | 0.62 | 0.63 | 0.43 |
| Logit, harm only (no political stability) | 0.64 | 0.63 | 0.54 | 0.54 | 0.56 | 0.34 |
| **Logit, political stability only** | **0.72** | **0.70** | **0.68** | 0.46 | 0.52 | 0.26 |
| **Ordinal logit (all five)** | **0.72** | **0.70** | 0.64 | 0.45 | 0.49 | 0.28 |
| XGBoost (all five) | 0.73 | 0.73 | 0.65 | 0.37 | 0.41 | 0.22 |
| XGBoost, tuned (5 folds) | 0.72 | 0.74 | 0.66 | 0.41 | 0.40 | 0.23 |
| + income and region (logit / XGBoost) | 0.72 / 0.73 | 0.73 / 0.75 | 0.58 / 0.65 | | | |

Fold SDs are 0.06-0.12 QWK. Macro-F1 follows the same pattern (0.53-0.62 for the main
models): `08_cv_summary.csv`.

Paired comparisons (`08_model_compare.csv`, 95% CI of the QWK difference):

- **All five features vs the two indices:** +0.12 to +0.19, CI excludes zero for every
  issuer. Splitting the components and adding political stability helps.
- **All five vs harm only:** +0.08 (Canada) and +0.07 (US), CI excludes zero; UK +0.10,
  CI [-0.02, 0.22].
- **All five vs political stability alone:** -0.00, +0.00, -0.04, all within noise. **The
  other four features add nothing out of sample.**
- **XGBoost vs ordinal logit:** +0.01 to +0.03 QWK and -0.06 to -0.08 MAE, all within
  noise. Following the small-n rule, **the ordinal logit is the headline model.**
- **Adding income and region:** within noise for both families (-0.07 to +0.03).
- **Optuna tuning vs XGBoost defaults:** within noise (-0.01 to +0.02). Tuning bought
  nothing at this n.

## What drives each rating

Drop-one-feature ablation (`08_ablation.csv`, change in CV QWK when a feature and its
missing indicator are removed from the ordinal logit):

| Dropped | Canada | US | UK |
|---|---|---|---|
| political stability | **-0.08** | **-0.07** | -0.10 (CI touches 0) |
| homicide, road deaths, conflict, perceived | -0.003 to 0.001 | -0.006 to 0.006 | 0.002 to 0.027 |

Coefficients (`08_drivers.csv`, per SD, stratified-bootstrap 95% CI, all 209 places):

| Feature | Canada | US | UK |
|---|---|---|---|
| political stability (+ = more stable) | **-1.82** [-2.79, -1.34] | **-1.47** [-2.04, -1.07] | **-1.69** [-2.76, -1.16] |
| conflict deaths | 0.24 [-0.29, 1.23] | **0.76** [0.18, 1.74] | 0.11 [-0.37, 0.63] |
| homicide | 0.17 [-0.36, 0.64] | 0.33 [-0.04, 0.78] | 0.43 [-0.12, 1.06] |
| road deaths | 0.34 [-0.20, 0.79] | 0.33 [-0.07, 0.74] | -0.16 [-0.71, 0.38] |
| perceived danger | -0.43 [-1.05, 0.11] | -0.45 [-0.96, 0.01] | -0.43 [-1.14, 0.18] |

XGBoost's mean |SHAP| ranks the same way for all three issuers: political stability
first, conflict second, perceived third, then homicide and road deaths.

**Headline: one expert governance rating predicts the advisories as well as the whole
measured-risk profile.** Political stability alone reaches QWK 0.68-0.72. Homicide, road
deaths and perceived danger have no independent effect once it is known, and only the US
puts separate weight on conflict deaths. A one-SD drop in stability multiplies the odds of
a higher level by about 4.3-6.2 (exp 1.47-1.82). This matches Phases 3 and 6: the ratings
track political risk and war, and are close to blind to the dangers that most often harm
travelers (roads, violent crime).

Perceived danger is positively correlated with every rating on its own (rho 0.29-0.43),
but its coefficient turns **negative** once stability and homicide are held fixed (CIs
span or touch zero). Places that feel unsafe to their own residents but are politically
stable (much of Latin America and southern Africa) are, if anything, rated lower than
their stability would predict. Phase 9 tests this at the country level.

Caveat (Phase 3): the WGI index aggregates expert and commercial risk ratings, the same
kind of judgment an advisory is, and it explicitly includes "violence/terrorism". Part of
its predictive power may be shared judgment rather than an independent cause. Conflict
deaths are the counted check; they carry less weight, and except for the US their
coefficient is within noise once stability is in the model.

## Where the models miss (`08_confusion.csv`, out-of-fold)

- **Level 2 is the hard class:** Canada's logit gets 5 of 15 right and XGBoost 1 of 15.
  The US logit gets 10 of 26. Level-2 places are confused in both directions, as expected
  for a "reconsider some travel"-type middle level that mixes regional and national risk.
- The logit's class weighting makes it predict level 2 more often (Canada 25 level-1
  places predicted 2). XGBoost is more conservative, hence its lower MAE.
- The UK merged 2-3 class: logit 8 of 13, XGBoost 4 of 13.

## Caveats

- n = 209 and the fold SDs (0.06-0.12 QWK) are larger than every model-vs-model gap except
  the baselines. Only the "political stability carries the signal" result and the
  "components beat indices" result clear the noise.
- Missing-indicator coefficients reflect who lacks data (small territories, conflict
  zones), not risk. The UK's "road deaths missing" (-0.81) marks small territories rated
  low.
- The proportional-odds assumption was not tested formally. XGBoost, which does not
  assume it, does no better, so any violation costs little here.

## Addendum (2026-12-01): voice and accountability and nearby conflict

Added after Phase 9 (see `09_divergence.md`, "Why the gaps exist"). Spec "ordinal logit +
VA + nearby conflict" is the five features plus WGI voice and accountability and
conflict deaths in other countries within 1,000 km.

- **CV performance:** QWK 0.75 / 0.72 / 0.68 (Canada / US / UK), against 0.72 / 0.70 /
  0.64 without them. The gains are +0.02 to +0.04, all within noise.
- **Coefficients** (`08_drivers_extended.csv`, per SD, bootstrap 95% CI):

| Feature | Canada | US | UK |
|---|---|---|---|
| voice and accountability (+ = freer) | **-1.53** [-2.35, -1.04] | **-1.36** [-1.92, -0.85] | **-2.05** [-2.78, -1.06] |
| political stability | **-1.26** [-2.30, -0.59] | **-0.84** [-1.50, -0.25] | **-0.91** [-2.25, -0.33] |
| conflict deaths | 0.38 [-0.24, 1.68] | **0.87** [0.27, 1.93] | 0.21 [-0.33, 0.69] |
| nearby conflict | -0.12 [-0.66, 0.42] | 0.00 [-0.36, 0.51] | 0.34 [-0.19, 1.29] |
| perceived danger | -0.12 [-0.69, 0.50] | -0.09 [-0.58, 0.47] | -0.18 [-0.71, 0.50] |

- **Voice and accountability carries as much weight as political stability**, and for the
  UK more. The two share most of their signal (rho 0.72), which is why prediction barely
  improves: together they are "how authoritarian and unstable is the state", and that,
  not measured harm, is what the ratings track.
- **Nearby conflict adds nothing.**
- **Perceived danger's negative coefficient disappears** (from about -0.43 to about
  -0.1, within noise). It was partly a democracy effect: high-crime Latin American
  democracies are rated low.


## Rerun, December 2026

Notebook re-executed on the rerun features: calibrated WHO homicide (missing for 16 places
instead of 50), WHO 2023 road deaths (now log1p), and recency-weighted conflict. Same
folds, models and tests.

**CV performance (QWK, Canada / US / UK), old -> new:**

| Model | Old | New |
|---|---|---|
| Logit, two indices | 0.58 / 0.59 / 0.46 | 0.54 / 0.57 / 0.42 |
| Logit, harm only | 0.64 / 0.63 / 0.54 | 0.64 / 0.62 / 0.51 |
| Logit, political stability only | 0.72 / 0.70 / 0.68 | 0.72 / 0.70 / 0.68 |
| **Ordinal logit (all five)** | 0.72 / 0.70 / 0.64 | 0.72 / 0.70 / 0.63 |
| **XGBoost (all five)** | 0.73 / 0.73 / 0.65 | **0.80 / 0.78 / 0.70** |
| XGBoost, tuned | 0.72 / 0.74 / 0.66 | 0.78 / 0.78 / 0.66 |
| Logit + VA + nearby conflict | 0.75 / 0.72 / 0.68 | 0.76 / 0.72 / 0.65 |

**Paired comparisons** (corrected t-test, 95% CI):
- **XGBoost vs ordinal logit is no longer within noise for Canada and the US:**
  +0.078 [0.008, 0.147] and +0.080 [0.025, 0.135]. UK +0.072 [-0.027, 0.170].
- All five vs political stability alone: still within noise (-0.002, +0.004, -0.052).
- All five vs harm only: +0.08 to +0.11; all five vs the two indices: +0.14 to +0.20.
  Both CIs exclude zero.
- Income and region, and Optuna tuning: still within noise.

**Where XGBoost's gain comes from** (XGBoost CV QWK by feature set):

| Feature set | Canada | US | UK |
|---|---|---|---|
| All five | 0.80 | 0.78 | 0.70 |
| All but conflict deaths | 0.73 | 0.70 | 0.63 |
| Stability + conflict deaths | 0.75 | 0.71 | 0.68 |
| Stability only | 0.67 | 0.65 | 0.61 |

- With recency-weighted conflict, **conflict deaths add 0.06-0.08 QWK to the trees and
  nothing to the logit**: logit ablation -0.012 / -0.006 / +0.003. XGBoost's mean |SHAP|
  now ranks conflict first for all three issuers (it was second, after stability).
- Simple terms in the logit did not recover the gain (all within +/-0.01): a war
  threshold (conflict >= 0.1 or >= 1 per 100k), stability squared, stability x conflict,
  and conflict x every other feature.
- The effect is non-linear and spread across interactions, which trees capture and a
  proportional-odds logit does not. With n = 209 the search was stopped there, rather
  than tuning the logit's functional form to the test folds.

**Coefficients** (ordinal logit, per SD, bootstrap 95% CI):

| Feature | Canada | US | UK |
|---|---|---|---|
| political stability | **-1.75** [-2.67, -1.25] | **-1.38** [-1.98, -0.96] | **-1.43** [-2.44, -0.94] |
| conflict deaths | 0.37 [-0.14, 1.44] | **0.91** [0.44, 1.76] | 0.19 [-0.15, 0.78] |
| homicide | 0.08 [-0.48, 0.59] | 0.19 [-0.18, 0.59] | 0.35 [-0.22, 0.99] |
| road deaths (log) | 0.33 [-0.35, 1.01] | 0.33 [-0.14, 0.82] | 0.45 [-0.42, 1.46] |
| perceived danger | -0.35 [-0.85, 0.16] | -0.33 [-0.77, 0.04] | -0.47 [-1.06, 0.05] |

Extended model, with voice and accountability (VA):
- VA: -1.54 / -1.33 / -2.10.
- Political stability: -1.14 / -0.72 / -0.53.
- Conflict: 0.58 / **1.08** / 0.32.
- **UK homicide is now distinct from zero: 0.73 [0.08, 1.32]** (borderline before).

**Revised headline:**
- **Political stability is still the single best predictor.** On its own it matches the
  full linear model, and dropping it costs -0.08 to -0.11 QWK.
- **Conflict deaths now matter clearly for prediction, but non-linearly.** A flexible
  model using current conflict data predicts the ratings better than political stability
  alone: CA 0.80 vs 0.72, US 0.78 vs 0.70. The earlier "the other features add nothing"
  holds only for the linear model.
- Homicide, road deaths and perceived danger still carry no independent weight (UK
  homicide is the one exception, in the extended model).
- With the old five-year conflict average, the trees could not use the conflict signal.
  Measured currently, the governments' warnings follow war more than the original
  analysis showed.

**Decision for Phase 9 (pending).** The interpretable-model rule ("favour it when
differences are within noise") no longer covers Canada and the US. Phase 9 options:
- (a) keep the logit for expected levels, with XGBoost as the model-dependence check;
- (b) use XGBoost for expected levels, with the logit for explanation and as the check.

Ensembling the two is out of scope (CLAUDE.md).
