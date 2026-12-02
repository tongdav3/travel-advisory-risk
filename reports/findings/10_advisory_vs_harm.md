# Phase 10 findings: what kills travelers vs what the advisories write about

Outputs: tables `10_*.csv`; figure `10_mix.png` (in `notebooks/10_advisory_vs_harm.ipynb`).

## Design (normalization-free)

- **Harm mix:** how US citizens died in each country (State Department deaths-abroad
  archive, 2002-10 to 2023-06; Phase 2 cause classes), as shares of five fatal
  categories. Only places with at least 10 deaths in these categories: 101 places, 9,909
  deaths.
- **Text mix:** the share of an advisory's chunks (Phase 7, boilerplate removed) tagged
  with each category, over the chunks tagged with any of them. Each category maps to the
  matching Phase 7 label:

  | Category | US death causes | Advisory text label |
  |---|---|---|
  | road | road | road safety |
  | violence | homicide | crime |
  | terrorism / conflict | terrorism and conflict | terrorism or armed conflict (a chunk counts once) |
  | drowning | drowning | water safety |
  | disaster | disaster | natural hazard |

- Both are within-country compositions over the same categories, so **no traveler
  denominator is needed** and raw counts are never used as risk (CLAUDE.md). Suicide,
  drugs, other accidents and other transport have no advisory label and are left out.
  Kidnapping, detention and unrest are non-fatal risks with no death category.
- **Model-free check:** Canada and the UK file their text under topic headings, which
  give a second text mix without the zero-shot model.
- **Coverage:** Canada and the UK 100 places each, the US 79. 40 advisories (US 38, UK 2)
  mention none of the five, mostly short US level-1 texts. Pooled figures use the 77 places all three
  cover.

## Headline: road deaths get a fraction of the text, terrorism several times its share

Country means over the same 77 places (`10_pooled.csv`):

| | US deaths | Canada text | UK text | US text | Canada headings | UK headings |
|---|---|---|---|---|---|---|
| road | **46%** | 18% | 19% | 3% | 20% | 25% |
| violence | 21% | 31% | 26% | 40% | 39% | 32% |
| terrorism / conflict | **7%** | 21% | 29% | 50% | 15% | 21% |
| drowning | 24% | 9% | 8% | 1% | 6% | 5% |
| disaster | 3% | 21% | 18% | 6% | 21% | 18% |

Text share / death share (1 = proportional):

| | Canada | UK | US |
|---|---|---|---|
| road | 0.40 | 0.42 | 0.07 |
| drowning | 0.36 | 0.33 | 0.04 |
| violence | 1.5 | 1.3 | 1.9 |
| terrorism / conflict | **3.1** | **4.2** | **7.2** |
| disaster | 8.2 | 7.0 | 2.6 |

**Per unit of share of deaths, terrorism and conflict get about 8x (Canada), 10x (UK)
and 98x (US) the text road gets.** The issuers' own headings, with no model involved,
give 5x (Canada) and 6x (UK). Road crashes and drowning are 70% of these deaths and
receive 27% of Canada's and the UK's text and 4% of the US's. Terrorism and conflict, 7% of deaths, receive 21-50%. The US
advisories, which are short security summaries, barely mention roads or water at all.

## Within each country (`10_dominance.csv`)

| | Canada | UK | US |
|---|---|---|---|
| Places where road deaths > terrorism/conflict deaths | 91 of 100 | 91 of 100 | 71 of 79 |
| ... of those, text gives terrorism/conflict more than road | 32 | 36 | 43 |
| Places where terrorism/conflict deaths > road deaths | 9 | 9 | 8 |
| ... of those, text gives road more | 2 | 1 | 0 |

The reversal runs one way. Where deaths are mostly road, a third (Canada, UK) to 60%
(US) of the advisories still put terrorism or conflict ahead of roads. Where deaths are
mostly terrorism or conflict, the text almost never puts roads first. **Road is the most
under-weighted category in 68 of 100 Canadian, 62 of 100 UK and 56 of 79 US advisories**
(`10_distance.csv`).

Examples (US deaths in the five categories vs text, road / terrorism-conflict):

- **Thailand:** 68% road / 1% terrorism-conflict of 289 deaths. Text: Canada 11% / 26%,
  UK 11% / 33%, US 0% / 100%.
