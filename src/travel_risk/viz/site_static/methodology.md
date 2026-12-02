## How the project works

**The question:** do the travel warnings from Canada, the US and the UK match the dangers
travelers actually face?

**The approach:** take every place all three governments rate (209 of them), put their
warnings on one scale, and set them against what can be measured: how often people die
from murder, road crashes and war, how unsafe people say a place feels, and how travelers
have actually died there. Then ask where the warnings and the data line up, where they
don't, and why.

**One rule throughout:** danger is kept as two separate things, never blended into one
score. One is *serious harm*: deaths that can be counted. The other is *perceived danger*:
how unsafe a place feels. A place can be high on one and low on the other.

The work was done in eleven steps (phases), followed by three follow-up checks. Each is
described below: what was done, how, and what it found. The code and the full technical
notes for each phase are in the
[project repository](https://github.com/tongdav3/travel-advisory-risk).

## What changed in December 2026

The whole analysis was re-run to bring the measured data closer to the warnings, which
date from November 2026:

- **War deaths now run to October 2026.** They include UCDP's provisional monthly data for
  2026, and recent months count more than older ones, so new wars are not diluted and
  ended ones fade.
- **Murder rates fill the gaps.** Where no recent official figure exists, a World Health
  Organization model estimate is used, scaled to match the official figures. Places with
  no murder rate fall from 50 to 16.
- **Road deaths are WHO's 2023 estimates**, up from 2019. WHO revised its method, and some
  places moved a lot: the Dominican Republic fell from 65 to 31 deaths per 100,000.
- **New context data:**
  - each government's strictest regional warning;
  - when each advisory was last updated;
  - what each government's citizens need to enter;
  - natural-hazard exposure.

**What changed in the results:**
- Iran is no longer warned more than its data suggest: its 2025-26 violence now counts.
  Vietnam, the Dominican Republic and Mozambique are no longer clearly warned less.
- Warnings follow war more closely than the first version showed.
- Canada and the US now measurably rate violent-crime and road-danger places a little
  higher than ordinary ones.
- The main findings hold: warnings track political instability and war far more than the
  everyday dangers that most often kill travelers, and the Middle East is warned more than
  its measured dangers support.

## Words used on this site

| Term | Meaning |
|---|---|
| **Warning level (0-3)** | Each government's warning on one common scale: 0 = normal precautions, 1 = extra caution, 2 = avoid non-essential travel, 3 = do not travel. |
| **Measured harm** | Deaths per 100,000 people a year from murder, road crashes, and war and political violence. |
| **Perceived danger** | How unsafe people say a place feels, from surveys. |
| **Expected level** | The warning level a place "should" get from its measured harm, judging by how the same government rates every other place. |
| **Warned more / less** | The actual level minus the expected level. +0.5 means warned half a level more than the data suggest. |
| **Kind of danger** | A group of places with the same main danger (road crashes, violent crime, war...). |
| **Correlation** | How closely two things rise and fall together, from 0 (unrelated) to 1 (in lockstep). A negative value means one rises as the other falls. |
| **95% range** | The range the true value very likely lies in, given the uncertainty from having only about 200 places. If it includes zero, the effect may be chance. |
| **Within noise** | A difference too small to tell apart from chance. |

### Phase 1 - Collect and match the data

**What:** downloaded every source listed on the *Sources* page:
- the three governments' advisories (collected November 2026);
- murder rates (UN Office on Drugs and Crime, with World Health Organization estimates);
- road deaths (WHO);
- war and political-violence deaths (Uppsala Conflict Data Program, to October 2026);
- governance scores (World Bank);
- perceived safety (Gallup and Numbeo);
- 16,081 deaths of US citizens abroad (2002-2023) and UK consular cases (2019-2024);
- for context: tourism, natural-hazard exposure (EU INFORM index) and visa requirements.

**How:** every source names countries differently ("Viet Nam", "Vietnam", "Socialist
Republic of Vietnam"), so all were matched on a standard three-letter country code. Any
name that failed to match was logged and fixed by hand, never silently dropped. Every
download is saved with the date it was fetched, so results can be reproduced.

### Phase 2 - Put everything on one scale

**Warning levels.** The three governments use different scales, so each was mapped to a
common 0-3 level:

| Level | Canada | US | UK |
|---|---|---|---|
| 0 | Take normal security precautions | Level 1: exercise normal precautions | No warning |
| 1 | Exercise a high degree of caution | Level 2: exercise increased caution | Warnings for parts of the country |
| 2 | Avoid non-essential travel | Level 3: reconsider travel | Against all but essential travel (whole country) |
| 3 | Avoid all travel | Level 4: do not travel | Against all travel (whole country) |

The UK scale works differently. It has no general "take extra care" level, so places
Canada and the US rate 1 often get UK 0. And a UK warning for *part* of a country counts as
level 1 even if that part covers most of a war zone. Both make the UK look more lenient
than it may be. To check this, each government's *strictest* warning anywhere in a
country (national or regional) is also recorded.

**Measures:**
- **Murder rate:** the official UN figure when it is from 2018 or later. Otherwise WHO's
  model estimate, scaled to match the official figures (WHO's estimates run about 30%
  higher where both exist).
- **Road deaths:** WHO's 2023 estimates.
- **War deaths:** a monthly average from January 2021 to October 2026 in which each year
  back counts half as much as the year after it.
- **Log scale:** murder, road and war rates vary hugely (a few countries are dozens of
  times higher than the rest), so they are put on a logarithmic scale. This compresses
  the extremes so that a handful of places do not dominate every result.

**Causes of death.** The US records of citizens' deaths abroad were sorted into ten causes:
road crash, homicide, drowning, terrorism and war, natural disaster, and so on.

### Phase 3 - Explore the data, and one key decision

**The decision:** raw counts of travelers' deaths or consular cases mostly measure *how
many travelers go somewhere*, not how dangerous it is. Mexico and Spain top every count
because so many people visit. Turning those counts into a rate per visit would need a
reliable count of visitors by nationality, which does not exist. So the counts are never
used as a measure of danger. Only the *mix* within a country is used: for example, what
share of US deaths in Mexico were road crashes. A mix is a proportion, so it does not
depend on how many people visit.

**First sign of the main finding:**
- Warning levels line up with political stability (correlation about 0.7) and with war
  deaths (0.7) far more closely than with murder rates (about 0.2).
- With current war data, war deaths still matter almost as much as stability when the
  two are compared directly.

### Phase 4 - Do the governments agree?

**How:** compared levels place by place, using an agreement score (Cohen's kappa) that
corrects for agreement that would happen by chance. It runs from 0 (no better than chance)
to 1 (perfect), and a two-level disagreement counts as much worse than a one-level one.

**Found:**
- **Canada and the US** give the same level in 81% of places (agreement score 0.89, very
  high).
- **The UK** matches Canada in 59% and the US in 55% (0.64 and 0.56), and when it differs
  it is almost always lower.
- **Counting regional warnings** (the strictest level anywhere in a country) raises the
  UK's agreement to 0.76 with Canada and 0.69 with the US. Much of the UK's apparent
  leniency is how its scale folds regional warnings into one level.

### Phase 5 - Two danger scores

**How:**
- Built two scores per place. *Serious harm* combines murder, road and war deaths.
  *Perceived danger* combines Gallup's Law and Order index (a national survey asking, among
  other things, whether people feel safe walking alone at night) and Numbeo (online
  ratings, mostly from city residents and expatriates).
- Each measure was rescaled so that 0 is a typical place and each unit is a typical spread
  from it. Measures in very different units, such as murders per 100,000 and survey
  percentages, can then be combined within a score.
- The two scores are never averaged together.

**Found:**
- The two scores are related but not the same (correlation 0.70).
- Warning levels follow serious harm (about 0.5) more than perceived danger (0.3-0.4).
- They follow political stability most of all (about 0.7).

### Phase 6 - Kinds of danger

**How:** grouped places by the *kind* of danger they pose, using k-means clustering. This is
a method that sorts places into groups so that members of a group have similar profiles
(here: murder, road deaths, war deaths and perceived danger). It produced five kinds: low
risk, middling, road danger, violent crime, and armed conflict. On the updated data the
boundaries between groups are soft: four, five and six groups fit about equally well.
Five were kept, because four would merge road danger and violent crime.

**Checked against how Americans died there:**
- homicide is 29% of US deaths in violent-crime places, against 4-18% elsewhere;
- terrorism and war are 18% in armed-conflict places, against 0-4%;
- road-danger places no longer stand out (road crashes are about a third of US deaths
  almost everywhere), so that group is the loosest of the five.

**Found:**
- All three governments rate armed-conflict places 1.5-2.2 levels higher than middling
  ones.
- Canada and the US rate violent-crime and road-danger places about half a level higher
  than middling ones. That is clearly more than chance, but about a quarter of the war
  effect. The UK does not distinguish them.

### Phase 7 - What the warnings talk about

**How:**
- Split each advisory into short passages and removed boilerplate text repeated across
  many countries.
- Tagged each passage with the risks it discusses (crime, terrorism, war, road safety,
  water safety, natural hazards...). The tagging used a pretrained AI language model in
  "zero-shot" mode: it was asked how well each passage fits each risk label, without
  being trained on these advisories. It was checked against the governments' own section
  headings and scored about 0.7 on a 0-1 accuracy scale. Good, not perfect.
- **Emphasis** is the share of an advisory's passages about each risk.

**Found:**
- The amount of crime text follows the real murder rate (about 0.4), even though the
  warning *levels* do not. The information is in the text but does not reach the rating.
- War is where text, data and levels all line up (0.6-0.7).
- **Natural-hazard text does not follow natural-hazard exposure** (EU INFORM index;
  correlation about 0 for Canada and the US, 0.16 for the UK). It takes the largest share
  in calm places, where there is little else to write about.

### Phase 8 - What predicts each government's rating?

**How:**
- Fitted a model for each government that predicts its warning level from the measured
  data.
- The main model is an *ordinal logistic regression*: a standard statistical model for
  ranked outcomes like levels 0-3. It gives each measure a weight showing how much it
  pushes the level up or down.
- A more flexible machine-learning model (XGBoost, which combines many decision trees)
  was run alongside it.

**Testing:** to test a model fairly, it must be scored on places it did not learn from.
Each model was fitted on four-fifths of the places and tested on the remaining fifth,
rotating until every place had been tested. The whole process was repeated five times with
different splits (cross-validation). Accuracy was scored with the same kind of agreement
score as in Phase 4, between predicted and actual levels.

**Found:**
- **Political stability on its own predicts each rating as well as the main model with
  all the measured data** (agreement score 0.68-0.72).
- **The flexible model does better for Canada and the US** (0.80 and 0.78), and the whole
  gain comes from war deaths. War matters in ways a straight-line model cannot capture:
  how much it counts depends on the other measures. Simple fixes, such as a "war or not"
  marker, did not close the gap.
- Murder, road deaths and perceived danger add almost nothing once stability is known.
  The one exception is a modest link to the murder rate for the UK.
- Extra tuning and adding region or income did not help.

### Phase 9 - Warned more or less than the data suggest

**How:**
- For each place, the main (straight-line) model estimated the level its measured harm
  supports (the *expected level*), fitted without that place so a place never predicts
  itself.
- A place is **flagged** when the model gave less than a 10% chance to a level that high
  (or that low). A small gap is normal; a flag means a gap unusual enough to stand out.
- A second view adds political stability. Places warned highly because of political risk
  are then marked "risk outside the measured data" rather than "over-warned".
- The flexible model is the cross-check; a profile says when it disagrees.

**Why the main model and not the more accurate flexible one:** the flexible model judges
each place partly by look-alike places. When a whole group shares a distinctive profile and
the same warning, like the Gulf states, it learns that group's warning as normal, and
their over-warning vanishes. Here the question is what one rule over the measured dangers
supports, so the straight-line model sets the expected level.

**Found, warned more than measured harm suggests:**
- Belarus, North Korea and Cuba (all three governments), and Russia (UK). These are risks
  the data do not measure, such as arbitrary detention.
- The Gulf states (Bahrain, Kuwait, Oman, Qatar, the UAE, Saudi Arabia), by Canada and the
  US only. The UK rates them 0, in line with the data.
- Iraq, Venezuela, Eritrea and Burundi (Canada), Libya (US), and Mauritania (both),
  mostly explained by political instability. Also Uganda, Macao, and Trinidad and Tobago
  (US).

**Found, warned less:**
- Ecuador (US; murder rate 46 per 100,000).
- Leaning the same way without a flag: Mexico, Zambia, Argentina, Mongolia, Kazakhstan and
  Vietnam.

**No longer flagged:**
- **Iran:** its 2025-26 violence now counts.
- **The Dominican Republic:** WHO halved its road-death estimate.
- **Ethiopia and Mexico:** their wars eased.

**Patterns:**
- **By region:** all three governments warn more about the Middle East and North Africa
  than measured harm supports: the US by about 0.6 of a level, Canada 0.5, the UK 0.25.
- **By income:** Canada and the US also warn more about low-income countries than their
  measured harm supports (by about 0.3-0.4).

**Why some gaps exist:**
- Authoritarian legal risk (wrongful detention, arbitrary enforcement) raises warnings by
  about 0.6-0.7 of a level. The World Bank's "voice and accountability" score (how free
  political life is) captures part of it.
- The Gulf warnings reflect the threat of missile and drone strikes, which no death count
  measures. War in neighbouring countries does not explain them statistically.
- Many under-warned places carry a *regional* warning: the danger is placed in one area,
  and the national level understates it. That holds for 10 of Canada's 15 most
  under-warned places.
- Some US advisories have not been reissued in over a year. Profiles say so where it may
  matter.

**Places rated by only one or two governments** (Canada, the US and the UK themselves,
Greenland, Puerto Rico, Monaco...) are shown on the globe with the ratings they have. The
ten with enough data get full profiles: their gaps are *estimated* with the same models,
fitted on the 209 places all three rate. They are left out of the statistics and
leaderboards for two reasons:
- comparisons between governments need all three ratings;
- each government's missing rating is always its own country, which would make the
  government comparisons lopsided.

As a check, the analyses that look at one government at a time were re-run with these
places included (9 extra places for Canada, 3 for the US, 4 for the UK). No result
changed by more than 0.04.

### Phase 10 - What kills travelers vs. what the warnings say

**How:** for each country, compared two mixes over the same five causes (road crashes,
violence, terrorism and war, drowning, natural disasters):
- how US citizens died there (2002-2023);
- what each advisory writes about.

Both are shares within a country, so no count of travelers is needed.

**Found:**
- **Road crashes and drowning cause 70% of these US deaths abroad.** They get 27% of
  Canada's and the UK's advisory text and 4% of the US's.
- **Terrorism and war cause 7% of the deaths** but get 21-50% of the text.
- The imbalance holds even using only the governments' own section headings, with no AI
  tagging.

**Locals or travelers?** A further check asked whether local dangers reach visitors.
- **Violence does.** Where locals face more murder, a larger share of US deaths are
  violent (correlation 0.41). Violence causes 39-65% of US deaths in Mexico, Colombia,
  Honduras and Guatemala, against 13% in a typical place.
- **Road danger shows differently.** Road crashes are about a third of US deaths almost
  everywhere, whatever the local road-death rate, so they are the largest single cause
  wherever travelers go.

The pattern is by *kind* of risk: warning levels respond to risks aimed at foreigners or
that governments must handle themselves (war, terrorism, detention, evacuation), not to
everyday ones.

### Phase 11 - Summary, dashboard and this site

Pulled the findings together into an overall summary, an interactive dashboard (Streamlit,
for running locally), and this site, all built from the same data.

### Phase 12 - How reliable is the data?

**How:** every figure for every place was checked for how old it is, how it was produced,
and how much it rests on. Each source's quality:

| Measure | Places covered (of 209) | Years | Main weakness |
|---|---|---|---|
| Murder rate (UNODC; WHO estimate where missing) | 193 | mostly 2021-2023 | WHO estimates are models, not counts; official counts are weak where record-keeping is |
| Road deaths (WHO) | 185 | mostly 2023 | Largely a statistical estimate where deaths are not all registered, as in many poorer countries |
| War deaths (UCDP) | 201 | 2021 to October 2026 | Coded from news reports; can undercount where reporting is thin; 2026 figures provisional |
| Political stability, freedom (World Bank) | 201 | 2025 | Expert judgments, not counts |
| Perceived danger (Gallup, Numbeo) | 163 | 2023-2026 | Numbeo's respondents are self-selected and mostly urban |
| US deaths abroad (State Department) | 184 | 2002-2023 | Includes residents and dual nationals; few deaths in many places |
| Tourism (UN Tourism) | 186 | 2015-2019 | Countries count visitors differently |

**Rating rules:**
- **Serious problems:** no murder rate at all, or only an official one from 2017 or
  earlier; no road-death estimate; a population under 100,000, where a few deaths swing
  every rate; three or more of the five risk measures missing.
- **Minor problems:** a WHO-estimated or 2018-2019 murder rate; a modelled road-death
  estimate in a lower-income country; a population under one million; no perception survey,
  or only one; a cause-of-death mix resting on fewer than 30 deaths; tourism figures older
  than 2019.
- A place is rated **Low** with too little data, two serious problems, or one serious
  problem plus three minor ones. It is rated **Medium** with one serious problem or two
  minor ones. Otherwise it is **High**.

**Who reports the figures.** Murder rates are the one measure governments report about
themselves (via police and health records sent to the UN):
- **The other measures are independent of the governments being rated.** War deaths are
  coded by an independent research team from news and NGO reports. Road deaths are WHO
  estimates, which WHO models where it does not trust official registration. The
  governance scores and surveys are independent too.
- **Authoritarian states do report lower murder rates.** Where both exist, governments the
  World Bank rates as authoritarian report a median of 71% of WHO's estimate, against 91%
  in free countries. The Gulf is the extreme: Qatar, Kuwait and Oman report 5-7 times
  less than WHO estimates.
- **This does not explain the "warned more" results.** Re-running Phase 9 with WHO's
  higher estimates for authoritarian states, or with murder rates left out entirely,
  moves every gap by 0.1 of a level or less. Belarus, North Korea, Cuba, Russia and the
  Gulf stay over-warned. The warnings barely respond to murder rates in the first place.
- Profiles flag official figures from authoritarian governments that are less than half
  of WHO's estimate.

**Found:**
- 96 places are rated High, 90 Medium and 23 Low (was 90, 79 and 40 before the update).
- Low-rated places are now almost all tiny islands and territories, plus Taiwan, which
  has no World Bank data.
- **The main findings do not depend on them.** None is flagged in Phase 9, and the Middle
  East result is identical without them.
- Each profile lists its own data problems.

### Phase 13 - How the three governments differ

**How:** compared the three place by place and by region and kind of danger. This covered
how often they agree, which is stricter where, what each one's level responds to (the
Phase 8 weights), and what each one writes about (Phase 7). Uncertainty ranges come from
*bootstrapping*: recalculating each result many times on random resamples of the places
to see how much it moves.

