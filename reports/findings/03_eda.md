# Phase 3 findings: EDA

Population: the 209 places rated by all three issuers (201 World Bank economies). Tables:
`03_advisory_correlations.csv`, `03_outliers.csv`. Figures: `outputs/figures/03_*.png`.

## 1. Raw outcome counts measure traveler volume, not risk (most important)

| Count | Rank corr. with UK emergency travel docs (volume proxy) | Mean rank corr. with ratings |
|---|---|---|
| UK consular deaths | 0.92 | -0.16 |
| UK consular detentions | 0.92 | -0.13 |
| UK consular hospitalisations | 0.90 | -0.19 |
| UK consular crime victims | 0.90 | -0.11 |
| US deaths abroad, total | 0.56 | 0.06 |

The four UK counts also correlate 0.90-0.95 with each other: they behave as one "how many
Britons go there" factor. Ranking does not fix this, because ranks of a volume measure are
still volume. Spain and the US top every UK count; the counts are *negatively* related to
the ratings because travelers go to safe places. **Used as-is, raw counts would make the
serious-harm axis a tourism-volume axis.** The brief forbids per-visit normalization, so
the normalization-free option is **composition** (shares within a country), the same idea
as the US cause mix. Recommendation for Phase 5 below.

## 2. What the ratings track: political stability, not violent crime

Spearman correlation with each issuer's 0-3 level (CA / US / UK):

| Measure | rho | After controlling for |
|---|---|---|
| Political stability (WGI) | -0.74 / -0.70 / -0.71 | income: -0.64 / -0.58 / -0.59 |
| Income group | -0.51 / -0.49 / -0.52 | |
| Road deaths per 100k | 0.46 / 0.43 / 0.37 | income: 0.18 / 0.15 / 0.03 |
| Numbeo crime | 0.41 / 0.34 / 0.32 | income: 0.21 / 0.13 / 0.00 |
| Gallup Law and Order (higher = safer) | -0.36 / -0.35 / -0.26 | |
| Homicide per 100k | 0.17 / 0.21 / 0.22 | political stability: 0.07 / 0.14 / 0.16 |
| US deaths: terrorism/conflict share | 0.53 / 0.54 / 0.48 | |
| US deaths: homicide share | 0.30 / 0.39 / 0.39 | |
| US deaths: road share | 0.10 / 0.07 / 0.20 | |

- Political stability dominates and survives controlling for income. Road deaths and
  Numbeo crime mostly ride on income.
- **Homicide barely registers.** Once stability is held fixed, little is left. By region:
  Latin America and the Caribbean has median homicide 15.7 per 100k (10x East Asia or
  Europe) but median ratings 1/1/0. The Middle East and North Africa has median homicide
  1.2 but median ratings 2/2/1.
- In the US deaths data, the ratings follow the terrorism/conflict share of deaths, not
  the road share. This is the first sign of the roads-vs-terrorism headline (Phase 10).
- These are bivariate associations on ~150-200 countries, not causal effects.

## 2a. Addendum: objective conflict deaths (UCDP GED, added after the first EDA pass)

The WGI political stability index is a composite of expert and commercial risk ratings,
the same kind of judgment an advisory is, so its strong link to the ratings could be
partly circular. UCDP GED 26.1 (every organized-violence event worldwide with its
location, 2021-2025 mean deaths per 100k) gives an objective counted check:

| Measure (per 100k) | rho with CA / US / UK level |
|---|---|
| All organized violence | 0.67 / 0.63 / 0.74 |
| State-based conflict | 0.61 / 0.62 / 0.74 |
| One-sided violence against civilians | 0.57 / 0.52 / 0.62 |
| Non-state conflict (cartels, militias) | 0.48 / 0.46 / 0.53 |

Holding one fixed and asking what the other adds:

| | CA | US | UK |
|---|---|---|---|
| Political stability, holding conflict deaths fixed | -0.49 | -0.44 | -0.35 |
| Conflict deaths, holding political stability fixed | 0.23 | 0.21 | 0.41 |

