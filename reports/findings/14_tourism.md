# Extension 14: do warnings track tourism rather than danger?

Outputs: `14_tourism_correlations.csv`, `14_tourism_model.csv`,
`14_tourism_high_crime.csv`, `14_tourism_terciles.csv`, `14_tourism_examples_*.csv`; code
`analysis/tourism.py`; notebook `12_extensions.ipynb`.

## The question

Do places with few tourists get higher warnings than their danger warrants, and do
high-crime places with big tourism industries and plenty of tourist infrastructure get
lower ones? If so, warnings would partly reflect how familiar and well served a place is,
not how dangerous it is.

## Data

- **Tourism measures** (World Bank, from UN Tourism; latest value in 2015-2019, because
  the series ends in 2020 and 2020 is distorted by COVID): international arrivals,
  **arrivals per resident** (tourism intensity, the main measure), and tourism receipts
  as a share of exports (economic dependence on tourism). 186 of the 209 rated places
  have arrivals.
- **Rules:** tourism is used only to explain the warnings. It is never treated as risk
  and never used as a per-visit denominator (CLAUDE.md).

## Results

**1. On its own, tourism intensity is strongly linked to warnings.** Spearman between
arrivals per resident and each level: Canada -0.55, US -0.53, UK -0.55. Receipts as a
share of exports: -0.21 to -0.30. Total arrivals (not per resident) show no link (-0.04
to -0.09).

**2. The link disappears once political stability is taken into account.** With the World
Bank political-stability score held fixed, arrivals per resident correlate with the levels
at only -0.04 (Canada), -0.08 (US) and -0.09 (UK), all non-significant. Receipts show the
same pattern (-0.09 to +0.02).

**3. Adding tourism to the Phase 8 model changes nothing.** Coefficient per SD: Canada
+0.28 [-0.39, 0.92], US +0.01 [-0.61, 0.49], UK -0.39 [-1.23, 0.33], every CI spanning
zero. Cross-validated accuracy (QWK) moves by -0.001 to -0.003, within noise.

**4. Against measured harm alone, the pattern is visible.** Mean gap between the level and
the level measured harm supports (Phase 9), by tourism tercile:

| Tourism intensity (per resident) | Canada | US | UK |
|---|---|---|---|
| Fewest tourists (62 places) | +0.10 [-0.06, 0.25] | +0.12 [-0.03, 0.28] | **+0.17** [0.03, 0.30] |
| Middle (60) | -0.13 [-0.30, 0.06] | -0.12 [-0.32, 0.07] | -0.10 [-0.23, 0.04] |
| Most tourists (57) | -0.08 [-0.23, 0.08] | -0.12 [-0.29, 0.07] | **-0.12** [-0.18, -0.03] |

The places with the fewest tourists are warned a little more than their harm suggests,
and the busiest a little less (clearly so only for the UK). **Once political stability is
added (the Phase 9 "full" view), every tercile is within +/-0.08 of zero.**

**5. The specific scenario: high crime and high tourism.** Among the third of places with
the highest murder rates (52 places), more tourism goes with much lower warnings
(Spearman -0.64 to -0.68). These are mostly Caribbean islands with very high murder rates
and big tourism industries, rated 0 or 1: Saint Kitts and Nevis (64 murders per 100,000,
24 visitors per resident, 0/0/0), the Bahamas (32, 18 per resident, 1/1/0), Saint Lucia
(39, 7 per resident, 0/1/0), Dominica, Antigua, Grenada. **But they are also among the
most politically stable places in the data** (World Bank score about +1.0 to +1.3). With
stability held fixed, the link falls to -0.04 to -0.15 (non-significant). With population
size held fixed instead, it stays at -0.26 to -0.30 (p 0.03-0.07): small island states are
both tourism-heavy and rated low.

The reverse case looks the same: the quiet places warned most above their harm (Iran,
Burundi, Niger, Papua New Guinea, Venezuela, Uganda, Haiti, Syria) receive almost no
tourists but are also among the least stable.

## Reading

- **The suspected pattern exists in the data**: little-visited places are warned more than their
  measured dangers suggest, and busy high-crime islands less.
- **It is fully accounted for by political stability.** Stable places attract tourists and
  get low warnings; unstable places keep tourists away and get high ones. Tourism adds
  nothing once stability is known, so these data give no sign that tourism volume or
  infrastructure moves warnings on its own.
- **What this cannot rule out:**
  - **Tourism and stability are entangled.** A tourism economy may itself raise political
    stability, and experts rating stability may be influenced by how open a place is.
  - **Direction.** High warnings and the dangers behind them keep tourists away, so some
    of the link runs from warnings to tourism. Using pre-2020 arrivals against 2026
    ratings helps only a little, because warnings change slowly.
  - **Small islands.** Their per-100,000 murder rates rest on a handful of killings
    (Extension 12), so "high crime" there is less certain than it looks.

## Rerun, December 2026

Tourism data unchanged. The residuals and stability controls use the rerun Phase 9 and
Phase 2 measures.

- **Raw link unchanged.** Arrivals per resident vs level: Canada -0.55, US -0.53, UK
  -0.55.
- **Still accounted for by political stability.** Holding stability fixed: -0.04 /
  -0.08 / -0.09 (all p > 0.2).
- **Still nothing in the model.** Tourism coefficient +0.13 / -0.08 / -0.12 per SD (CIs
  span zero); QWK gain -0.005 to +0.008.
- **Against measured harm alone, a weak pattern remains.** Fewest-tourists tercile
  +0.05 / +0.09 / +0.13; most-tourists -0.10 / -0.16 / -0.12 (only the UK's most-tourists
  CI excludes zero). With stability added, every tercile is within +/-0.08.
- **High crime and high tourism** (top third by murder rate, now 62 places with the WHO
  fills). More tourism goes with lower warnings (-0.69 to -0.74).
  - Holding stability fixed, this falls to -0.12 to -0.18 (ns).
  - Holding population size fixed, it stays at **-0.40 to -0.46** (p <= 0.001), stronger
    than before (-0.26 to -0.30).
  - Small, stable, tourism-heavy island states with high murder rates are rated low. That
    is political stability, not tourism, as before.
- **Conclusion unchanged:** tourism tracks the warnings only through political stability.