**Found:**
- **Canada and the US are close to interchangeable.** The US is slightly stricter (0.1 of a
  level on average), mainly in the Middle East and on Latin American crime.
- **The UK is lower almost everywhere it differs:** by about 0.25 of a level in Europe and
  East Asia, and 0.7-1 level in Sub-Saharan Africa and the Middle East. Counting regional
  warnings closes much of that gap (Phase 4).
- **Agreement is lowest where danger is everyday.** All three agree in 30% of
  violent-crime and 39% of road-danger places, against 57% of low-risk places.
- **What each responds to:** all three follow political instability and authoritarian
  rule. Canada leans most on stability and the UK on authoritarian rule. Only the US
  clearly rises with war deaths, and only the UK (modestly) with the murder rate.
- **What each writes about:** US advisories read as security briefs (crime, terrorism,
  kidnapping). Canada's and the UK's read as practical guides with real space for roads,
  water and natural hazards.
- **Regional lean:** all three warn more about the Middle East than the data support.
- **Visas:**
  - Places that are harder to enter on a government's own passport get higher warnings
    from it (correlation about 0.4-0.5). These are mostly closed, authoritarian states,
    and the link mostly disappears once political stability and freedom are accounted
    for.
  - Within the same country, where the danger is identical, the government whose
    citizens face tougher entry is not the stricter one: stricter in 5 cases, more
    lenient in 9, the same in 14.
  - So there is no sign that a government warns more because of how its own citizens are
    treated at the border.