- **India:** 71% / 4% of 134 deaths. Text: Canada 13% / 23%, UK 16% / 40%, US 0% / 50%.
- **France:** 58% road and 27% drowning of 52 deaths, 8% terrorism-conflict. Text: road
  0-15%, terrorism-conflict 10-50%.
- **Turkey:** 40% / 4%. Text: terrorism-conflict 38-100%.
- **Israel** is the counter-case: 38% of deaths are terrorism or conflict, and the text
  gives it 64-100%.

## Across countries: does the text follow the mix? (`10_tracking.csv`, Spearman)

| | Canada | UK | US |
|---|---|---|---|
| terrorism / conflict | **0.70** | **0.66** | **0.64** |
| drowning | 0.42 | 0.31 | 0.13 (ns) |
| violence | 0.23 | 0.15 (ns) | -0.02 (ns) |
| disaster | 0.20 | 0.26 | -0.08 (ns) |
| road | -0.12 (ns) | 0.19 (ns) | -0.12 (ns) |

The text tracks *where* terrorism and conflict kill Americans closely. It does not track
where roads kill them: the road share of text is unrelated to the road share of deaths
for all three issuers.

## The rating vs the death mix (`10_rating_vs_mix.csv`, 99 rated places)

Each issuer's level rises with the terrorism/conflict share of deaths (rho 0.52-0.58) and
the violence share (0.25-0.36). It falls with the drowning share (-0.30 to -0.42) and the
road share (-0.10 to -0.27). **Caution: shares are compositional.** Where violent deaths
are rare, accidents make up most of the mix by construction, so the negative road and
drowning correlations partly just restate that calm places are rated low. The
per-100k evidence that ratings do not respond to road deaths is in Phases 7-9.

## Robustness (`10_robustness.csv`; each issuer's full coverage, so the main numbers differ slightly from the 77-place pool)

Terrorism/conflict ratio divided by road ratio:

| | Main | Thresholds -0.1 | Thresholds +0.1 | >= 30 deaths | 2018-2023 deaths | Headings |
|---|---|---|---|---|---|---|
| Canada | 9.8 | 9.6 | 9.8 | 8.1 | 17.3 | 6.9 |
| UK | 12.6 | 11.5 | 12.8 | 10.4 | 26.5 | 7.0 |
| US | 103 | 96 | 95 | 77 | 101 | - |

The imbalance holds in every variant (at least 6.9x) and grows in the recent window.
Road and drowning stay at or below 0.53 everywhere. **Disaster's ratio depends on the model
threshold** (Canada 8.7 -> 1.4 at +0.1), matching Phase 7's warning that natural-hazard
emphasis is unstable. The headings confirm it, though (8.1 Canada, 7.0 UK): advisories
write far more about hurricanes and earthquakes than they kill Americans.

**Boilerplate removal works against the headline.** With the template text kept,
Canada's road share by headings falls from 20% to 17% (UK 30% to 26%), and the UK's
terrorism/conflict share rises from 20% to 29% (its standard terrorism sentence). The
reported gap is the conservative version.

## Supplementary: the UK's own consular cases vs UK text (`10_uk_consular.csv`)

Across 133 places, the crime-victim share of UK consular cases and the detention share
track the UK's crime and detention emphasis only weakly (rho 0.18 and 0.17, p 0.03-0.05).
The UK writes about what it handles, but loosely.

## Do the advisories discount risks that fall on locals rather than travelers? (added 2026-12-01)

One explanation for under-rating is that issuers rate risk to travelers and discount
danger that mostly falls on locals (gang homicide, local traffic). If so, local danger
should show up less in how travelers are harmed, and ratings should follow traveler-side
harm. `10_exposure_*.csv` tests both.

**1. Local danger does reach travelers.**

| Local rate (per 100k) | Traveler-side measure | rho |
|---|---|---|
| homicide | US deaths: violence share | **+0.42** |
| homicide | UK consular cases: crime-victim share | **+0.44** |
| conflict | US deaths: terrorism/conflict share | **+0.55** |
| road deaths | US deaths: road share | -0.10 (ns) |

Road is the largest killer of Americans almost regardless of the local rate, so roads are
a traveler risk everywhere. In the most under-rated high-crime places, violence makes up
a large share of US deaths: Colombia 65%, Guatemala 56%, Honduras 53%, El Salvador 40%,
Mexico 39%. The median place is 13% (in the five-category mix).

