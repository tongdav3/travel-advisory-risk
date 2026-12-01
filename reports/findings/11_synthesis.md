# Do travel advisories match the risks travelers face? Findings summary

Canada, the US and the UK rate 209 places in common. This project compared those ratings,
and the text behind them, with measured risk: homicide, road and conflict deaths per
100k, perceived danger, and how Americans and Britons actually come to harm abroad.
Ratings and advisory text were collected in November 2026; the data windows are in each
phase note.

## The short answer

- **The ratings track political risk and war, not the dangers that most often harm
  travelers.** A single expert governance rating (WGI political stability) predicts each
  issuer's level as well as the whole measured-risk profile (QWK 0.68-0.72). Once it is
  known, homicide, road deaths and perceived danger add nothing.
- **Roads and drowning are the blind spot.** Across the 77 countries all three issuers
  cover, road crashes and drowning are 70% of the fatal US deaths abroad in the five
  categories compared (Phase 10). They get 27% of Canada's and the UK's advisory text and
  4% of the US's. Terrorism and conflict, 7% of those deaths, get 21-50% of the text.
- **The pattern is by kind of risk, not by who bears it.** Local homicide does reach
  travelers: violence makes up 39-65% of US deaths in Mexico, Colombia, Honduras and
  Guatemala, against 13% in the median place. Yet ratings ignore traveler-side violent
  crime, while they do respond to traveler-side terrorism and conflict. Levels signal
  risks aimed at foreigners or ones the government must manage itself (detention, war,
  terrorism, evacuation). Everyday risks are left to the text, and even there roads and
  drowning are under-covered.
- **Canada and the US agree closely; the UK is the outlier and more lenient**, partly
  because of how its scale is built.

## By objective

**1. Data.** 209 places rated by all three issuers. Measures: UNODC homicide, WHO road
deaths, UCDP conflict deaths (all per 100k), WGI political stability and voice &
accountability, Gallup and Numbeo perception, 16,081 US deaths abroad (2002-2023), and
UK consular cases (2019-2024). Everything is joined on ISO3, raw downloads are cached and
their vintage logged. No per-visit normalization: there is no reliable traveler
denominator, so raw counts are used only as within-country composition (Phases 1-3).

**2. Do the governments agree?** (Phase 4) Canada-US quadratic kappa **0.89**; Canada-UK
0.64, US-UK 0.56; three-way Fleiss 0.44. The UK is lower than Canada in 38% of shared
places and higher in 2%. Part of this is structural: the UK scale has no national
"caution" tier and scores partial war-zone warnings as 1.

**3. Two axes, never blended.** (Phase 5) Serious counted harm and perceived danger are
related (rho 0.73) but distinct. Each rating tracks the serious axis (rho 0.48-0.53) more
than the perceived one (0.29-0.43), and political stability most of all (-0.70 to -0.75).

**4. Rated above or below what the data supports.** (Phase 9; out-of-fold, two models)

- **Above measured harm:**
  - *Risk outside both measured axes:* Belarus, North Korea, Russia, Cuba.
  - *Explained by political instability:* Iran, Libya.
  - *The Gulf (Canada/US only):* Kuwait, Oman, Bahrain, UAE, Qatar. The UK rates them 0,
    in line with the evidence.
- **Below measured harm:** Viet Nam, Mexico, Mozambique, Mongolia, Zambia (roads, plus
  Mexico's cartel conflict), Ethiopia (conflict), and Thailand for the US.
- **Systematic bias:** all three issuers rate the Middle East and North Africa above its
  measured harm (+0.3 to +0.7 levels). For Canada and the US the gap survives political
  stability and voice & accountability.
- **Model-dependent:** the Dominican Republic's under-rating depends on extrapolating its
  extreme road-death rate (64.6 per 100k), so it is not counted.

**5. Kinds of danger.** (Phase 6) Five archetypes: low risk, middling, road danger,
violent crime, armed conflict. All three issuers rate armed-conflict places 1.1-1.8 levels
above middling ones. Road-danger and violent-crime places get roughly middling ratings,
at most half a level higher and mostly within noise. One label hides these kinds of
danger.

**6. What the advisories emphasize vs what harms travelers.** (Phases 7, 10)
- **Crime text follows measured homicide** (rho 0.39-0.46) while the levels do not. The
  information is in the text but not in the rating.
- **Armed conflict is where text, data and rating line up** (0.55-0.68).
- **Roads:** Canada's road text tracks road deaths (0.52). The US barely writes about
  roads (1% of its text).
- **Over-weighting:** per unit of share of US deaths, terrorism/conflict gets about 8x
  (Canada), 10x (UK) and 98x (US) the text roads get. The issuers' own headings, with no
  model involved, give 5-6x. This holds under every robustness check (at least 6.9x).

**7. Dashboard.** `streamlit run src/travel_risk/viz/dashboard.py`. Pick a country to
see its three ratings, its place on the two axes, its measured profile, the level the
evidence supports, and how Americans died there against what the advisories write about.
Plus a divergence map and list, and the archetype map.

## Why the gap exists (Phases 9-10)

- **Authoritarian legal risk** (wrongful detention, arbitrary enforcement) raises ratings
  0.6-0.8 levels beyond the data. WGI voice & accountability captures part of it: it
  carries as much weight as political stability.
- **The Gulf ratings reflect a threat of strikes against those states,** which no death
  count, national or nearby, measures. This is an issuer judgment the data cannot test.
- **Localization:** 10 of Canada's 15 most under-rated places carry a regional advisory.
  The danger is placed in a region, and a national rating understates it.
- **Not explained by** exposure (locals vs travelers, tested above) or a "compared with
  home" baseline. The UK has the lowest road-death rate at home yet responds to roads
  least.

## What holds up, and what does not

**Robust:**
- Political stability dominates (ablation, coefficients, both model families).
- The roads-vs-terrorism text imbalance (every variant, including model-free headings).
- Canada-US agreement and UK leniency.
- The Middle East bias, against harm and against stability.

**Within noise or model-dependent:**
- XGBoost vs ordinal logit, Optuna tuning, adding income and region (all within noise).
- The Dominican Republic and Palestine flags (model-dependent).
- The US low-income bias (straddles zero).
- Natural-hazard and detention text emphasis (unstable across thresholds).

## Limitations

- **No traveler denominators.** By design there are no per-visit risk rates. Composition
  shares need no denominator, but they are compositional: a rise in one share lowers the
  others.
- **US deaths include residents and dual nationals,** who are exposed more like locals;
  UK consular data is the second check.
- **Expert indices** (political stability, voice & accountability) are judgments of the
  same kind as an advisory, so part of their predictive power may be shared judgment
  rather than cause.
- **Missing risks.** Detention, hostility to the issuing state, targeted strikes and
  sub-national risk have no global per-100k measure. Health is out of scope; it
  correlates with US ratings only (+0.23 levels).
- **Timing.** Ratings are a November 2026 snapshot, while the measures are multi-year
  (conflict 2021-2025, homicide latest within 10 years). Recent shocks reach the ratings
  first.
- **Text tags.** The zero-shot tagger is imperfect (test macro-F1 0.73 against headings,
  0.67 against US tags). Armed conflict is its weakest label.
- **Small n.** About 200 places; 16 territories lack enough data to be judged.

## Where things are

One note per phase in `reports/findings/` (01-10) with its tables, and one notebook per
phase in `notebooks/`. Logic lives in `src/travel_risk/`, settings in
`config/config.yaml`.
