# Phase 1 findings: ingest and harmonize

Run date: 2026-11-30 (UTC). Raw files cached in `data/raw`, vintage in `data/raw/vintage.csv`,
per-country coverage in `data/interim/coverage_matrix.csv`, summary in `coverage_table.csv`,
unmatched names in `unmatched_names.csv`.

## Coverage (country universe = 217 World Bank economies, aggregates excluded)

| Source | Records | ISO3 matched | In universe | Share | Status |
|---|---|---|---|---|---|
| Canada advisories (JSON) | 230 | 228 | 212 | 97.7% | OK (generated 2026-11-27) |
| US advisories (RSS) | 218 | 214 | 205 | 94.5% | OK (feed 2026-11-30) |
| UK advisories (gov.uk API) | 226 | 224 | 206 | 94.9% | OK (226/226 pages) |
| US deaths abroad (HTML) | 0 | 0 | 0 | 0% | **BLOCKED (HTTP 403)** |
| UK consular, 2019-2024 annual | 1042 rows | 178 | 175 | 80.6% | OK |
| Homicide per 100k (VC.IHR.PSRC.P5) | 2132 obs | 186 | 186 | 85.7% | OK (WB updated 2026-11-11) |
| Road deaths per 100k (SH.STA.TRAF.P5) | 2319 obs | 190 | 190 | 87.6% | OK (WB updated 2026-11-11) |
| Political stability (WGI) | 3423 obs | 215 | 207 | 95.4% | OK (WB updated 2026-09-25) |
| Numbeo crime/safety | 148 | 148 | 147 | 67.7% | OK (2026 mid-year) |
| Gallup Law and Order | 0 | 0 | 0 | 0% | **MANUAL DROP NEEDED** |

Joint coverage: all 3 advisories 200; all 3 indicators 167; both 163; plus UK consular 151;
plus Numbeo 130. The modeling core (advisories + indicators) is ~163, inside the brief's
150-190 range.

## Notes and decisions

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

## Blocked: needs a manual drop

1. **US deaths of citizens abroad.** travel.state.gov returns 403 to scripts. Save the page
   (or its tables as CSV) into `data/raw/outcomes_us_deaths*.html|csv`; the fetcher picks it up.
2. **Gallup Law and Order.** PDF only. Drop a country-level CSV into
   `data/raw/perception_gallup*.csv`, one row per country with a first column of names.