### Phase 14 - Do warnings track tourism?

**The question:** are places with few tourists warned more than their danger warrants,
and busy, tourist-friendly places with high crime warned less?

**How:**
- Measured tourism as international arrivals per resident, from UN Tourism, latest year
  2015-2019 because 2020 is distorted by COVID. Tourism is used only to explain warnings,
  never as a measure of danger.
- Tested the link with *partial correlation*: whether tourism still relates to warnings
  when places with the same political stability are compared. Also tested whether adding
  tourism to the Phase 8 model improves its predictions.

**Found:**
- **On its own, tourism is strongly linked to warnings** (correlation about -0.55: more
  tourists, lower warning). Against measured harm alone, the least-visited places are
  warned slightly more than their harm suggests, and the busiest slightly less. Among
  high-crime places, tourist-heavy Caribbean islands get low warnings. Saint Kitts and
  Nevis, with 64 murders per 100,000, is rated 0 by all three.
- **But the link disappears once political stability is taken into account**
  (correlation about -0.04 to -0.09, within noise). Adding tourism to the model changes
  nothing. Those Caribbean islands are also among the most politically stable places in
  the data. Stable places attract tourists *and* get low warnings.
- **Caveats:**
  - Tourism and stability are tangled together, so the data cannot fully separate them.
  - High warnings also keep tourists away, so cause and effect can run both ways.

