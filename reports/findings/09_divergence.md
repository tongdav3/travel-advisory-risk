# Phase 9 findings: rated above or below what the data supports (objective 4)

Outputs: `data/processed/divergence.csv` (every issuer x place: both lenses, XGBoost
check, label); tables `09_*.csv`; figure `09_divergence.png`.

## Design

- **Expected level** = out-of-fold expected level (sum of level x probability) from an
  ordinal logit, averaged over the Phase 8 5x5 CV. The logits here are **unweighted**:
  Phase 8's class weights shift expected levels up (mean residual -0.2 to -0.3), while
  unweighted fits are calibrated (mean residual 0.01 or less).
- **Two lenses** (Phase 5 asked that political risk not be called over-warning):
  - **harm:** homicide, road deaths, conflict deaths (per 100k) and perceived danger.
    What measured danger supports; this is objective 4.
  - **full:** plus WGI political stability.
  - A place above the harm lens but in line with the full lens rests on political risk
    outside the measured axes.
- **Flag:** the harm model gives less than 10% probability to a level at least as high
  ("above harm") or at least as low ("below harm") as the actual one. The full lens then
  splits each flag into "and stability" or "in line with stability". This tail rule is
  scale-free, so it works on the UK's merged 0-2 scale.
- **Checks:**
  - XGBoost residuals for model dependence. A linear logit extrapolates extreme values,
    trees do not. `xgb_agrees` = same sign and at least half the size.
  - An Isolation Forest on the five standardized features flags extreme profiles (top
    10%; missing values set to typical).
  - Linear SHAP (coefficient x standardized value) gives the drivers of each expected
    level.
- **16 places** (territories, Antarctica, Taiwan, Tuvalu, Nauru) miss 3 or more of the 5
  features. They are labelled "insufficient evidence" and left out of the rankings.

Logit and XGBoost residuals agree closely (Spearman 0.86-0.92 per issuer and lens,
`09_model_agreement.csv`). The ranking is mostly a property of the data. The exceptions
are a few extreme profiles, covered below.

## Flags (`09_flags.csv`; of about 193 places with evidence per issuer)

| | Canada | US | UK |
|---|---|---|---|
| Above harm and stability | 6 | 7 | 4 |
| Above harm, in line with stability | 2 | 5 | 1 |
| Below harm and stability | 2 | 1 | 0 |
| Below harm, in line with stability | 1 | 1 | 2 |

**Above-harm flags outnumber below-harm flags 25 to 7, and part of that is
structural.** About 40% of places sit at level 0, so P(level <= 0) rarely falls below
10% even for a dangerous place, while level 3 is rare enough that a calm place at level 3
is flagged easily. The continuous ranking below is the fairer view of under-rating.

## Rated above what measured harm supports

Figure `09_divergence.png` (in `notebooks/09_divergence.ipynb`) and `09_consensus.csv`
rank every place by its mean residual over the three issuers.

**Risk outside both measured axes (hostile states, wrongful detention):** Belarus (3/3/3,
mean residual +2.2), North Korea (3/3/2, +1.9), Russia (3/3/3, +1.5; flagged by the UK),
Cuba (Canada 2, UK 2, +1.2), Macao (US 2). Their homicide, road and conflict rates are
near or below the median, and political stability does not account for them either
(Belarus -0.17, North Korea +0.08 on the WGI scale). The US tags show what the ratings
rest on: wrongful detention for North Korea and Russia, unrest for Belarus. Per Phase 5,
these are **risk outside the measured axes, not proven over-warning**: no global per-100k
measure of politically targeted detention exists. XGBoost agrees for every one of them.

**Explained by political stability:** Iran (3/3/3, +1.8) and Libya (+1.5) for Canada and
the US; Uganda (US 3) and Guinea-Bissau (US 2). Above harm, but in line once stability is
in the model.

**Gulf spillover (Canada and US vs UK):** Kuwait, Oman, Bahrain (Canada 2, US 2), UAE and
Qatar (US 2) are above harm and stability for Canada and the US. The UK rates all five 0,
which is in line with the evidence. The Canada/US ratings rest on the regional missile and
drone risk the US tags as armed conflict, which no national harm rate can show. Qatar is
the one flag XGBoost does not confirm.

## Rated below what measured harm supports

Robust in both models (`09_consensus.csv`, mean residual about -0.7 or below in both):