- **Ratings do track real violence**, not just other people's risk ratings: conflict
  deaths alone correlate 0.63-0.74.
- **Canada and the US also price in instability that has not (yet) produced deaths**:
  the WGI index keeps most of its weight after controlling for conflict. The UK leans more
  on realized conflict, consistent with its region-by-region warnings.
- Conflict rates are zero for 54% of rated countries and extreme at the top (Palestine
  232, Ukraine 184, Ethiopia 45 per 100k), so they are log1p-transformed and
  zero-inflated. VIF with conflict added stays <= 2.2.
- **Mexico is the standout**: 8.7 non-state (cartel) conflict deaths per 100k, the
  highest non-state rate in the world (z = 8.3), rated 1/1/1. A Phase 9 candidate for
  under-warning.
- GED files Gaza and West Bank events under Israel; they are reassigned to Palestine by
  first-level region (61,633 + 1,037 deaths, 2021-2025), matching how the advisories split
  them.

## 3. The perceived tier is coherent and tracks crime more than the ratings do

Gallup and Numbeo agree (rho -0.76), and both track homicide more closely (-0.68, 0.71)
than any advisory does (0.17-0.22). Gallup also tracks road deaths (-0.64). The perceived
axis in Phase 5 should be internally consistent.

## 4. Missingness is not random

Mean advisory level (average of the three issuers) for places with vs without each measure:

| Measure | Have | Missing | Mann-Whitney p |
|---|---|---|---|
| Road deaths | 0.85 (n=185) | 0.17 (n=24) | <0.001 |
| UK consular | 0.86 (174) | 0.32 (35) | <0.001 |
| Gallup | 0.83 (144) | 0.64 (65) | 0.004 |
| Numbeo | 0.84 (141) | 0.62 (68) | 0.015 |
| Political stability | 0.79 (201) | 0.17 (8) | 0.013 |
| Homicide | 0.72 (159) | 0.93 (50) | 0.33 |

Most gaps are small, safe places (micro-states, territories), so complete-case analyses
lean slightly riskier than the full rated set. Homicide is the exception and leans the
other way (the stale-value cutoff from Phase 2), though not significantly. Phase 8 should
report n and which countries drop for each model.

## 5. Distributions and outliers

- Homicide is heavily skewed (2.96) and handled by log1p (0.89). Road deaths (0.75),
  political stability (-0.58) and both perceived measures are close to symmetric.
- **Terrorism/conflict share is zero for 40% of countries** (skew 4.4), so IQR flags 26
  countries by construction. Those flags are not meaningful, and Phase 10 should treat the
  share as zero-inflated.
- Real outliers to keep and explain, not delete:
  - Dominican Republic road deaths 64.6 per 100k (z = 4.4; the WHO estimate is genuinely
    extreme).
  - Turks and Caicos (76) and St Kitts and Nevis (64) homicide. These are tiny populations
    (~50k), so a few killings swing the rate; treat as volatile.
  - Every raw-count outlier is a high-volume destination (Spain, US), which is finding 1.
- Phase 9's Isolation Forest is the multivariate follow-up.

## 6. Multicollinearity is not a problem

VIF on the objective spine (homicide log, road deaths, political stability, income):
1.2-2.3, n=150. Adding Gallup and Numbeo: max 3.0, n=111. All well under 5; the ordinal
logit can use these predictors together.

## 7. A preview of Phase 4

Canada and the US rank countries almost identically (rho 0.86); the UK is the odd one out
(0.62-0.64), consistent with its compressed scale from Phase 2.

## Decision for Phase 5 (made 2026-11-30)

- **Raw counts are never used as risk**, ranked or not. They stay in the table only to
  document the exposure problem.
- **UK composition shares** (each of deaths, detentions, hospitalisations and crime victims
  as a share of the four, for countries with >= 20 pooled cases; n=133 rated, 117 in the
  core) are added. They barely relate to the ratings (|rho| <= 0.24), because they describe
  *what kind* of trouble Britons get into, not *how much*. They therefore belong with the
  US cause mix as "kind of danger" features (Phase 6 clustering, Phase 10), **not on the
  level axis**.
