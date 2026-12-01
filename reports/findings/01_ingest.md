# Phase 1 findings: ingest and harmonize

Run date: 2026-11-30 (UTC). Raw files cached in `data/raw`, vintage in `data/raw/vintage.csv`,
per-country coverage in `data/interim/coverage_matrix.csv`, summary in `coverage_table.csv`,
unmatched names in `unmatched_names.csv`.

## Coverage (country universe = 217 World Bank economies, aggregates excluded)

| Source | Records | ISO3 matched | In universe | Share | Status |
|---|---|---|---|---|---|
| Canada advisories (JSON) | 230 | 228 | 212 | 97.7% | OK (generated 2026-11-27) |
| US advisories (RSS) | 217 (Tonga duplicate removed) | 214 | 205 | 94.5% | OK (feed 2026-11-30) |
| UK advisories (gov.uk API) | 226 | 224 | 206 | 94.9% | OK (226/226 pages) |
| US deaths abroad (manual xlsx; web 403) | 16,081 deaths | 190 | 185 | 85.3% | MANUAL (2002-10 to 2023-06) |
| UK consular, 2019-2024 annual | 60,847 long rows (year x place x category) | 178 | 175 | 80.6% | OK |
| Homicide per 100k (VC.IHR.PSRC.P5) | 1,790 obs | 186 | 186 | 85.7% | OK (WB updated 2026-11-11) |
| Road deaths per 100k (SH.STA.TRAF.P5) | 1,839 obs | 190 | 190 | 87.6% | OK (WB updated 2026-11-11) |
| Political stability (WGI) | 3,423 obs | 215 | 207 | 95.4% | OK (WB updated 2026-09-25) |
| Voice and accountability (WGI; added 2026-12-01, see Phase 9) | 3,382 obs | 215 | 207 | 95.4% | OK (WB updated 2026-09-25) |
| Numbeo crime index | 148 | 148 | 147 | 67.7% | OK (2026 mid-year) |
| Gallup Law and Order (manual csv) | 424 country-years (148 places) | 147 | 146 | 67.3% | MANUAL (surveys 2023-2025) |

Counts are after the audit below (aggregates removed, duplicates dropped, UK consular in
long form) and match `coverage_table.csv`.

Joint coverage: all 3 advisories 200; all 3 indicators 167; both 163; plus UK consular 151;
plus Numbeo 130; plus US deaths 151; plus Gallup 125; plus US deaths and Gallup 124;
everything together 115. The modeling core (advisories + indicators) is ~163 here, and 150 after Phase 2's homicide
recency cutoff, inside the brief's 150-190 range.

## Notes and decisions