**2. The ratings ignore traveler-side violence too.** Partial Spearman of each level
with traveler-side harm, holding political stability fixed:

| Traveler-side harm | Canada | US | UK |
|---|---|---|---|
| US deaths: terrorism/conflict share | **+0.26** | **+0.30** | +0.11 |
| US deaths: violence share | +0.03 | +0.20 (p 0.05) | +0.10 |
| UK consular: crime-victim share | -0.06 | +0.03 | -0.00 |
| US deaths: road share | -0.18 | **-0.27** | -0.03 |

Phase 9's harm residuals are also unrelated to the US violence share (|rho| <= 0.13).
Under-rated places are not places where travelers are spared.

**Reading:** the locals-vs-travelers explanation does not hold for crime or roads. The
ratings respond to traveler-side *terrorism and conflict* deaths, but not to
traveler-side violent crime. **They price the kind of risk, not who bears it.** Risks
aimed at foreigners, or that the government must manage itself (detention, kidnapping,
war, terrorism; Phase 9), drive levels. Everyday risks become advice: crime gets more text
than its share of deaths (1.3-1.9x) without moving levels, and roads and drowning are
under-weighted in both. A "compared with home" baseline does not fit either. The UK has
the lowest road-death rate at home (about 2.6 per 100k) yet responds to roads least.
Caveat: US deaths include residents and dual nationals, who are exposed more like locals.
The UK consular share, the second check, gives the same answer.

## Caveats

- **The deaths are US citizens of all kinds, residents included,** and cover non-natural
  causes only. Countries where many Americans live or holiday (Mexico: 3,570 deaths)
  dominate death-weighted totals, so the pooled figures weight every country equally.
- **"Violence" text is the crime label,** which includes petty theft and scams, so text
  violence is inflated relative to homicide. Terrorism/conflict text includes landmines
  and military tension, which are not deaths.
- **Text share measures attention, not adequacy.** Advisories may rightly weight
  severity, novelty and what travelers can control, not only frequency, and road safety
  advice is often short. The finding is that the attention is far from proportional to
  what kills Americans abroad, and that it does not even follow where roads kill them.
- **Short US advisories make the US text mix noisy** (a few chunks per place); its
  per-country distances are the least reliable.

## Rerun, December 2026

The US cause-of-death mix and the advisory text tags are unchanged, so every composition
result is identical:
- pooled shares (`10_pooled.csv`), dominance ratios, tracking, rating vs mix;
- robustness, distance, and the UK consular check.

**The headline stands:** road crashes and drowning are 70% of the US deaths compared and
get 27% (Canada, UK) and 4% (US) of the text; terrorism and conflict are 7% of the deaths
and get 21-50% of the text.

Only the locals-vs-travelers check uses the updated measures (`10_exposure_*.csv`):

| Local rate (updated) | Traveler side | rho old | rho new |
|---|---|---|---|
| Homicide (log; WHO fills, n 88 -> 97) | Violence share of US deaths | 0.42 | 0.41 |
| Homicide | UK crime-victim share (n 118 -> 132) | 0.44 | 0.43 |
| Conflict (recency-weighted) | Terrorism/conflict share | 0.55 | 0.56 |
| Road deaths (WHO 2023) | Road share of US deaths | -0.10 (p 0.34) | **-0.30 (p 0.004)** |

- **Local homicide and conflict still reach travelers.** That finding is unchanged.
- **Local road danger does not show up as a larger road share of US deaths; on the WHO
  2023 estimates, if anything it shows up as a smaller one.**
  - The road share of US deaths is roughly flat (about 0.3) across countries.
  - Countries with deadlier roads tend to be poorer, where violence and conflict take a
    larger share of US deaths. Shares are compositional, so this pushes the road share
    down.
  - This matches the Phase 6 rerun, where the road-danger kind no longer validates on US
    road shares.
  - It does not weaken the roads-vs-text imbalance, which is about the pooled mix:
    roads are the largest single cause of US deaths everywhere, whatever the local rate.
- Residual vs traveler-side harm (does over- or under-rating follow what hits
  travelers?) stays about zero for every issuer (|rho| <= 0.09).