| Place | Levels CA/US/UK | Driver of the expected level | Mean residual logit / XGBoost |
|---|---|---|---|
| Vietnam | 0/0/0 | road deaths 30.6 per 100k (median 15.3) | -1.10 / -0.72 |
| Mexico | 1/1/1 | cartel (non-state) conflict 8.7, homicide 24.9 | -1.02 / -0.81 |
| Mozambique | 1/1/1 | road deaths 30.0, conflict 2.3 | -0.82 / -0.80 |
| Mongolia | 0/0/0 | road deaths 21.0, homicide 5.9 | -0.76 / -0.69 |
| Zambia | 0/0/0 | road deaths 20.5, homicide 5.2 | -0.73 / -0.68 |
| Argentina | 0/0/0 | perceived danger +1.0, road 14.1 | -0.68 / -1.05 |

Below-harm flags confirmed by XGBoost: **Ethiopia** (Canada 2, US 2; 45 conflict deaths
per 100k, among the world's highest) and **Mexico** (US). **Thailand** (US 0; road deaths
32.2), **Armenia** (Canada 0) and **Cameroon** (US 1) fall below the full model. Their harm
residuals (-1.2 to -1.5, confirmed by XGBoost) just miss the harm-lens tail cut-off.

The pattern is Phase 5's: **under-rating is about everyday lethal risk (roads, plus
Mexico's cartel violence), while over-rating is about political risk.** Vietnam,
Mongolia and Zambia are rated 0 by all three issuers despite road deaths 1.3-2x the median.

**Model-dependent, so not counted:**

- Dominican Republic (Canada flag; logit -1.67, XGBoost 0.02). Its road deaths (64.6 per
  100k, z 4.4) are beyond every other place. The logit extrapolates that to level 3; the
  trees see the issuers rate other high-road-death places at about 1, so it is in line
  with how they treat roads. Whether it is under-rated depends on whether the rating
  *should* scale with road deaths, which is the Phase 10 question.
- West Bank and Gaza (Canada 2, UK 1), and Ukraine (UK 1). These are the most extreme
  conflict rates (232 and 184 per 100k). The UK's 1 is its whole-country level; its war
  warnings are regional (Phase 4).

**The Isolation Forest separates the two kinds of flag:** all 7 below-harm flags are
extreme-profile outliers, against 1 of 25 above-harm flags (Qatar). Over-rating happens
to places with ordinary measured profiles, so it is a rating choice. Under-rating flags sit
where the data are extreme, which is exactly where the XGBoost check matters.

## Systematic bias (`09_bias.csv`, mean residual with bootstrap 95% CI, groups of 5+)

| Group | Canada | US | UK |
|---|---|---|---|
| Middle East, N. Africa, Afghanistan & Pakistan (n=23), harm lens | **+0.67** [0.38, 0.96] | **+0.74** [0.47, 1.02] | **+0.32** [0.08, 0.55] |
| same, full lens (stability included) | **+0.37** [0.06, 0.67] | **+0.48** [0.21, 0.76] | +0.09 (ns) |
| same, extended lens (+ voice & accountability, nearby conflict) | **+0.29** [0.01, 0.57] | **+0.39** [0.15, 0.64] | +0.03 (ns) |
| Low income (n=25), harm lens | +0.21 (ns) | +0.30 [-0.01, 0.60] | +0.09 (ns) |
| High income (n=63), harm lens | -0.01 (ns) | -0.02 (ns) | **-0.13** [-0.19, -0.06] |

- **The MENA region is rated higher than its measured danger supports by all three
  issuers.** For Canada and the US the gap survives political stability. It is broad, not a
  few outliers: 21 of 23 places are above zero for Canada, 22 for the US and 14 for the
  UK. The largest are Libya, Iran, the Gulf, Jordan and Iraq.
- **Sub-Saharan Africa, Latin America, Europe and East Asia show no bias** (-0.14 to
  +0.03, none significant). Phase 4 found the UK lower in Sub-Saharan Africa than Canada and the US,
  but against measured harm none of the three is biased there.
- The US low-income gap (+0.30) sits on the edge of zero under every lens and bootstrap
  seed, so treat it as noise. The UK rates high-income places slightly lower.
- Bootstrap CIs use one seeded stream per cell, so adding a lens cannot shift other
  cells. Earlier CIs moved by up to 0.03 when this was introduced; no conclusion changed.

## What the ratings ignore beyond political stability (`09_missed_harm.csv`)

Residuals of a stability-only model vs each harm measure, Spearman:

