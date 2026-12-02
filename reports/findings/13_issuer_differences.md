# Extension 13: where and how the three governments' advisories differ

Outputs: `13_pair_gaps.csv`, `13_levels_by_region.csv`, `13_agreement_by_region.csv`,
`13_agreement_by_archetype.csv`, `13_most_disagreement.csv`, `13_weights.csv`,
`13_text_emphasis.csv`, `13_lean_by_region.csv`; code `analysis/issuers.py`. Builds on
Phase 4 (agreement), 7 (text), 8 (what drives each rating) and 9 (gaps against the data).
Levels are on the common 0-3 scale. Bootstrap 95% CIs.

## Overall

| Pair | Same level | First stricter | Second stricter | Mean gap (first minus second) |
|---|---|---|---|---|
| Canada vs US | 81% | 5% | 14% | -0.10 [-0.16, -0.04] |
| Canada vs UK | 59% | 39% | 2% | +0.44 [0.35, 0.52] |
| US vs UK | 55% | 44% | 2% | +0.53 [0.43, 0.63] |

All three give the same level in 51% of places; in 12% (25 places) they are two or more
levels apart. **Canada and the US are close to interchangeable, the US slightly stricter.
The UK is lower almost everywhere it differs, and almost never higher.**

Much of the UK gap is how its scale is built (Phase 2). The FCDO has no national "take
extra care" level, so places Canada and the US rate 1 are often UK 0. Any warning for part
of a country counts as level 1, so war zones where the UK warns against all travel to most
regions still come out at 1.

## Where they differ most and least

Average level by region:

| Region (places) | Canada | US | UK | All three agree |
|---|---|---|---|---|
| East Asia & Pacific (35) | 0.51 | 0.54 | 0.26 | 66% |
| Europe & Central Asia (50) | 0.48 | 0.54 | 0.24 | 62% |
| Latin America & Caribbean (39) | 0.72 | 0.87 | 0.33 | 46% |
| Middle East, North Africa, Afghanistan & Pakistan (23) | 1.83 | 2.04 | 1.04 | 39% |
| Sub-Saharan Africa (48) | 1.38 | 1.48 | 0.69 | 31% |

- **Least disagreement: Europe and East Asia.** Mostly low levels, and the UK is only
  about 0.25 below the others.
- **Most disagreement: Sub-Saharan Africa and the Middle East.** The UK is 0.7-1.0 levels
  below Canada and the US there (UK minus US in the Middle East: -1.00 [-1.35, -0.65];
  Sub-Saharan Africa: -0.79). Canada and the US also part most in the Middle East (US
  stricter by 0.22 [0.04, 0.39]), and in Latin America the US is stricter in 26% of places.
- **By kind of danger** (Phase 6), agreement is lowest where the danger is everyday. All
  three agree in only 23% of road-danger places and 35% of violent-crime places, against
  57% of low-risk places and 47% of war zones.

The places two or more levels apart fall into five patterns:

| Pattern | Places (Canada / US / UK) |
|---|---|
| War zones: the UK warns by region, so its whole-country level stays at 1 | Central African Republic, DR Congo, Iraq, Lebanon, Libya, Myanmar, Somalia, Sudan, Ukraine (3/3/1); Chad (2/3/1); Palestine (2/3/1) |
| Gulf states: Canada and the US warn of regional missile and drone threats; the UK does not | Bahrain, Kuwait, Oman (2/2/0); Qatar, UAE (1/2/0) |
| Latin American crime: the US raises crime-tagged places to 2 | Guyana, Honduras, Nicaragua, Trinidad and Tobago (1/2/0) |
| Single-country judgments | Uganda (2/3/0), Rwanda (0/2/1), Venezuela (3/2/1), Guinea-Bissau (1/2/0), Macao (1/2/0) |

## What each government's rating responds to

Ordinal-logit coefficients per SD (Phase 8 extended model, bootstrap 95% CI; negative for
stability and freedom = higher warning where they are low):

| Measure | Canada | US | UK |
|---|---|---|---|
| Political stability | **-1.26** [-2.30, -0.59] | **-0.84** [-1.50, -0.25] | **-0.91** [-2.25, -0.33] |
| Voice and accountability (political freedom) | **-1.53** [-2.35, -1.04] | **-1.36** [-1.92, -0.85] | **-2.05** [-2.78, -1.06] |
| Conflict deaths | 0.38 (ns) | **0.87** [0.27, 1.93] | 0.20 (ns) |
| Murder rate | 0.25 (ns) | 0.35 (ns) | 0.59 [-0.05, 1.22] (borderline) |
| Road deaths | -0.04 (ns) | -0.02 (ns) | -0.41 (ns) |
| Perceived danger | -0.12 (ns) | -0.09 (ns) | -0.18 (ns) |

- **All three weight political instability and authoritarian rule most.** No government's
  level responds to road deaths or perceived danger.
- **Canada leans most on political stability. The UK leans most on authoritarian rule**,
  and is the only one with a (borderline) link to the murder rate.
- **The US is the only government whose level clearly rises with conflict deaths.**

## What each government's text emphasizes (share of advisory passages, Phase 7)

| Risk | Canada | US | UK |
|---|---|---|---|
| Crime | 19% | 24% | 15% |
| Terrorism | 5% | 18% | 9% |
| Armed conflict | 8% | 15% | 12% |
| Kidnapping | 2% | 7% | 3% |
| Civil unrest | 6% | 8% | 5% |
| Road safety | 12% | 1% | 12% |
| Water safety | 8% | 1% | 7% |
| Natural hazards | 18% | 11% | 13% |