- **The serious counted axis is the per-100k spine**, as the brief intends: homicide, road
  deaths, and UCDP organized-violence deaths, all counted deaths over resident population.
  WGI political stability is an expert rating, not a count; it stays a model predictor but
  is not a component of the counted axis.

## Rerun, December 2026 (new indicators from Phase 2)

Notebook re-executed on the rerun features. Population and the count, perception and
cause-mix results (sections 1, 3 and 7, and the UK/US rows of section 2) are unchanged:
those inputs did not change.

**Correlations with the levels (CA / US / UK), old -> new:**

| Measure | Old | New |
|---|---|---|
| Conflict deaths, all (recency-weighted) | 0.67 / 0.63 / 0.74 | **0.73 / 0.70 / 0.70** |
| State-based conflict | 0.61 / 0.62 / 0.74 | 0.67 / 0.67 / 0.74 |
| One-sided violence | 0.57 / 0.52 / 0.62 | 0.62 / 0.58 / 0.62 |
| Non-state conflict | 0.48 / 0.46 / 0.53 | 0.55 / 0.52 / 0.52 |
| Murder rate (n 159 -> 193) | 0.17 / 0.22 / 0.22 | 0.24 / 0.25 / 0.22 |
| Murder rate, holding stability fixed | 0.07 / 0.14 / 0.16 | 0.11 / 0.12 / 0.10 |
| Road deaths (WHO 2023) | 0.46 / 0.43 / 0.37 | 0.47 / 0.40 / 0.36 |
| Road deaths, holding income fixed | 0.18 / 0.15 / 0.03 | 0.21 / 0.13 / 0.05 |
| Political stability | -0.74 / -0.70 / -0.71 | unchanged |

**Revision to section 2a: stability vs conflict.** With current conflict data, realized
violence carries as much independent weight as political stability:

| | CA | US | UK |
|---|---|---|---|
| Political stability, holding conflict fixed | -0.49 -> **-0.44** | -0.44 -> **-0.37** | -0.35 -> **-0.40** |
| Conflict deaths, holding stability fixed | 0.23 -> **0.39** | 0.21 -> **0.37** | 0.41 -> **0.36** |

The earlier reading, that Canada and the US price in instability that has not yet
produced deaths, was partly an artifact of the 2021-2025 average. That average diluted
recent wars (Iran, Lebanon, Sudan) and kept ended ones alive (Afghanistan, Ethiopia).
The UK now sits with the other two.

**Section 4, missingness: the homicide bias has reversed.** Places without a murder rate
now average level 0.08 (n=16, small territories) against 0.82 for places with one
(Mann-Whitney p < 0.001). Before the WHO fill they were riskier than average (0.93, n=50,
mostly conflict zones with no recent UNODC figure). The new natural-hazard measure is
missing for 21 places, also safe ones (0.19).

**Section 5, distributions and outliers:**
- Conflict (weighted): zero for 47% of places, skew 8.9. Top: Ukraine 217, Palestine
  186, Sudan 57, Lebanon 52, Somalia 18.
- Mexico: non-state 4.4 per 100k (was 8.7), still the world's highest (z = 8.2).
- Road deaths: the Dominican Republic is no longer an outlier (30.8). The top is now
  North Korea 54, Haiti 42, Ghana 37, Nepal 36, Micronesia 36 (max z = 4.6). Skew rises
  from 0.75 to 1.29.
- **log1p now gives road deaths a skew of -0.26** (it over-corrected the old data to
  -0.95, which is why road deaths were left raw). Proposed for Phase 5: transform road
  deaths like homicide and conflict.
- Homicide: skew 3.26, 0.79 after log1p. The top is unchanged (Turks and Caicos 76, St
  Kitts and Nevis 64, St Vincent 51, Jamaica 49).

**Section 6, multicollinearity.** VIF stays at or below 2.44 (n=184) with conflict added.

**Section 3, perception.** Gallup and Numbeo still agree (-0.76) and track homicide
(-0.71 / 0.70). Gallup tracks road deaths less closely with the WHO 2023 data (-0.53, was
-0.64).