| | Canada | US | UK |
|---|---|---|---|
| conflict deaths | 0.15 (p 0.04) | 0.10 | 0.15 (p 0.04) |
| homicide | 0.08 | 0.13 | 0.12 |
| road deaths | 0.13 | 0.07 | -0.08 |
| perceived danger | 0.10 | 0.05 | -0.11 |

Once stability is known, the ratings respond only weakly to conflict deaths, and not at all
to homicide, road deaths or perceived danger. This is the country-level view of Phase 8's
ablation.

## Phase 4 disagreements: whose rating fits the evidence? (`09_disagreements.csv`)

For the 25 places whose levels span 2 or more, the issuer with the smallest harm residual
is the UK in 14, the US in 7 and Canada in 4.

- **The UK's lower rating fits the evidence** for the Gulf (UAE, Qatar, Kuwait, Oman,
  Bahrain), Uganda, Trinidad and Tobago, Guinea-Bissau, Macao and Rwanda. It also fits
  in conflict-affected places whose measured harm is below what a 3 implies: Iraq, Libya,
  Myanmar and the Central African Republic.
- **Canada's middle rating fits** for the Latin American homicide cases (Honduras, Guyana,
  Nicaragua) and Chad. The US 2 is above harm there; the UK 0 is below.
- **The US rating fits** in the highest-conflict places, where the UK uses regional
  warnings (Ukraine, Sudan, Somalia, Lebanon, DR Congo, Palestine), and in Venezuela.

## Why the gaps exist: omitted factors (added 2026-12-01)

**1. What the ratings respond to beyond harm and stability** (`09_omitted_factors.csv`).
The table gives the full-lens residual with minus without each US risk tag. The tags are
the State Department's own judgment, so they diagnose what our data miss and are never
used as predictors.

| US tag (places) | Canada | US | UK |
|---|---|---|---|
| wrongful detention (8) | **+0.76** | **+0.60** | **+0.57** |
| "other": arbitrary enforcement, exit bans (22) | **+0.54** | **+0.48** | +0.25 |
| armed conflict (16; mostly Gulf and Middle East neighbours) | **+0.51** | **+0.70** | +0.06 |
| terrorism (68) | **+0.17** | **+0.24** | +0.02 |
| health (48) | +0.05 | **+0.23** | -0.05 |
| kidnapping, unrest, crime | about 0 to +0.2 | | |

Bold = Mann-Whitney p < 0.05. Two kinds of risk stand out: **authoritarian legal risk**
(detention, arbitrary enforcement: Belarus, Russia, North Korea, Cuba, China, Hong Kong,
Macao, Nicaragua, Iran) and **regional conflict spillover** (UAE, Kuwait, Bahrain, Qatar,
Oman, Saudi Arabia, Jordan, Turkey: no conflict deaths of their own). For Canada and the
US, both raise ratings by half a level or more.

**2. Two independent proxies were added and tested** (`09_extension_check.csv`; Phase 2
addendum): WGI voice and accountability, and conflict deaths in other countries within
1,000 km of the capital (500 and 1,500 km as sensitivity). Residual, full model -> plus
both:

| Place | Canada | US | UK |
|---|---|---|---|
| Belarus | 2.21 -> 1.89 | 2.16 -> 1.77 | 1.70 -> 1.21 |
| North Korea | 2.18 -> 1.78 | 2.13 -> 1.72 | 1.73 -> 1.78 |
| Cuba | 1.40 -> 0.90 | 0.29 -> -0.17 | 1.83 -> 1.60 |
| Russia | 1.47 -> 1.25 | 1.02 -> 0.75 | 1.09 -> 0.81 |
| Macao | 0.87 -> 0.71 | 1.79 -> 1.61 | about 0 |
| Kuwait / Oman / Bahrain | 1.43 / 1.60 / 1.21 -> 1.22 / 1.29 / 0.91 | 1.44 / 1.53 / 1.13 -> 1.21 / 1.22 / 0.81 | below 0 |
| UAE / Qatar | 0.65 / 0.79 -> 0.29 / 0.40 | 1.59 / 1.68 -> 1.27 / 1.31 | about 0 |
| MENA mean | 0.37 -> 0.29 | 0.48 -> 0.39 | 0.09 -> 0.03 |

- **Voice and accountability does all of the work.** It cuts the authoritarian group's
  residuals by about 10-40% (Cuba entirely for the US; North Korea not at all for the
  UK) and the Gulf's by 15-55%. The nearby term changes nothing at any radius for Canada
  and the US. It only nudges the UK's QWK (0.61 -> 0.61-0.66 by radius, within noise).
