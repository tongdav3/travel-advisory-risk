# Phase 4 findings: issuer agreement (objective 2)

Population: 209 places rated by all three issuers (each pair uses every place both rate,
n = 210-217). All intervals are bootstrap 95% CIs (2,000 resamples). Tables:
`04_pairwise_kappa.csv`, `04_disagreements.csv`. Figures: `outputs/figures/04_*.png`.

## Headline

**Canada and the US agree almost completely; the UK is the outlier, and it is consistently
more lenient.**

| Pair | n | Exact agreement | Within one level | Kappa, quadratic (headline) | Kappa, linear | Kappa, unweighted |
|---|---|---|---|---|---|---|
| Canada-US | 213 | 81% | 99.5% | **0.89** [0.84, 0.93] | 0.81 [0.75, 0.86] | 0.72 [0.64, 0.79] |
| Canada-UK | 217 | 60% | 94% | **0.64** [0.53, 0.72] | 0.48 [0.38, 0.57] | 0.34 [0.24, 0.44] |
| US-UK | 210 | 55% | 89% | **0.56** [0.45, 0.65] | 0.41 [0.32, 0.50] | 0.29 [0.20, 0.37] |

- Three-way **Fleiss kappa 0.44** [0.37, 0.52] (nominal, so a lower bound). All three give
  the same level in 51% of places.
- Canada-US is clearly higher than either UK pair: the intervals do not overlap.
- **Canada-UK vs US-UK is within noise** (intervals overlap heavily). Do not claim the UK
  agrees more with Canada than with the US.

## Who is stricter

| | Canada | US | UK |
|---|---|---|---|
| Mean level (0-3) | 0.88 | 0.98 | 0.45 |
| Share above 0 | 60% | 62% | 33% |
| Level 2 / level 3 | 15 / 22 | 26 / 24 | 2 / 11 |

- The UK is lower than Canada in 38% of shared places and higher in 2%; lower than the US
  in 43%, higher in 2%. This is one-directional, not noise.
- The US is slightly stricter than Canada: they differ in 39 places, and the US is the
  stricter in 30. Those differences cluster in Latin America and the Caribbean (14 of 39)
  and are disproportionately crime-tagged (59% vs 44% of all US advisories). Examples:
  Honduras, Guatemala, Guyana, Nicaragua, Trinidad and Tobago (Canada 1, US 2).

## How much of the UK gap is measurement?

The UK scale is built differently (Phase 2): no national "caution" tier, and any regional
warning lands at 1 however much of the country it covers. Two checks:

1. **Merge "normal" and "caution"** (0+1 -> 0). Exact agreement with the UK rises to 81-89%,
   but quadratic kappa barely moves (Canada-UK 0.60, US-UK 0.50), because what remains
   are large disagreements at the top of the scale.
2. **Rescore UK partial warnings.** Nine conflict countries come out 3/3/1 under the
   primary mapping (Ukraine, Sudan, Lebanon, Somalia, CAR, DR Congo, Myanmar, Iraq,
   Libya). The FCDO warns against all travel to parts of each and all-but-essential travel
   to the rest, which may cover the whole country.

   Quadratic kappa on the 209 places all three rate (the headline table uses every place
   each pair rates, hence Canada-UK 0.63 here vs 0.64 above):

   | UK scoring | Canada-UK | US-UK | UK lower than the other issuer |
   |---|---|---|---|
   | Primary (any parts warning = 1) | 0.63 | 0.56 | 39-44% |
   | A: parts "all travel" = 2 | 0.72 | 0.66 | 34-38% |
   | B: both partial kinds = 2 | 0.71 | 0.64 | 36-40% |

**Conclusion:** scoring choices move UK agreement by ~0.08, but the UK stays the outlier
and stays lower in over a third of places under every scoring. Most of the remaining gap
is 56 places Canada rates "high caution" that the UK does not warn about at all. That is
a real difference in what the UK chooses to flag, not a mapping artifact. The primary
mapping is kept for later phases; the 0.56-0.72 range is the honest summary for UK
agreement.

## Where they disagree most (levels spanning 2+; 25 places)

- **UK partial warnings in active conflicts** (3/3/1): the nine above, plus Palestine
  (2/3/1) and Chad (2/3/1). These are the highest-conflict places in the data (Palestine
  232, Ukraine 184 conflict deaths per 100k).
- **Gulf states** (Canada 1-2, US 2, UK 0): Qatar, UAE, Bahrain, Kuwait, Oman. The US
  tags these with regional missile and drone risk; the UK issues no warning.
- **High-homicide Latin America and the Caribbean** (Canada 1, US 2, UK 0): Honduras
  (31 homicides per 100k), Trinidad and Tobago (40), Guyana (19), Nicaragua (11).
- **Uganda** (2/3/0) is the only three-level spread.
- By region, the UK sits below the stricter of Canada/US in 69% of Sub-Saharan African
  places and 61% in the Middle East and North Africa, vs 29-34% in East Asia and Europe.
  This is descriptive; Phase 9 tests whether gaps track the evidence.

## Implications for later phases

- Canada and US labels are close to interchangeable as modeling targets; the UK needs its
  own model, and its scale compression (UK 2 has n=2) limits what any model can learn
  for it.
- The disagreement list seeds the Phase 9 case studies: whichever issuer's rating the
  evidence supports is the question there, not here.

## Rerun, December 2026

**National levels: unchanged.** The ratings did not change, and the notebook re-executes
to the same tables.

**New check: agreement on the strictest level anywhere in the country**
(`04_worst_region_kappa.csv`, `agreement.worst_region_agreement`). It uses Phase 2's
`*_worst`: the national level or any regional warning, whichever is stricter. All
figures are on the 209 common places; bootstrap 95% CIs.

| Pair | National: same level / quadratic kappa | Strictest anywhere: same level / quadratic kappa |
|---|---|---|
| Canada-US | 81% / 0.89 [0.85, 0.93] | 73% / 0.81 [0.74, 0.87] |
| Canada-UK | 59% / 0.63 [0.53, 0.72] | 63% / **0.76** [0.69, 0.83] |
| US-UK | 55% / 0.56 [0.45, 0.65] | 54% / **0.69** [0.60, 0.76] |

Mean level, national -> strictest anywhere: Canada 0.88 -> 1.33, US 0.98 -> 1.16,
UK 0.44 -> 0.90.

- **A good part of the UK gap is how its scale folds regional warnings into one level.**
  Counting its regional "against all travel" warnings lifts UK agreement by about 0.13
  kappa for both pairs, more than any rescoring in the section above. The UK is still the
  most lenient (lower than Canada in 35% of places, than the US in 34%), so a real
  difference remains: mostly the "high caution" places the UK does not flag at all.
- **Canada warns regionally the most.** Its strictest-anywhere mean (1.33) is the highest
  of the three. Several of its regional warnings are border strips: Uzbekistan,
  Turkmenistan and Tajikistan (Afghan border), Panama (Darién), Morocco (Western Sahara
  border). "Strictest anywhere" ignores how much of the country a warning covers, so it
  overstates places with a small warned zone. It complements the national level; it does
  not replace it.
- **The US strictest level is a lower bound.** Its 2026 format often says "some areas have
  increased risk" without naming a level (52 places). Of the 18 places where the US
  strictest level is 2+ below another issuer's, 12 are such cases (India, Türkiye,
  Cameroon, Mozambique...). The Canada-US drop (0.89 -> 0.81) is mostly this missing
  information, not real disagreement.
- Places two or more levels apart rise from 25 (national) to 39 (strictest anywhere). The
  new ones are mostly the US lower bound and Canadian border-strip warnings.
