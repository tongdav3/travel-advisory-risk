## How the project works

The project asks one question: **do the travel warnings issued by Canada, the US and the UK
match the dangers travelers actually face?** It was built in eleven phases, followed by three
follow-up analyses (data reliability, how the governments differ, tourism). For each part
this page gives a short plain-language summary of what was done, why, and what it found,
followed by the complete technical note written at the time: every table, check and
caveat. Use the contents list to jump between phases. The code is in the
[project repository](https://github.com/tongdav3/travel-advisory-risk).

### Words used on this site

| Term | Meaning |
|---|---|
| **Level (0-3)** | Each government's warning on one common scale: 0 = normal precautions, 1 = extra caution, 2 = avoid non-essential travel / reconsider, 3 = do not travel. |
| **Measured harm** | Deaths that can be counted per 100,000 people: homicide, road crashes, and organized violence (war, insurgency, attacks on civilians). |
| **Perceived danger** | How unsafe people say a place feels, from surveys (Gallup) and crowd-sourced ratings (Numbeo). Kept separate from counted deaths and never averaged with them. |
| **Expected level** | The level a model predicts for a country from its measured harm, using how the same government rates every other country. |
| **Warned more / less** | The actual level minus the expected level. Positive = warned more than the data suggest; negative = warned less. |
| **Archetype** | A group of countries with the same *kind* of danger (road deaths, violent crime, armed conflict...), found by clustering. |
| **Spearman rho** | A 0-to-1 (or -1) measure of how closely two rankings move together. 0 = unrelated, 1 = perfectly in step. |
| **Kappa** | Agreement between two raters beyond what chance alone would give. 1 = perfect. The "quadratic" version counts a two-level disagreement as four times worse than a one-level one. |
| **QWK** | Quadratic weighted kappa between a model's predictions and the actual levels; used to score the models. |
| **Out of fold** | Each country's prediction comes from a model fitted *without* that country, so the model cannot memorize it. |
| **95% CI** | The range the true value plausibly lies in. If it spans zero, the difference may be noise. |

### Phase 1 - Collect and match the data

Downloaded every source on the *Data sources* tab and matched all of them on a common
three-letter country code (ISO3), logging every name that did not match instead of dropping
it. 209 places are rated by all three governments. Every download is cached with the date
it was fetched. [Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/01_ingest.md)

### Phase 2 - Put everything on one scale

The three governments use different scales, so each was mapped to a common 0-3 level. The
UK's scale is built differently: it has no national "take extra care" tier, and any warning
for part of a country counts as level 1. That alone makes the UK look more lenient.
Indicators use each country's latest value no older than 10 years; skewed rates are
log-transformed. US deaths abroad were sorted into ten causes (road, homicide, drowning,
terrorism and conflict...). [Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/02_clean_encode.md)

### Phase 3 - Explore and check the data

**Key decision:** raw counts of deaths or consular cases mostly measure *how many travelers
go somewhere* (Spain and Mexico top every count), not how dangerous it is, and no reliable
count of visitors exists. So raw counts are never used as risk. Only the *mix* within a
country (what share of deaths were road crashes, for example) is used. First sign of the
headline: ratings line up with political stability far more than with homicide.
[Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/03_eda.md)

### Phase 4 - Do the governments agree?

Canada and the US give the same level in 81% of places (quadratic kappa 0.89). The UK gives
the same level as Canada in 60% and as the US in 55% (kappa 0.64 and 0.56), and when it
differs it is almost always lower. Part of that gap is the UK's scale design.
[Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/04_agreement.md)

### Phase 5 - Two separate danger scores

Built two scores, each standardized so 0 = a typical rated place: **serious harm**
(homicide, road and conflict deaths) and **perceived danger** (Gallup, Numbeo). They are
related (rho 0.73) but not the same, and they are never blended. Ratings follow serious
harm (rho about 0.5) more than perceived danger (0.3-0.4), and political stability (0.7)
more than either. [Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/05_indices.md)

### Phase 6 - Kinds of danger

Grouped countries with k-means clustering on homicide, road deaths, conflict deaths and
perceived danger into five archetypes: low risk, middling, road danger, violent crime and
armed conflict. The groups were checked against data not used to build them (how Americans
actually die in each group). All three governments rate armed-conflict places 1.1-1.8
levels higher than middling ones, but road-danger and violent-crime places get roughly
middling ratings. [Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/06_clustering.md)

### Phase 7 - What the warnings talk about

Split each advisory into short passages, removed template text repeated across many
countries, and tagged each passage with the risks it discusses (crime, terrorism, armed
conflict, road safety, drowning, natural hazards...) using a pretrained language model
(zero-shot classification with BART-large-MNLI). The tagger was tuned on half the
countries and tested once on the other half: about 73% agreement with the issuers' own
section headings, 67% with the US's own risk tags. **Emphasis** = the share of an advisory's
passages about each risk. Crime text follows measured homicide, but the levels do not.
[Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/07_text.md)

### Phase 8 - What predicts each rating?

Models predict each government's level from the measured data: an ordinal logistic
regression (interpretable) and XGBoost (a flexible check), scored with 5-fold
cross-validation repeated 5 times. **Political stability alone predicts each rating as well
as all the measured data together** (QWK 0.68-0.72); homicide, road deaths and perceived
danger add nothing once it is known. The flexible model, extra tuning, and adding region or
income do not beat the simple model. [Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/08_modeling.md)

### Phase 9 - Warned more or less than the data suggest

For each country, compared the actual level with the level its measured harm supports
(out of fold, so a country never predicts itself). Places are flagged when the model gives
less than a 10% chance to a level that high (or that low). A second view adds political
stability, so places rated high only because of political risk are labelled "risk outside
the measured data", not "over-warned". A tree model checks that results do not depend on
the model, and an Isolation Forest flags extreme profiles. Follow-up checks found that
detention risk and authoritarian governance (World Bank voice and accountability) explain
part of the over-warning; war in neighbouring countries does not explain the Gulf.
[Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/09_divergence.md)

### Phase 10 - What kills travelers vs what the warnings say

For each country, compared the **mix** of how US citizens died there (2002-2023) with the
**mix** of what each advisory writes about, over the same five causes: road, violence,
terrorism and conflict, drowning, and natural disasters. Because both are shares within a
country, no count of travelers is needed. A further check tested whether the warnings
ignore dangers that mostly hit locals rather than travelers: they do not; local homicide
does reach travelers, and the ratings ignore it anyway.
[Full note](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/10_advisory_vs_harm.md)

### Phase 11 - Summary, dashboard and this site

The overall summary, an interactive dashboard (Streamlit), and this static site, built
from the same data. [Full summary](https://github.com/tongdav3/travel-advisory-risk/blob/main/reports/findings/11_synthesis.md)

### Phase 12 - How reliable is the data?

Every figure was checked for how old it is, how it was produced and how much it rests on:
murder rates missing or older than 2018, road deaths that are WHO model estimates, tiny
populations whose per-100,000 rates swing on a few deaths, places with no or one perception
survey, and US cause-of-death mixes resting on few deaths. Each place gets a High, Medium or
Low rating (90, 79 and 40 places), shown on its profile. The headline findings were re-run
without the Low-rated places and hold.

### Phase 13 - How the three governments differ

Compared the three governments place by place and region by region: how often they agree,
who is stricter where, what each government's rating responds to, and what each one's
advisories write about. Canada and the US are close to interchangeable; the UK is lower
almost everywhere it differs, most of all in Sub-Saharan Africa and the Middle East, partly
because of how its scale is built. The US writes a security brief; Canada and the UK write
practical travel guides.

### Phase 14 - Do warnings track tourism?

Tested whether places with few tourists are warned more, and busy high-crime places less,
than their danger warrants. On its own, tourism intensity (arrivals per resident) is
strongly linked to warnings, but the link disappears once political stability is taken
into account: stable places attract tourists and get low warnings. Tourism adds nothing to
the model, though the data cannot fully separate the two or rule out warnings keeping
tourists away.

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

Each phase also has a notebook in `notebooks/`. Settings live in `config/config.yaml`.