- **Of the 17 "above harm and stability" flags, the extended lens brings back 3**
  (Canada: Bahrain, Cuba; UK: Russia). **14 remain:** Belarus and North Korea for all
  three, Cuba for the UK, the Gulf states and Macao for the US, Kuwait and Oman for
  Canada. None of the 3 "below harm and stability" flags (Ethiopia; Palestine for Canada)
  is explained.
- **The Gulf is not explained by war nearby.** At any radius, the nearby measure is
  dominated by the Ukraine war (Moldova, Romania and Poland score higher than Kuwait), and
  those places are rated low. The Canada/US Gulf ratings respond to a threat of strikes
  *against* the Gulf states, which neither national nor nearby conflict deaths measure.
  The UK rates them 0. **This is an issuer judgment the data cannot test.**
- **The MENA bias shrinks but survives** for Canada (+0.29, CI [0.01, 0.57]) and the US
  (+0.39 [0.15, 0.64]).

**3. Under-rating is partly sub-national** (`09_localization.csv`). 10 of Canada's 15
most under-rated places carry a Canadian regional advisory (67%, against 34% of all
places): Armenia, Mexico, Mozambique, Rwanda, Palestine, Ethiopia, Cameroon, Malaysia,
Zambia, Argentina. Where Canada warns regionally, its national level runs 0.32 below the
full model (p = 0.002). The danger is real but placed in a region, and a national rating
compared with a national average understates it. This does not apply to the UK, whose
scale already turns any regional warning into level 1 (Phase 2), nor to the road-heavy
places rated 0 everywhere (Vietnam, Mongolia), which carry no regional advisory.

**Net:** over-rating splits into authoritarian legal risk (partly measurable, through voice
and accountability) and issuer threat assessments the data cannot test (the Gulf,
Belarus, North Korea beyond governance). Under-rating is partly localization and otherwise
the everyday-risk gap: roads, drowning and cartel violence, which Phase 10 shows the
advisory text under-weights too. The proxies do not touch that gap.

## Caveats

- A residual is relative to what measured harm and the issuers' own average behaviour
  predict. It is not proof a rating is wrong: the measures miss detention, state hostility,
  regional spillover and sub-national risk.
- Residuals use the unweighted logits. As a side result, the unweighted full logit scores
  QWK 0.75 / 0.74 / 0.61 in the same CV, close to Phase 8's weighted 0.72 / 0.70 / 0.64,
  so Phase 8's conclusions stand.
- Several under-rated places (Vietnam, Thailand, Ethiopia, Mozambique) lack a recent
  homicide value; their expectation rests on roads, conflict and perception.
- Rated places only (209); 16 with insufficient evidence are not judged.


## Addendum: places outside the common set (display only)

`interpret.outside_gaps()` scores places rated by one or two issuers (not all three) with
each rating issuer's unweighted logit, fitted on all 209 common places (harm and full
lenses, same tail rule; places missing more than 2 risk features skipped). 16 issuer-place
pairs qualify (e.g. the US: Canada -0.64, UK -0.27; Canada: US -0.57, UK -0.18); none is
flagged. These estimates appear only on the site's globe and profiles. They are excluded
from every table, leaderboard and bias test above, which stay on the common set.

**Sensitivity (`09_outside_sensitivity.csv`, `interpret.outside_sensitivity()`).** Adding
each issuer's partly rated places with enough data (Canada +9, US +3, UK +4) to its
per-issuer analyses moves nothing:
- Spearman with stability: within 0.003;
- with serious harm: within 0.02;
- out-of-fold QWK: within 0.011;
- the main logit coefficients: within 0.04;
- the Middle East mean harm residual: within 0.02.

The common set stays the analysis sample. These places get full site profiles (kind of
danger assigned with `clustering.assign()`, percentiles against the common set, estimated
gaps) but enter no statistic.

## Addendum: recency of the conflict measure (`09_recency_check.csv`)

The conflict feature is the 2021-2025 mean (UCDP GED 26.1, the latest annual release;
2026 is not covered). `interpret.recency_check()` reruns the Phase 9 labels with 2024-2025
deaths only.

Deaths on own territory by year:

| Place | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| Russia | 2 | 67 | 204 | 10,590 | 4,433 |
| Iran | 82 | 251 | 43 | 223 | 1,268 |

- **Russia.** Harm residual: Canada 1.75 -> 1.17, US 1.33 -> 0.65, UK 1.44 -> 1.25 (the
  UK flag stays).
- **Iran.** Canada 1.98 -> 1.81, US 1.83 -> 1.55 (the US flag drops to in line). Iran
  stays well above harm for all three and in line with stability.
