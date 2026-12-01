# Travel Advisory Risk

Do government travel advisories match the dangers travelers actually face? This is a
layered exploratory data analysis comparing the travel-advisory ratings of Canada, the
US, and the UK against measured and perceived risk indicators for every country with
available data.

## Goal

Governments rate each country's risk with a single level. One level cannot separate very
different dangers: a country can score the same whether the real threat is a car crash,
violent crime, wrongful detention, or petty theft. This project tests how well each
government's rating tracks the evidence, where the ratings disagree with the data and
with each other, and shows that "dangerous" is several different things a single label
hides.

## Objectives

1. Collect the Canada, US, and UK advisory ratings plus real risk measures for every country.
2. Measure whether the three governments agree with each other.
3. Separate serious risk (death, detention) from nuisance risk (theft, harassment) as two axes, never one blended score.
4. Identify countries where a rating is higher or lower than the data supports.
5. Group countries by the kind of danger they pose, not just the amount.
6. Compare what each advisory emphasizes against what actually harms travelers.
7. Deliver an interactive tool that shows a country's risk profile against the three ratings.

Dropped 2026-11-30: comparing how safe men and women feel (no sex-disaggregated data available).

**Public site:** https://tongdav3.github.io/travel-advisory-risk/ (static explorer built by
`python -m travel_risk.viz.site` into `docs/`, served by GitHub Pages).

## Findings (full summary: `reports/findings/11_synthesis.md`)

- **The ratings track political risk and war, not the dangers that most often harm
  travelers.** WGI political stability alone predicts each issuer's level as well as the
  whole measured-risk profile (quadratic weighted kappa 0.68-0.72). Homicide, road deaths
  and perceived danger add nothing once it is known.
- **Roads and drowning are the blind spot.** They are 70% of the fatal US deaths abroad in
  the five categories compared, but get 4-27% of the advisory text. Terrorism and
  conflict, 7% of those deaths, get 21-50%.
- **The ratings price the kind of risk, not who bears it.** Local homicide does reach
  travelers, yet ratings ignore traveler-side violent crime and respond to terrorism,
  conflict and detention risk.
- **Canada and the US agree closely (kappa 0.89); the UK is more lenient (0.56-0.64).**
- **Rated above measured harm:** Belarus, North Korea, Russia, Cuba, Iran, Libya, and the
  Gulf (Canada/US). **Below:** Viet Nam, Mexico, Mozambique, Mongolia, Zambia, Ethiopia.

## Data sources

Advisory labels (comparison target):
- Canada: Global Affairs JSON, numeric `advisory-state` 0 to 3 (cleanest source).
- US: State Department, 4 levels plus risk-factor tags (crime, terrorism, kidnapping).
- UK: FCDO per-country advice, textual levels mapped to a common 0 to 3 scale.

Serious-harm counted outcomes:
- US deaths of citizens abroad by non-natural cause (the web page shows a rolling 3-year
  window and blocks scripts; the full Oct 2002 - Jun 2023 archive is a manual drop).
- UK consular data by country (deaths, hospitalisations, detentions). Note: categories
  were re-based in Oct 2023 and counts of 1-4 are suppressed as `<5` (treated as censored).

Objective predictors (already rate-normalized):
- Homicide per 100k (World Bank VC.IHR.PSRC.P5, UNODC).
- Road-traffic death rate per 100k (World Bank SH.STA.TRAF.P5, WHO).
- Political Stability and Absence of Violence/Terrorism (World Bank WGI, GOV_WGI_PV.EST).
  An expert-rating composite, not a count; checked against the next item.
- Organized-violence deaths per 100k (UCDP GED: state-based, non-state, and one-sided
  violence against civilians; World Bank population as the denominator).

Perceived-safety tier (survey / crowd-sourced, kept epistemically separate):
- Gallup Law and Order Index (composite of safe-walking, police confidence, theft, assault).
- Numbeo Crime Index (crowd-sourced perception, treated as a soft proxy; its Safety Index
  is exactly 100 minus the Crime Index, so only one is used).

Exact source URLs and indicator codes live in `config/config.yaml`.

## Project structure

```
travel-advisory-risk/
  config/config.yaml        central config: source URLs, indicator codes, params
  data/{raw,interim,processed}   data lives here (gitignored; some sources are licensed)
  notebooks/                thin per-phase notebooks that call src functions
  outputs/{figures,models}  generated artifacts (gitignored)
  reports/findings/         short written note per phase
  src/travel_risk/
    config.py               load config and resolve paths
    data/                   crosswalk (ISO3) + ingestion
    features/               clean, encode, build the two risk indices
    text/                   zero-shot tagging of advisory text
    analysis/               eda, issuer agreement, clustering, anomaly cross-check,
                            harm mix (cause-of-death mix vs advisory text)
    models/                 train, tune, evaluate, interpret (divergence, bias)
    viz/                    dashboard data, charts, Streamlit app
  tests/                    minimal sanity tests
```

## Setup

```
python -m pip install -U pip
pip install -e .
```

Run the pipeline phase by phase (see `notebooks/README.md`), for example:

```
python -m travel_risk.data.ingest        # Phase 1
python -m travel_risk.features.build      # Phases 2, 5
python -m travel_risk.text.zero_shot      # Phase 7 (hours on CPU, resumable cache)
python -m travel_risk.models.train        # Phase 8
python -c "from travel_risk.viz import data; data.build()"   # Phase 11 dashboard data
streamlit run src/travel_risk/viz/dashboard.py              # Phase 11 dashboard
```

The dashboard: pick any of the 209 rated places to see its three ratings, its place on
the two risk axes, its measured profile, the level the evidence supports, and how
Americans died there against what each advisory writes about. Plus a divergence map and
list, and the archetype map. It follows the viewer's light or dark theme.

Some sources (US death table, Gallup PDFs, UK files) may need a manual download into
`data/raw/` if the environment blocks the domain.

## Methods

Encoding and scaling, Spearman correlation and VIF, inter-rater agreement (Cohen's and
Fleiss kappa), two standardized risk indices (PCA used only to check each axis is
coherent), k-means clustering, zero-shot classification of advisory text, ordinal
logistic regression as the interpretable model and XGBoost with SHAP as a flexible check
(stratified k-fold CV, Optuna tuning, early stopping for XGBoost), Isolation Forest for
an unsupervised outlier cross-check, and ordinal evaluation (quadratic weighted kappa,
macro-F1, ordinal MAE, confusion matrix).

## Out of scope (deliberately excluded)

No CNNs, LSTMs, GANs, or Diffusion models (no imagery, no sequential target, no
generation); the only neural component is the zero-shot transformer for text. Also
excluded as unnecessary for a roughly 150-country cross-sectional study: random forest
and SVM (XGBoost covers the flexible-model role), model ensembling and AutoML (n is too
small for reliable gains), a binary target with PR/ROC curves (the real target is the
ordinal rating), t-SNE and UMAP (clusters are shown on the two risk axes), MLflow (Optuna
already tracks trials), and any deployment, serving, or drift-monitoring component (the
dashboard is the deliverable).

## Caveats

Counted outcomes and perceived measures are different kinds of evidence and are
standardized within their own tier, never averaged together. There is no per-visit
normalization. Raw consular and death counts mostly measure how many travelers go
somewhere (Phase 3), so they are never used as risk; only within-country composition
(cause-of-death and case-type shares) is used. Perceived-safety data carries known
bias, since feeling safe correlates partly with social order rather than a traveler's
actual risk.

## License

MIT. See `LICENSE`.