**The US advisory is a security brief.** Crime, terrorism, conflict and kidnapping fill
most of it, and roads and water barely appear. **Canada's and the UK's are practical
travel guides** with real space for roads, water and natural hazards. So the US warns
more, and writes almost exclusively about the dramatic risks. (Text shares compare within
an issuer, and US advisories are much shorter.)

## Leaning against the data, by region (Phase 9)

Mean gap between each government's level and the level measured harm supports:

| Region | Canada | US | UK |
|---|---|---|---|
| Middle East, North Africa, Afghanistan & Pakistan | **+0.67** | **+0.74** | **+0.32** |
| South Asia | +0.19 | +0.13 | +0.09 |
| East Asia & Pacific | -0.07 | -0.11 | +0.04 |
| Europe & Central Asia | -0.09 | -0.14 | -0.04 |
| Latin America & Caribbean | -0.10 | -0.12 | -0.04 |
| Sub-Saharan Africa | -0.08 | -0.03 | -0.08 |

**All three lean high on the Middle East**: Canada and the US by about two-thirds of a
level, the UK by a third. In Sub-Saharan Africa none of the three leans clearly either way,
even though the UK rates the region much lower than the others: all three sit within 0.1
of what the measured harm supports. Where the three disagree widely, the UK's lower
level is closest to the measured harm in 14 of 25 places (the Gulf, Uganda, Iraq,
Libya...). The US or Canada is closest in the most intense war zones, where the UK's
regional-only warnings understate the danger (Phase 9).

## Rerun, December 2026

**Unchanged** (the ratings and text did not change): pair gaps, levels by region,
agreement by region, places 2+ levels apart, and text emphasis.

**Agreement by kind of danger (Phase 6 rerun kinds).** All three agree in:
- 57% of low-risk places and 51% of middling;
- 47% of armed conflict;
- 39% of road danger;
- 30% of violent crime.

Agreement is still lowest where the danger is everyday.

**What each rating responds to** (Phase 8 rerun, extended logit, per SD, 95% CI):

| Measure | Canada | US | UK |
|---|---|---|---|
| Voice and accountability | **-1.54** [-2.31, -0.99] | **-1.33** [-1.86, -0.84] | **-2.10** [-2.79, -1.11] |
| Political stability | **-1.14** [-2.13, -0.40] | **-0.72** [-1.39, -0.11] | **-0.53** [-1.75, -0.02] |
| Conflict deaths (recency-weighted) | 0.58 [-0.12, 1.83] | **1.08** [0.58, 1.94] | 0.32 [-0.01, 0.83] |
| Murder rate | 0.26 (ns) | 0.31 (ns) | **0.73** [0.08, 1.32] |
| Road deaths, perceived, nearby conflict | ns | ns | ns |

- Still: all three weight authoritarian rule and instability most.
- The US is the one clearly responding to war deaths.
- **The UK now has a clear (if modest) link to the murder rate**; it was borderline.

**Regional lean** (Phase 9 rerun): Middle East +0.54 / +0.64 / +0.24 (CA / US / UK), was
+0.67 / +0.74 / +0.32. Other regions are within +/-0.15; Sub-Saharan Africa is about 0.

**New: entry difficulty for each government's own passport** (`13_entry_across.csv`,
`13_entry_within.csv`, `issuers.entry_check`). Source: the open Passport Index dataset.
Score: 0 visa-free, 1 visa on arrival / e-visa / travel authorisation, 2 visa required,
3 no admission. 193 places.

| | Canada | US | UK |
|---|---|---|---|
| Spearman, level vs own entry difficulty | 0.49 | 0.47 | 0.41 |
| ...holding political stability fixed | **0.27** (p<0.001) | **0.21** (p=0.003) | 0.15 (p=0.04) |
| ...holding voice and accountability fixed | 0.18 (p=0.01) | 0.14 (p=0.05) | 0.11 (p=0.13) |
| ...holding both fixed | **0.16** (p=0.02) | 0.11 (p=0.12) | 0.08 (p=0.26) |
| Entry difficulty vs Phase 9 harm residual | 0.38 | 0.36 | 0.22 |

**Within-country test.**
- Only 14 places treat the three passports differently. That gives 28 issuer pairs whose
  entry differs.
- The government facing tougher entry is **stricter in 5, more lenient in 9, and at the
  same level in 14** (sign test p = 0.42).
- Examples:
  - Rwanda: the US faces an e-visa and rates it 2 (Canada 0, UK 1).
  - Venezuela: Canada and the US need a visa and rate it 3 and 2; the UK enters
    visa-free and rates it 1.
  - Honduras: only the UK needs a visa, yet it is the most lenient.
  - Qatar: Canada and the UK need an ETA, yet the US is strictest.

**Reading:**
- Places that are hard to enter get higher warnings, and are warned more than their
  measured harm suggests. That mostly reflects closed, authoritarian states.
- Once stability and political freedom are both held fixed, only a small Canada link
  remains.
- There is **no sign that a government warns more because of how its own citizens are
  treated at the border**: within a country, the passport facing tougher entry is not the
  stricter one.
- Entry rules are a proxy for relations, not a measure of them, and the within-country
  test is small. So "no bilateral effect" means "none detectable here".
