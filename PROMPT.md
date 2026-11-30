# Project brief: Do travel advisories match real traveler risk? (layered EDA)

You are working inside a scaffolded repository. Fill in its stubs; do not restructure it.
Work phase by phase and show results before moving on.

## Goal (plain language)

Governments rate each country's travel risk with a single level. One level cannot separate
very different dangers: a country can score the same whether the real threat is a car
crash, violent crime, wrongful detention, or petty theft. This project tests how well each
government's rating tracks the evidence, where ratings disagree with the data and with each
other, and shows that "dangerous" is several different things one label hides.

## Objectives (what the finished project must deliver)

1. Collect Canada, US, and UK advisory ratings plus real risk measures for every country.
2. Measure whether the three governments agree with each other.
3. Separate serious risk (death, detention) from nuisance risk (theft, harassment) as two
   axes, and never blend them into one score.
4. Identify countries where a rating is higher or lower than the data supports.
5. Group countries by the KIND of danger they pose, not just the amount.
6. Compare what each advisory emphasizes (its text) against what actually harms travelers.
7. Compare how safe men and women report feeling in the same place.
8. Deliver an interactive dashboard showing a country's risk profile against the three ratings.

## The scaffold (already on disk; use it as-is)

- `config/config.yaml`: all source URLs, World Bank indicator codes, model and text params.
  Read config from here; do not hard-code paths or sources.
- `src/travel_risk/` is an installable package (`pip install -e .`):
  - `config.py` load_config() and resolve(path_key)
  - `data/crosswalk.py` to_iso3(): the canonical join key; log unmatched names
  - `data/ingest.py` fetch_advisories/outcomes/indicators/perception -> data/raw
  - `features/build.py` clean(), encode(), build_indices() (the two risk axes)
  - `text/zero_shot.py` tag_risk_factors(): zero-shot tagging of advisory text
  - `analysis/eda.py` profile(), univariate(), outliers(), correlation()
  - `analysis/agreement.py` pairwise_kappa(), fleiss()
  - `analysis/anomaly.py` isolation_forest(): unsupervised outlier cross-check
  - `analysis/clustering.py` choose_k(), cluster(): k-means archetypes
  - `models/train.py` build_models() (ordinal logit + XGBoost), cross_validate()
  - `models/tune.py` tune(): Optuna search for XGBoost
  - `models/evaluate.py` evaluate_ordinal(), compare()
  - `models/interpret.py` shap_importance(), divergence(), bias_report()
  - `viz/dashboard.py` Streamlit app
- `notebooks/` has one thin notebook per phase (see `notebooks/README.md`); keep logic in
  the package, not the notebooks. Write a short findings note per phase into `reports/findings`.
- `data/` and `outputs/` are gitignored; keep raw downloads cached with their vintage logged.

## Data sources (see config.yaml for URLs/codes)

Advisory labels: Canada JSON (numeric 0-3, cleanest), US RSS/XML (4 levels + risk tags),
UK gov.uk pages (textual; map to a common 0-3).
Counted serious-harm outcomes: US deaths of citizens abroad by cause (HTML table, rolling
3-year window, scrape and stitch); UK consular data by country (deaths, hospitalisations,
detentions; country-level from 2019; Oct-2023 category rebase; counts of 5 or fewer are
suppressed, so treat as censored not zero).
Objective predictors (already rate-normalized): homicide per 100k (World Bank
VC.IHR.PSRC.P5), road-traffic deaths per 100k (SH.STA.TRAF.P5), political stability
(WGI PV.EST).
Perceived-safety tier (survey/crowd-sourced, keep separate): Gallup Law and Order
(safe-walking, police confidence, theft/assault, and the men-vs-women gap), Numbeo
crime/safety (soft proxy).

## Constraints

- All countries with data (about 150 to 190), no curated subset.
- Join everything on ISO3; log unmatched names rather than dropping silently.
- Counted outcomes and perceived measures are different evidence types: standardize WITHIN
  each tier, never average ACROSS tiers into one number.
- No per-visit normalization. Use the per-100k rate indicators as the quantitative spine;
  treat raw consular counts as rank-based and caveated.
