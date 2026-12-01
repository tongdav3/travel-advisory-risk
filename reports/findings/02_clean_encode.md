# Phase 2 findings: clean and encode

Outputs: `data/processed/country_table.csv` (239 rows x 79 columns after the addendum below, one
per ISO3: 217 World Bank economies plus 22 rated territories and Taiwan),
`data/processed/features.csv` (92 columns: + encoded columns), `data/interim/us_deaths_clean.csv` and `uk_consular_clean.csv`.
Every cleaning decision that touched a named country is in `02_merge_log.csv`; the full
US cause mapping is in `02_us_cause_map.csv`.

## Common 0-3 advisory scale

| Level | Canada (as published) | US (level - 1) | UK (from `alert_status`) |
|---|---|---|---|
| 0 | normal precautions (102) | Level 1 normal (82) | no FCDO warning (154) |
| 1 | high degree of caution (90) | Level 2 increased caution (82) | warnings for parts only (57) |
| 2 | avoid non-essential travel (15) | Level 3 reconsider (26) | all but essential, whole country (2) |
| 3 | avoid all travel (22) | Level 4 do not travel (24) | all travel, whole country (11) |

- **The UK scale is structurally different, not just stricter or looser.** It has no
  national "take extra care" tier, and a country with any regional warning lands at 1
  however much of the country it covers. Two results follow: UK 0 absorbs 46 countries
  Canada rates "high caution" without a regional advisory, and **10 countries Canada rates
  "avoid all travel" are UK 1** (FCDO warns against most of the country, but not the whole
  of it). Phase 4 agreement statistics should be read with this in mind; UK level 2 is
  almost empty (n=2).
- Regional flags are kept (`ca_regional`, `uk_regional`) so the difference is visible.
- **Israel/Palestine (decided earlier):** Canada's combined "Israel and Palestine" (2) is
  copied to PSE; US Gaza (Level 4 -> 3) and the West Bank (Level 3 -> 2) collapse to the
  stricter 3. Result: ISR = 2/2/1 and PSE = 2/3/1 (CA/US/UK).
- US risk tags become 10 boolean `us_tag_*` columns; missing when there is no US advisory.

## Objective indicators

- Latest value per country, kept only if no older than 10 years before the indicator's
  newest year (`features.indicator_max_age_years`). Only homicide is affected (newest 2023,
  cutoff 2013): **18 countries lose their homicide value.**
- **That cutoff is not neutral.** The dropped countries skew high-warning (mean Canada
  level 1.18 vs 0.88 overall), including Syria, Niger and South Sudan, all rated 3 by every
  issuer. In a top class of only ~22 countries, that matters for Phase 8. But the stale
  values are clearly unrepresentative (Syria's 2.1 per 100k is from 2010, before the war).
  So the main column `ind_homicide` uses recent values only, and the old values sit in
  `ind_homicide_stale` for a Phase 8 sensitivity run (core 150 -> 164 with them).
- **log1p applied to homicide only** (skew 2.89 -> 0.85). Road deaths are only mildly
  skewed (0.75), and the log would over-correct to -0.95, so they stay raw. Political
  stability (-0.63) is an index, not a rate, and is left as is.

## US deaths abroad (counted tier)

- ~120 raw labels -> 10 classes (`CAUSE_RULES`, tested): road 4,572, homicide 2,990,
  suicide 2,327, drowning 2,188, other accident 2,102, other transport (air, maritime,
  rail) 666, terrorism and conflict 442, drug-related 399, disaster 226, unknown 168.
  Rail goes to "other transport", not "road".
- Per country: total deaths and the share of each class for the full archive (`usd_*`)
  and for 2018-2023 (`usd18_*`). Shares are blank below 10 deaths. 119 countries have a
  full-archive mix; **98 of them are in the modeling core.**
- Road is the largest single class in the median country (27% of deaths), terrorism and
  conflict the smallest (median 0%; up to 67%). This is the raw material for Phase 10.
- Caveat: the data covers deaths of all US citizens (residents included, not only
  travelers), non-natural causes only.

## UK consular (counted tier)

- Four measures harmonized across the Oct-2023 rebase:

  | Measure | 2019-2022 categories | 2023-2024 category | Rank continuity 2022 vs 2023 |
  |---|---|---|---|
  | deaths | Death > *, Death in Custody > * | Deaths | 0.92 |
  | detentions | Arrest/Detention > * | Restriction of Freedom / Criminal Offence | 0.90 |
  | hospitalisations | Hospitalisation > * | Medical Care Facility | 0.89 |
  | crime victims | Victim of Crime > * | Victim of Crime | 0.80 |

  The high continuity means the old and new categories measure the same thing.
- **Censoring.** A published "<5" cell is 1 to 4 (true zeros are printed as 0), so each
  measure is an interval: `_low` counts censored cells as 1, `_high` as 4, and `_mid` is
  used for ranking. Years 2019-2024 are pooled. Counts stay rank-based (no denominator),
  as the brief requires.
- Note: the brief says "5 or fewer" suppressed; the files actually suppress 1-4 (`<5`).

## Perceived tier

- Gallup Law and Order Index: mean of the available survey years (2023-2025); higher =
  safer, so its sign is opposite to risk (aligned in Phase 5).
- Numbeo Crime Index only (the Safety Index duplicates it).

## Encoding

- Advisory levels: integer 0-3 (ordinal target).
- Income group -> `income_ord` 0-3 (it is ordered); region -> 7 one-hot `region_*`
  columns (unordered). Taiwan's region and income are set by hand (the World Bank API
  omits it); 21 territories have no income group.

