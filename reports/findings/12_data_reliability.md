# Extension 12: how reliable is the data?

Outputs: `12_reliability_coverage.csv`, `12_reliability_by_country.csv` (rating and every
issue per place), `12_reliability_issues.csv`; code `analysis/reliability.py`; notebook
`12_extensions.ipynb`. The site shows each place's rating and issues on its profile, in the
globe panel and in the leaderboard table.

## How each measure is produced

| Measure | Places with a value (of 209) | Years | How it is produced | Main weakness |
|---|---|---|---|---|
| Murder rate (UNODC, via World Bank) | 159 | 2013-2023 (median 2023) | Police or public-health records of intentional homicide | Missing or old where records are weak, often in conflict zones; police and health counts can differ |
| Road deaths (WHO, via World Bank) | 185 | 2013-2019 (almost all 2019) | WHO estimate: counted deaths where registration is complete, a statistical model elsewhere | Largely modeled in many lower-income countries; one global estimate year |
| War and conflict deaths (UCDP GED 26.1) | 201 | 2021-2025 mean | Every reported organized-violence event, coded from news and other reports | Undercounts where reporting is thin; good at separating zero from non-zero |
| Political stability, voice and accountability (World Bank WGI) | 201 | 2025 | Composite of expert and survey ratings | A judgment, with margins of error, not a count |
| Perceived danger (Gallup, Numbeo) | 163 | surveys 2023-2026 | Gallup: national household survey (about 1,000 people per country); Numbeo: self-selected online respondents | Numbeo skews urban and expatriate; 41 places have only one of the two |
| US deaths abroad (State Department) | 184 places with any death | 2002-2023 | Every reported non-natural death of a US citizen | Includes residents and dual nationals; small counts in many places |
| Tourism arrivals (UN Tourism, via World Bank) | 186 | 2015-2019 | Border or accommodation counts reported by each country | Definitions differ by country; 2020 dropped because of COVID |

## Rating rules (per place)

- **Major issues:** no murder rate from 2013 or later; a murder rate from 2017 or earlier;
  no road-death estimate; a road-death estimate far above every other country (the
  Dominican Republic, 65 per 100,000 against a next highest of 41); population under
  100,000 (a few deaths swing every per-100,000 rate); three or more of the five risk
  measures missing.
- **Minor issues:**
  - a murder rate from 2018-2019;
  - a road-death estimate older than 2019;
  - a modeled road-death estimate in a lower-income country;
  - population 100,000-1,000,000;
  - no perception survey, or only one;
  - a US cause-of-death mix resting on fewer than 30 deaths;
  - tourism figures older than 2019.
- **Ratings:**
  - **Low:** three or more measures missing, two major issues, or one major issue plus
    three or more minor ones.
  - **Medium:** one major issue or two or more minor ones.
  - **High:** everything else.

## Results

| Rating | Places |
|---|---|
| High | 90 |
| Medium | 79 |
| Low | 40 |

How often each issue occurs (places):

| Issue | Major | Minor |
|---|---|---|
| Murder rate | 66 (50 none since 2013, 16 from 2013-2017) | 11 (2018-2019) |
| Road deaths | 25 (24 none, 1 extreme outlier) | 76 (modeled in lower-income countries, or older) |
| Population | 15 under 100,000 | 30 under 1 million |
| Perceived danger | | 87 (46 none, 41 one source) |
| US cause-of-death mix | | 43 (under 30 deaths) |
| Tourism | | 17 (figure older than 2019) |
| Coverage | 16 (3+ of 5 measures missing) | |

**Low-rated places** are mostly small territories and island states (Anguilla, Aruba,
Bermuda, the Cayman Islands, Guadeloupe, Palau, Saint Kitts and Nevis, Tuvalu...),
countries at war or with collapsed record-keeping (Syria, Sudan, Yemen, DR Congo, Mali),
and a few others missing a recent murder rate along with other gaps (Burundi, Liberia,
Malawi, Laos, Eritrea, Guinea).

## Do the findings depend on the weak data?

The main results were re-run on the 169 places rated High or Medium (low-rated places
dropped):

- **The Middle East bias is unchanged** (mean gap vs. measured harm: Canada +0.68, US
  +0.79, UK +0.28; with all places +0.67, +0.74, +0.32).
- **The leaderboards barely move:** of the 15 most over-warned places only Burundi is
  rated Low, and of the 15 most under-warned only Liberia.
- **The roads-vs-terrorism imbalance is identical** (road: 47% of US deaths, 3-20% of
  warning text; terrorism and conflict: 7% of deaths, 21-51% of text).

So the headline findings do not rest on the least reliable figures. The places most
affected are individual profiles. Where a profile's figures are weak, the site says so
next to them.
