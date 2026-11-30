# Phase 5 findings: two risk indices (objective 3)

Output: `data/processed/indices.csv` (component z-scores, components present, index).
Figure: `outputs/figures/05_axes.png`. Definitions in `config.yaml` -> `indices`.

## Construction

| Axis | Components (sign: + = more risk) | Min present | Rated places covered |
|---|---|---|---|
| **Serious (counted)** | homicide per 100k (log1p), road deaths per 100k, organized-violence deaths per 100k (log1p) | 2 of 3 | 194 of 209 |
| **Perceived (nuisance)** | Gallup Law and Order (x -1), Numbeo crime index | 1 of 2 | 163 of 209 |

- Each component is z-scored against the 209 places rated by all three issuers. Each axis
  is the equal-weight mean of its own components, re-standardized to SD units (0 = typical
  rated place). The axes are kept separate and never averaged.
- Raw consular or death counts are **not** on either axis (they measure traveler volume;
  Phase 3). WGI political stability is **not** on the serious axis: it is an expert rating,
  not a count, and stays a model predictor only.
- 150 places have all three serious components and 44 have two (mostly missing a recent
  homicide value). 122 have both perceived components.

## Coherence (PCA as a check only)

| Axis | n complete | PC1 variance | PC2 | PC1 loadings | Same sign | Equal-weight index vs PC1 |
|---|---|---|---|---|---|---|
| Perceived | 122 | **88%** | 12% | Gallup 0.69, Numbeo 0.73 | yes | r = 1.00 |
| Serious | 150 | **48%** | 31% | homicide 0.68, road 0.64, conflict 0.37 | yes | r = 0.98 |

- **The perceived axis is one thing.** Gallup and Numbeo agree (rho 0.76).
- **The serious axis is coherent in direction but not one thing.** PC1 is 48% (33% would
  mean unrelated components). Homicide and road deaths go together (0.48), but conflict
  deaths are fairly independent of homicide (0.26) and road deaths (0.39). That is the
  project's premise in numbers: serious danger comes in different kinds. The axis is
  still a fair *amount* summary, since equal weights match PC1 (r = 0.98), but **Phase 6
  clusters on the three components, not the index**, to keep the *kind*.

## Robustness (Spearman with the main index)

| Variant | Serious | Perceived |
|---|---|---|
| Drop homicide / road / conflict | 0.89 / 0.85 / 0.91 | |
| Drop Gallup / Numbeo | | 0.95 / 0.95 |
| Percentile-rank mean instead of z mean | 0.93 | 1.00 |
| Fall back to stale (pre-2013) homicide | 0.99 (all three components for 164) | |

No single component or construction choice drives either axis.

## How the axes relate to each other and to the ratings

- **Serious vs perceived: rho 0.73** (n=162). Related but not the same: they share homicide
  (homicide z correlates 0.68-0.71 with both perceived components), and differ on road and
  conflict deaths, which people perceive less.
- Correlation with the ratings (CA / US / UK):
  - serious index: 0.53 / 0.52 / 0.48
  - perceived index: 0.43 / 0.37 / 0.30
  - WGI political stability alone: -0.75 / -0.70 / -0.71 (Phase 3)

  **The ratings track an expert stability judgment more closely than they track either
  measured axis.** That gap is what Phases 8-9 quantify.

## Where the ratings and the axes part ways (seeds for Phase 9)

**Rated high (mean level >= 2), measured low on both axes (< 0.5 SD):** Belarus (3/3/3),
Iran (3/3/3), Russia (3/3/3), North Korea (3/3/2), Libya (3/3/1). Their warnings rest on
risks the axes cannot see: wrongful detention of Western nationals (US-tagged for Iran,
Russia, North Korea), unrest, hostility to the issuing state. No global per-100k measure
of politically targeted detention exists. **Phase 9 should label these "risk outside the
measured axes", not "over-warned".** This is a limit of the evidence, not proof the
ratings are wrong.

**Rated low (mean level <= 1), measured high:**

- **Crime and roads, Caribbean and Latin America:** Dominican Republic (serious +2.2: road
  deaths 64.6 and homicide 10.9 per 100k; rated 1/1/0), Mexico (+1.6; cartel conflict 8.7
  plus homicide 24.9; 1/1/1), Ecuador (+1.5; homicide 45.7; 1/1/1), St Lucia, Trinidad and
  Tobago, Guyana.
- **Southern Africa:** South Africa (homicide 43.7, perceived +1.8; 1/1/0), Eswatini,
  Mozambique, Zimbabwe.
- **Roads and perceived insecurity, West and Central Africa:** Liberia (perceived +2.6,
  the highest; 1/1/0), Sierra Leone (+2.2), Cameroon, Republic of Congo, Gambia, Malawi.
- Tiny islands (Turks and Caicos, St Kitts and Nevis) are high on homicide alone; their
  rates are volatile (Phase 3), so treat them with caution.

The two lists are not mirror images. Over-warning candidates are about *political* risk;
under-warning candidates are about *everyday* lethal risk (roads, crime) that kills far more
people.