## Coverage after cleaning

| Set | Countries |
|---|---|
| All rows | 239 |
| All 3 advisories | 209 |
| Core: 3 advisories + 3 indicators | **150** |
| Core with stale homicide allowed | 164 |
| Core + UK consular | 140 |
| Core + Numbeo | 124 |
| Core + Gallup | 118 |
| Core + US cause mix (>= 10 deaths) | 98 |

## Addendum (2026-11-30): conflict deaths and UK composition shares

- **Conflict rates** (`ind_conflict_total`, `_state`, `_nonstate`, `_onesided`): UCDP GED
  26.1 events summed by the country where they happened, mean annual deaths over 2021-2025,
  divided by the latest World Bank population (`SP.POP.TOTL`), per 100k. GED is global, so
  a country with a population and no events is a true 0, not missing. Coverage: all 150
  core countries. Gaza and West Bank events (filed under Israel in GED) are reassigned to
  PSE. log1p versions (`*_log`) are added because 54% are zero and the tail is extreme.
- **UK composition shares** (`ukc_{deaths,detentions,hospitalisations,crime_victims}_share`,
  plus `ukc_total_mid`): each measure's share of the four pooled harm counts, only where
  pooled cases >= 20 (`features.uk_min_cases`). These replace raw counts as usable UK
  evidence (raw counts measure traveler volume; see Phase 3).

## Addendum (2026-12-01): two explanatory measures (after Phase 9)

Added after Phase 9 found ratings run well above harm and stability where the US tags
wrongful detention or regional armed conflict. They are explanatory only: never part of
a risk axis and never in Phase 9's "harm" lens.

- **`ind_voice_accountability`:** WGI voice and accountability, latest value within the
  same 10-year rule as political stability. 201 of 209 rated places have it. It
  correlates with political stability at rho 0.72 (VIF modest), and is a proxy for
  authoritarian legal risk (arbitrary enforcement, wrongful detention). Like political
  stability, it is an expert composite.
- **`ind_conflict_nearby`, `_log`:** mean annual UCDP conflict deaths 2021-2025 in OTHER
  countries within 1,000 km of the capital (great-circle; World Bank capital coordinates,
  Taipei and Ramallah set by hand). It is not a rate: it measures how much war is close
  by, which national conflict deaths cannot show. Sensitivity radii 500 and 1,500 km are
  kept as `ind_conflict_nearby_{500,1500}km_log`. 200 of 209 rated places have it
  (territories without coordinates are missing). The Ukraine war dominates: Moldova,
  Russia, Belarus, Romania and Poland are near the top.
- All earlier columns, the indices and every earlier phase's inputs are unchanged.