- **Added 2026-12-01 (after Phase 9's omitted-factor check):** WGI voice and accountability
  (`GOV_WGI_VA.EST`, same API and source as political stability), capital coordinates in
  the World Bank country metadata, and an event-level slice of UCDP GED 2021-2025
  (`indicators_ucdp_ged_events.csv`: 121,587 events with coordinates) for the regional
  spillover measure. Existing raw files were re-read from cache and are byte-identical.

- **WGI code.** `PV.EST` is rejected by the World Bank API; the working code is
  `GOV_WGI_PV.EST` with `source=3`. Config updated. Some WGI rows have a blank ISO3
  (territories), so they are name-mapped.
- **Self-ratings are structurally missing.** Each government does not rate itself (Canada has
  no CAN, the US no USA, the UK no GBR). This is expected, not a data gap.
- **Unmatched names (8, all logged):** Azores and Canary Islands (Canada, sub-national);
  "Cook Islands, Tokelau and Niue" and "St Martin and St Barthelemy" (UK, multi-territory);
  "French West Indies" and "Saba and Sint Eustatius" (US); "Netherlands Antilles" (WGI,
  defunct); "Jerusalem (Country)" (UK consular reports Jerusalem separately).
- **Many-to-one and one-to-many (decided 2026-11-30, applied in Phase 2):**
  - US rates Gaza (Level 4) and the West Bank (Level 3) separately; both map to PSE.
    **Decision:** PSE takes the stricter (maximum) US level.
  - Canada publishes one "Israel and Palestine" advisory; it maps to ISR only, so Canada
    has no PSE row. **Decision:** apply the combined advisory to both ISR and PSE.
  - US Tonga appears twice with identical ratings (harmless duplicate; deduplicate).
- **UK consular categories change across years.** 2019 uses a detailed taxonomy
  ("Arrest/Detention > Drugs", ...); 2023-2024 use broad categories (Deaths, Restriction of
  Freedom, Victim of Crime, ...). Harmonizing them and treating `<5` as censored is Phase 2.
- **World Bank aggregates** (income groups returned with blank ISO3) are excluded by name.
- **Environment.** lxml has no Python 3.14 wheel on Windows; parsing uses the stdlib XML
  parser and BeautifulSoup's `html.parser`. No functional loss so far.

## Manual drops (received 2026-11-30)

Both blocked sources were supplied by hand and are now ingested.

| Source | Records | ISO3 matched | In universe | Share |
|---|---|---|---|---|
| US deaths abroad (`outcomes_us_deaths.xlsx`) | 16,081 deaths | 190 | 185 | 85.3% |
| Gallup Law and Order (`perception_gallup.csv`) | 148 countries | 147 | 146 | 67.3% |

### US deaths of US citizens abroad

- **What it is.** One row per death (identical rows = several deaths in one incident; kept).
  Two sheets: an archive of 15,549 deaths, Oct 2002 to Dec 2022 (Date, Location, Cause),
  and a "2023 Jan-June" release of 532 (adds an explicit COUNTRY column). No overlap.
  So it is the stitched long archive, not just the web page's rolling 3-year window, and it
  **ends June 2023**, about 3.5 years before the advisory snapshot (Nov 2026).
- **Country resolution.** The archive is grouped by reporting embassy, not country, so
  neighbours interleave (Barbados with the Eastern Caribbean, Israel with Gaza and the West
  Bank). About a third of rows name only a city or an address. Resolution, in order: country
  parsed from the string (10,706); city learned from other rows (2,412); nearest resolved rows
  above and below agree (1,882); ISO 3166-2 province name that agrees with a neighbour (178);
  explicit country column (528). **Unresolved: 375 (2.3%)**, logged in `unmatched_names.csv`.
- **Validation.** Hiding the country on 20% of known rows (5 seeds) and re-resolving:
  block 99.2%, city 98.5%, subdivision 97.5% correct. An unguarded gazetteer step was
  rejected (it sent "Murcia - Negros Occ." to Spain and Iceland's "Northern Region" to Malawi).
- **Unresolved deaths cluster in recent years** (2022: 158 of 616, 26%), because 2022
  entries are street addresses. A recent-only window is therefore both thinner and less
  complete.
- **Window choice for Phase 10 (cause mix, share-based):**

  | Window | Deaths | Countries | >=10 deaths | >=30 deaths | Unresolved |
  |---|---|---|---|---|---|
  | 2002-2023 | 16,081 | 190 | 119 | 76 | 2.3% |
  | 2018-2023 | 3,406 | 141 | 54 | 23 | 5.6% |
  | 2020-2023 | 2,032 | 127 | 35 | 10 | 8.0% |

  A 3-year window supports a cause mix for only ~35 countries. **Decision (2026-11-30):**
  the full archive is the primary mix, 2018-2023 is a recency sensitivity check, and
  countries with fewer than 10 deaths in a window get no mix (config
  `sources.outcomes.us_deaths.window`).
- **Cause labels are messy:** ~120 spellings ("Veh. Accid-Auto", "Vehicle Accident - Auto",
  "Drowning-OCEAN", "Homocide"). They collapse into ~12 classes (road, homicide, terrorism and
  conflict, suicide, drowning, drug-related, air, maritime, disaster, other accident, unknown).
  Harmonizing is Phase 2.

### Gallup Law and Order Index

- **What it is.** Composite 0-100 from four World Poll items (safe walking alone at night,
  confidence in local police, theft in past 12 months, assault/mugging in past 12 months);
  higher = more secure, so the sign is opposite to risk. Adults 15+, ~1,000 per country.
- **Years.** Columns are report editions; `LOI_2024/2025/2026` hold survey years
  2023/2024/2025 (140/144/140 countries, matching Gallup's stated counts). Stored long with
  both `report_year` and `survey_year`.
- **Stable within country:** median year-to-year change 1 point; the one large move is China
  (93 -> 76 between the 2024 and 2025 surveys).
- **Northern Cyprus** is reported separately; the crosswalk had silently folded it into Cyprus
  (CYP), creating a duplicate. It is now a deliberate non-match and is logged.
- **Gap: no male/female split and no item-level scores.** The file holds only the composite,
  so the "safe walking" and "police confidence" items cannot come from it. The male/female
  comparison (former objective 7) was dropped on 2026-11-30 for lack of sex-split data.

### Crosswalk fixes found while checking these files

- Unknown 3-letter strings were echoed back as codes (the Yemeni city "Ibb" became an
  "ISO3"). Output is now validated against the real ISO3 list.
- "Northern Cyprus" no longer collapses onto CYP; "Northern Ireland" maps to GBR.
  Both are covered by tests in `tests/test_crosswalk.py`.

## Audit of the scripted sources (2026-11-30)

Every tidy file in `data/raw` now carries an `iso3` column, attached and logged when it is
written; the coverage table reads those columns. Read tidy files with
`ingest.read_tidy(source)`. Fixes made:

- **Canada.** Namibia's code "NA" was read back by pandas as missing. `read_tidy` now
  keeps it. The single "Israel and Palestine" advisory still maps to ISR here; copying it to
  PSE is the Phase 2 decision already recorded above.
- **US risk tags rebuilt.** Taking every bold word in the opening paragraph produced about
  300 "tags", including country names, HTML entities, fragments ("rbitrary") and
  comma-joined lists. Tags now come from a controlled vocabulary matched on the
  "due to ..." clause (`US_RISK_TAGS`): crime 91, terrorism 70, unrest 62, health 48,
  kidnapping 34, landmines/UXO 25, other 24, armed conflict 16, wrongful detention 8,
  natural disaster 8. The clause text is kept as `risk_clause`. Untagged: 83 Level-1
  countries (expected) and Mali (Level 4 "for any reason", no named risks). Inline tags
  that split words ("a<b>rbitrary", "Mal<b>i") are now removed before matching.
- **US Tonga duplicate removed** (same level and date, old and new URL): 217 rows.
- **UK consular reshaped to long form** (`outcomes_uk_consular_long.csv`: year, name,
  category_raw, value_raw, count, censored). The wide union of six years' categories had
  turned counts into floats. Fixed along the way:
  - 2022's real header sits under a row of column numbers; header detection now requires
    text labels. The 2022 file had been read with numbers as category names.
  - "(Country)" suffixes stripped (Anguilla, Bahrain, Jerusalem, ...).
  - "Total" rows (2023, 2024) dropped.
  - `<5` -> `censored=True`, count missing; `#N/A` (10 cells, 2019-2020) -> missing, not 0.
  - Categories: 79-82 detailed ones in 2019-2022, 14 broad ones in 2023-2024 (the rebase).
    Censored share roughly doubles after the rebase (12-14% -> 23-24%).
- **World Bank aggregates removed from the tidy indicator files**, not just from coverage
  (income groups arrive with a blank ISO3).
- **Numbeo Safety Index dropped.** It is exactly 100 - Crime Index for every country, so it
  is one measure. Keeping both would double-count it on the perception axis.
- **Indicator recency varies (for Phase 2).** Latest homicide year: 2023 for 101
  countries, 2015 for 35, and 2010-2014 for 23. Road deaths: 2019 for nearly all (WHO
  estimates). WGI: 2025. Phase 2 must choose a staleness cutoff for "latest value".
- **Source-code hygiene.** A stray backspace and literal Unicode characters in
  `ingest.py` were replaced with explicit escapes (they had silently disabled one regex).

## Addendum (2026-11-30): UCDP conflict events and population

Added after Phase 3 showed the ratings track the WGI political stability index, which is
itself a composite of expert risk ratings. An objective counted measure was needed.

| Source | Records | ISO3 matched | In universe | Share | Status |
|---|---|---|---|---|---|
| UCDP GED 26.1 (events 1989-2025) | 417,968 events -> 4,055 country-year-type rows | 127 | 127 | 58.5% (others = true zero) | OK |
| World Bank population (SP.POP.TOTL) | 3,472 obs | 217 | 217 | 100% | OK |

- GED is downloaded as one 39 MB zip (cached in data/raw) and summed to country x year x
  violence type (state-based, non-state, one-sided). It replaces the World Bank
  battle-deaths series (VC.BTL.DETH), which is the same UCDP source but covers only
  state-based battles and has no location detail.
- UCDP's historical names ("Yemen (North Yemen)", "Russia (Soviet Union)", "DR Congo
  (Zaire)") all map correctly; checked by hand.
- GED files Gaza and West Bank events under Israel; they are reassigned to Palestine using
  the event's first-level region (adm_1).

## Update, December 2026: sources added for the rerun

All are cached in `data/raw`, with vintage logged in `data/raw/vintage.csv`.

| Source | Function | Coverage | Use |
|---|---|---|---|
| UCDP Candidate 26.01.26.09 + 26.0.10 | `fetch_conflict_candidate` | Jan-Oct 2026, provisional | Recent conflict (with final GED 2021-2025) |
| WHO GHO `VIOLENCE_HOMICIDERATE` | `fetch_who` | 185 countries, 2000-2021, modelled | Fills missing/stale UNODC homicide |
| WHO GHO `RS_198` | `fetch_who` | 185 countries, 2000-2023, modelled | Road deaths (replaces the World Bank copy, which stops in 2019) |
| INFORM Risk Index Mid 2026 v0.7.3 (EU JRC) | `fetch_inform` | 191 countries | Natural-hazard exposure, context only |

**Checks against the current data (209 rated places):**

- **Homicide.** WHO has an estimate for 181 places, and fills 34 of the 50 with no UNODC
  figure since 2013. 16 more places have a UNODC figure from 2017 or earlier. Where both
  exist, Spearman is 0.84, but WHO runs higher (median ratio WHO/UNODC 1.29). Raw WHO
  fills would therefore be biased upward relative to UNODC-based places.
- **Road deaths.** WHO covers 181 places, all with 2023 values; the 4 others keep the
  World Bank 2019 value. Spearman against the old 2019 values is only 0.73, because WHO
  revised its model for the 2023 Global status report.
  - Large drops: Dominican Republic -34 per 100k (64.6 -> 30.8, which removes the extreme
    outlier behind its Phase 9 flag), Venezuela -29, Cameroon -25.
  - Large rises: Micronesia +36, North Korea +30, Haiti +23.
- **INFORM natural-hazard score.** Covers 188 places.
- **UK consular data.** Nothing newer than 2024 has been published.
- **US deaths abroad.** travel.state.gov blocks scripted downloads, and its current file
  is titled "...2023.xlsx". It needs a manual drop to check whether it is newer than the
  archive used.