- **Labels.** 13 of 627 issuer-place labels change, in both directions; flags go from 32
  to 37.
  - Newly above harm: Afghanistan (all three; fighting fell after 2021), Iraq and Israel
    (Canada), Azerbaijan (US).
  - No longer below harm: Ethiopia (Canada, US; the Tigray war ended in 2022).
  - Newly below harm: Sudan and the Dominican Republic (UK).
- **Overall.** The mean absolute residual change is 0.05. The Middle East mean residual
  rises slightly: Canada 0.67 -> 0.73, US 0.74 -> 0.82, UK 0.32 -> 0.36.
- **Decision.** The 5-year window stays the main measure, because conflict deaths are
  spiky. Profiles add a caveat where 2024-2025 deaths are at least 1.5x the window mean
  ("recent escalation", for over-warned places) or at most half of it ("conflict has
  eased", for under-warned places).

### Update: current window with 2026 data (`09_recency_check_current.csv`)

`ingest.fetch_conflict_candidate()` adds UCDP Candidate 26.01.26.09 (January-September
2026) and 26.0.10 (October 2026). These are provisional monthly events, with vintage
logged. `interpret.recent_conflict()` now defaults to 2025 (final GED) plus January-October
2026 (Candidate), annualized over 22 months.

Iran's 2026 deaths: 23,724, of which 19,880 in January are coded as one-sided violence,
and about 3,560 in February-April as state-based conflict.

Current-window rates per 100k a year:
- Iran 14.8 (window mean 0.4);
- Russia 1.9 (2.1);
- Lebanon 46.4;
- Ukraine 225;
- Ethiopia 3.9 (45.3);
- Mexico 4.3 (8.7).

Changes in the harm residual:
- **Iran** is no longer above harm for any issuer: Canada 1.98 -> 0.33, US 1.83 -> 0.09,
  UK 1.55 -> 0.81.
- **Russia** is unchanged (Canada 1.75 -> 1.79; Canada's label becomes "above harm, in
  line with stability").
- **No longer below harm:** Mexico (US), Ethiopia (Canada, US), Palestine and the
  Dominican Republic (UK, Canada).
- **Newly flagged:** Israel and Iraq (Canada), Afghanistan (UK), Azerbaijan and Uganda
  (US), Sudan (UK, below).

Overall:
- 17 of 627 labels change, and flags go from 32 to 30.
- The mean absolute residual change is 0.07.
- Middle East mean residuals: Canada 0.67 -> 0.62, US 0.74 -> 0.70, UK 0.32 -> 0.31.

The main measure stays on final GED 2021-2025. The site marks changed places on the
leaderboard (↻) and gives the current-window gap in the profile caveats ("recent
escalation" / "conflict has eased"). It also adds a "war next door" caveat for
over-warned places with 1,000+ conflict deaths a year within 1,000 km of the capital
(Russia, Belarus...), since only deaths inside a country count as measured danger.

## Rerun, December 2026

**Inputs.** Phase 2 indicators: calibrated WHO homicide, WHO 2023 road deaths (log1p),
and conflict deaths recency-weighted through October 2026 (2026 provisional). The current
conflict data are now in the main measure, so the separate recency check and the site's
↻ markers above are superseded. Same lenses, tail rule (10%) and minimum-evidence rule.

**Which model sets the expected level.** Phase 8 found XGBoost predicts the ratings
better than the ordinal logit for Canada and the US (+0.08 QWK). It was tried as the
expected-level model and rejected:
- XGBoost judges each place partly by look-alike places. When a whole group shares a
  distinctive profile and the same rating, it learns that rating as "normal" for the
  profile.
- The Gulf states share very low homicide and perceived danger and are all rated 1-2 by
  Canada and the US. Under XGBoost their harm residuals fell from +1.3 to +1.5 (logit,
  same new data) to +0.4 to +1.0, and every Gulf flag disappeared.
- Monotonicity constraints cannot be imposed on a multiclass model.

Phase 9 asks what one rule over measured harm supports, so the **logit stays primary**
(config `divergence.model`), with **XGBoost as the check** (`check_model`). The check
columns are renamed `resid_harm_check` and `check_agrees` (were `*_xgb`). Residual
rankings agree across the two models: Spearman 0.84-0.92.

**Flags (tail probability < 10%).** 31 issuer-place pairs (was 32); 22 are unchanged.

Over-warned, above harm and stability unless noted:
- **Belarus, North Korea, Cuba:** all three issuers.
- **Russia:** UK.
- **The Gulf:**
  - Canada: Bahrain, Kuwait, Oman, **Saudi Arabia (new)**.
  - US: UAE, Oman, Qatar; Bahrain is above harm, in line with stability.
- **Macao, Uganda and Trinidad and Tobago (new):** US.
- **Mauritania:** Canada and the US.
- **Above harm, in line with stability:**
  - Canada: Eritrea, Iraq, Venezuela, Burundi (Iraq, Venezuela and Burundi new).
  - US: Libya.

Under-warned:
- **Ecuador:** US, new (homicide 45.7). The XGBoost check agrees.
- **Ethiopia:** US.
- **Palestine:** Canada.
- **Ukraine:** UK, its regional-only scale.
- XGBoost does not confirm the last three.

**No longer flagged:**
- **Iran** (all three). Its 2025-26 conflict deaths now enter the measure (+1.36 serious
  index), so its high levels are in line with measured harm.
- **Dominican Republic** (Canada; WHO road deaths 64.6 -> 30.8), **Ethiopia** (Canada;
  its war ended), **Mexico** (US; conflict fell), Libya (Canada), Kuwait (US), Palestine
  (UK), Guinea-Bissau (US).

**Consensus ranking** (mean harm residual over the three issuers):
- Most over-warned: Belarus +2.19, North Korea +1.62, Russia +1.51, Cuba +1.35, Iraq
  +1.29, Venezuela +1.27, Mauritania +1.22, Libya +1.21, Burundi, Saudi Arabia, South
  Sudan, Eritrea, Israel, Oman, Bahrain.
- Most under-warned: Ecuador -0.91, Mexico -0.82, Zambia -0.80, Micronesia, Argentina,
  Mongolia, Kazakhstan, Belize, Montenegro, Palestine, Vietnam -0.62, Barbados, Ethiopia.
- The Dominican Republic (was -1.43) and Mozambique leave the list. Vietnam falls from
  -1.10 to -0.62 and is unflagged.

**Bias by region** (harm lens; CA / UK / US mean residual, bootstrap CI):
- **Middle East, North Africa, Afghanistan & Pakistan:** +0.54 / +0.24 / +0.64 (was
  +0.67 / +0.32 / +0.74). Every CI excludes zero.
  - Full lens (with stability): Canada +0.32 [0.01, 0.62], US +0.45 [0.19, 0.72].
  - The bias persists, smaller, now that Iran's conflict is counted.
- **Sub-Saharan Africa:** +0.06 / -0.03 / +0.08 (none flagged). South Asia is about zero.
- **New: low-income places** are rated above measured harm by Canada (+0.33 [0.08, 0.61])
  and the US (+0.39 [0.11, 0.68]; full lens +0.29 [0.03, 0.57]). Before, the US figure
  straddled zero. High-income places sit slightly below for the UK (-0.10).

**Why the gaps exist** (all hold):
- **US risk tags, rated above the full model:**
  - Wrongful detention: +0.70 / +0.56 / +0.57 (CA / UK / US).
  - Armed conflict: +0.47 (Canada) and +0.70 (US).
  - Terrorism and crime: US +0.23 and +0.20.
- **Voice and accountability explains part of the Gulf and Middle East gap; nearby
  conflict explains none.**
  - MENA residual for the full model: Canada 0.32 -> 0.26 with VA, US 0.45 -> 0.37.
  - Gulf residuals fall by about 0.3-0.4 with VA but stay at about +0.3 to +1.3.
- **Localization:** 10 of Canada's 15 most under-warned places carry a regional advisory
  (67% vs 34% of all places): Ecuador, Mexico, Palestine, Colombia, Zambia, Argentina,
  Armenia, Malaysia, Uruguay, Mozambique.
- **Where the three disagree widely,** the UK's level is closest to measured harm in 14
  of 25 places (Canada 6, US 5).
- **Missed harm:** with stability held fixed, conflict deaths still add a little (rho
  0.21-0.24 for Canada and the US). Homicide, road deaths and perceived danger add almost
  nothing (|rho| <= 0.14).

**Partly rated places** (`09_outside_sensitivity.csv`, rerun):
- Adding them to each issuer's analyses still moves nothing by more than 0.04 (QWK, rho,
  coefficients, MENA residual).
- Their estimated gaps: the US -0.89 by Canada, -0.47 by the UK; Canada -0.60 by the US,
  -0.15 by the UK; the UK +0.68 by Canada, +0.55 by the US. None flagged.