- Small n: use stratified k-fold cross-validation, keep tuning modest, and say plainly when
  a difference is within noise. Favor the interpretable model for headline claims.
- Reproducible: cache raw files, record source vintage. If a domain is blocked (US death
  table, Gallup PDFs, UK files are likely), stop and tell me; expect a manual drop in data/raw.

## Roadmap (12 phases; each produces a notebook plus a short findings note)

1. Ingest and harmonize: fetch all sources into data/raw; map to ISO3; coverage table.
2. Clean and encode: map the three advisory scales to a common 0-3; build one country-level
   table; encode region and income group; log-transform skewed rates; UK counts <=5 censored.
3. EDA: profiling, missingness, distributions, outliers (IQR/z-score), Spearman correlation,
   VIF. Purpose: understand and trust the data before modeling.
4. Issuer agreement: cross-tabs plus weighted Cohen's kappa (pairwise) and Fleiss kappa
   (3-way). Purpose: objective 2.
5. Risk indices: z-standardize within tier; build two axes (serious counted, perceived
   nuisance) as standardized means; use PCA only to check each axis is coherent. Purpose:
   objective 3.
6. Clustering: k-means on the risk dimensions; pick k via silhouette and elbow; name the
   archetypes; plot clusters on the two risk axes. Purpose: objective 5.
7. Text layer: zero-shot classification of advisory text into emphasized risk factors; tune
   the hypothesis template; compare text emphasis to the numeric profile. Purpose: objective 6.
8. Modeling: predict the ordinal advisory level from the indicators with ordinal logistic
   regression (interpretable) and XGBoost (flexible, SHAP, early stopping); stratified k-fold;
   class-weighted; modest Optuna tuning with trials persisted. Evaluate with quadratic
   weighted kappa, macro-F1, ordinal MAE, and the confusion matrix; compare the two families.
   Purpose: quantify what drives each rating.
9. Divergence: rank over-warned and under-warned countries from model residuals, with an
   Isolation Forest outlier cross-check and SHAP for drivers; short case studies. Purpose:
   objective 4.
10. Male/female gap: compare men vs women perceived safety (paired difference, Wilcoxon if
    non-normal); map the gap; relate it to ratings. Purpose: objective 7.
11. Advisory vs actual harm: for each country compare the cause-of-death MIX (road vs crime
    vs terrorism share, which needs no denominator) against what the advisory emphasizes.
    Purpose: the roads-vs-terrorism headline, done normalization-free.
12. Synthesis and dashboard: Streamlit app where a user picks a country and sees its two-axis
    risk profile against the three ratings, plus the divergence list and archetype map; write
    the findings summary.

## Methods (the whole toolkit, nothing beyond it)

Encoding/scaling, Spearman correlation, VIF; Cohen's and Fleiss kappa; standardized-mean
indices with PCA as a coherence check only; k-means with silhouette/elbow; zero-shot text
classification; ordinal logistic regression and XGBoost with stratified k-fold, class
weights, Optuna tuning, and early stopping; quadratic weighted kappa, macro-F1, ordinal MAE,
confusion matrix; Isolation Forest; SHAP and partial dependence; bias analysis by region,
income group, and the gender gap.

## Out of scope (considered and cut as bloat for this problem; do not add)

- CNNs, LSTMs, GANs, Diffusion models. No imagery, no sequential target, no generation. The
  only neural component is the zero-shot transformer for text.
- Random forest and SVM (XGBoost already covers the flexible-model role).
- Model ensembling and AutoML (n is too small for reliable gains).
- A binary target and Precision-Recall / ROC curves (the real target is the ordinal rating).
- t-SNE and UMAP (clusters are shown on the two risk axes).
- MLflow (Optuna already persists trials).
- Any deployment, serving, or drift-monitoring component (the dashboard is the deliverable).

## Deliverables

A cleaned country-level dataset, per-phase notebooks with findings notes, the two risk
indices, the archetype clustering, the issuer-agreement result, the divergence list of
over- and under-warned countries, the text-emphasis-vs-data comparison, the male/female
gap, and the interactive dashboard.

Begin with Phase 1, and show me the coverage table before going further.