## What this analysis cannot tell you

- **Risk per visit.** No reliable count of visitors exists, so the site never says how
  likely a visitor is to be harmed. It compares warnings with how dangerous a place is
  overall, and with the *mix* of how travelers died.
- **Risks with no global data.** Arbitrary detention, hostility toward a particular
  country's citizens, targeted strikes and dangers confined to one region have no
  comparable worldwide figures. Profiles flag them where they may explain a gap. Health
  risks are outside the scope.
- **Whether a warning is right.** Governments know things no dataset holds. A gap means
  the warning follows something other than the measured dangers, not that it is wrong.
- **Shared judgment.** The political-stability score that best predicts warnings is
  itself an expert judgment, so part of the match may be experts and governments reading
  the same news.
- **Timing.** Warnings are a November 2026 snapshot:
  - War deaths run to October 2026, but 2026 figures are provisional and UCDP revises
    them.
  - Murder rates are mostly 2021-2023, and road deaths 2023.
  - Some advisories are themselves old: 35 US advisories had not been reissued in over a
    year.
- **Who the US deaths are.** The US records include residents and dual nationals, who live
  more like locals than tourists.

## Reproducing the analysis

```
pip install -e .
python -m travel_risk.data.ingest         # Phase 1 (some sources need a manual download)
python -m travel_risk.features.build      # Phases 2 and 5
python -m travel_risk.text.zero_shot      # Phase 7 (hours on a CPU; resumable)
python -m travel_risk.models.train        # Phase 8
python -c "from travel_risk.viz import data; data.build()"
python -m travel_risk.viz.site            # rebuilds this site into docs/
```

Each phase has a notebook in `notebooks/` and a technical note in `reports/findings/`.
Settings live in `config/config.yaml`.
