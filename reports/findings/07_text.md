# Phase 7 findings: what the advisories emphasize vs the data (objective 6)

Outputs: `data/processed/text_emphasis.csv` (653 advisories: Canada 229, UK 223, US 201);
chunks in `data/interim/text_passages.csv`; tables `07_*.csv`; figure `07_text_vs_data.png`.

## Design

- **Text:** the risk sections only. Canada: advisories, security, disasters and climate.
  UK: warnings and insurance, safety and security, regional risks (minus admin, insurance
  and laws/culture blocks). US: the whole advisory, its first sentence (the "due to ..."
  risk clause) kept separate. Health is excluded for all three: it is not in the measured
  profile. Water safety is a label because Canada and the UK give it whole sections.
- **Boilerplate removed.** A block whose text, with the country name masked, recurs in at
  least 15% of an issuer's documents is template text, not country-specific emphasis
  (cut-off chosen by reading examples across frequency bands). This removes 17% of Canada's
  words, 9% of the UK's and 4% of the US's. It also removes the UK's graded terrorism
  sentence ("Terrorists are likely to try ..."), so UK terrorism emphasis is only the
  country-specific terrorism text. US risk clauses that name no risk ("Exercise normal
  precautions in X.", 80 of 215) are boilerplate too: the model scored that sentence about
  0.5 on road safety, which tagged 72 of them as road text and inverted the US road
  result. 13 US advisories (all level 1) have nothing else and get no emphasis.
- **Units:** consecutive blocks under the same heading packed into chunks of up to 80
  words (so a list keeps its lead-in), at least 6 words. 11,363 chunks (10,673 unique
  texts); median 44-51 words.
- **Emphasis** = share of an advisory's chunks tagged with a risk. It is relative to the
  advisory's own length and style, so it is compared across countries *within* an issuer.

## Tagger: choice, tuning, test

- **Model:** `facebook/bart-large-mnli`, entailment vs contradiction per label
  (multi-label). DeBERTa-v3-base-zeroshot-v2.0 scored about the same (best macro-F1 0.58
  vs 0.57) at 4x the CPU time, so BART. Caveat: that comparison was run on the earlier,
  unchunked passages.
- **Silver labels:** Canada and the UK file text under topic headings ("Crime", "Road
  safety", "Kidnapping"); a regex maps headings to labels (first match wins). The US has
  no headings, but its own risk tags give a second, independent test: does any body chunk
  (risk clause removed) carry the label the State Department attached?
- **Split:** countries 50/50 (seed 42), the same split for every issuer. Everything was
  tuned on one half: 327 heading-labelled chunks plus the US tune-half advisories.
  - Template: "This text is about {}." (top-1 macro-F1 0.746; others 0.706-0.715).
  - Phrases, switched only for a gain over 0.02: crime -> "crime such as theft or
    assault", arbitrary detention -> "arrest or detention by the authorities", civil
    unrest -> "protests, demonstrations or civil unrest", road safety -> "road traffic
    accidents and dangerous driving". Top-1 macro-F1 0.746 -> 0.815.
  - Thresholds per label. A single global threshold (best 0.75) left road-safety recall
    at 0.30.
- **Test half, scored once** (`07_test_per_label.csv`):

| | Macro-F1 | Strong | Weak |
|---|---|---|---|
| Heading top-1 (threshold-free) | 0.80 | water 0.92, kidnapping 0.89, natural hazard 0.86 | armed conflict 0.69, road 0.70 |
| Heading F1, per-label thresholds | 0.73 (global 0.75: 0.70) | kidnapping 0.90, water 0.88, unrest 0.81 | armed conflict 0.47 (precision 0.36) |
| US own tags | 0.67 | terrorism 0.94, kidnapping 0.91, crime 0.86 | armed conflict 0.39, natural hazard 0.12 (n=4) |

Heading F1 is a lower bound (heading labels are single-label and incomplete). Per-label
thresholds raised road F1 from 0.44 to 0.69 on the test half and left the US test
unchanged. **Armed conflict is the weakest label:** the model tags conflict for text the
headings file elsewhere (security, regional risks) and the US tags armed conflict for only
9 test advisories, so its precision is low. The arbitrary-detention threshold (0.95) rests
on 7 tune-half chunks.

## Does the text track the measured evidence, or the rating? (Spearman, rated places)

Heatmap: `07_text_vs_data.png` (shown in `notebooks/07_text.ipynb`).

| Text emphasis vs | Canada | UK | US |
|---|---|---|---|
| crime vs homicide rate | **0.39** | **0.46** | **0.44** |
| crime vs perceived index | 0.35 | 0.34 | 0.53 |
| crime vs the issuer's own level | 0.06 | -0.15 | 0.17 |
| road vs road deaths | **0.52** | 0.16 | 0.12 (ns) |
| road vs own level | 0.25 | -0.12 (ns) | 0.13 (ns) |
| armed conflict vs conflict deaths | **0.67** | **0.62** | **0.55** |
| armed conflict vs own level | 0.68 | 0.65 | 0.55 |
| terrorism vs one-sided violence | 0.23 | 0.20 | 0.37 |
| terrorism vs own level | 0.31 | 0.25 | 0.54 |
| civil unrest vs low political stability | 0.19 | 0.49 | 0.41 |

n = 146-209 per cell; all |rho| >= 0.16 have p < 0.05.

**Headline for objective 6: the text carries crime information that the ratings do
not.** In all three issuers, the more a place's homicide rate, the more of its advisory is
about crime (rho 0.39-0.46), yet crime emphasis is unrelated to the issuer's own level
(-0.15 to 0.17). This is the text-side mirror of Phase 6, where violent-crime places got
roughly the same rating as average places. **Armed conflict is where text, data and
rating line up** (0.55-0.68 for all three), as with the ratings in Phase 6. **Roads split
the issuers:** Canada's road text tracks road deaths (0.52); the UK's barely does (0.16);
the US hardly writes about roads at all (1% of chunks, vs 12% for Canada and the UK) and
its road text does not track road deaths. Terrorism emphasis follows the US rating (0.54)
more than the counted proxy, but UCDP one-sided violence is a weak stand-in for terrorism
against travelers, so that row is the least conclusive.

## Does the text separate the kinds of danger the ratings blur? (`07_kind_contrast.csv`)

Road-danger (n=30) minus violent-crime (n=19-20) archetype, mean emphasis share, bootstrap
95% CI:

| | Canada | UK | US |
|---|---|---|---|
| road emphasis | **+0.05** [0.01, 0.08] | +0.01 [-0.05, 0.06] | -0.04 [-0.09, 0.01] |
| crime emphasis | **-0.09** [-0.14, -0.04] | **-0.07** [-0.12, -0.01] | +0.03 [-0.15, 0.20] |

**Canada's text distinguishes both kinds and the UK's distinguishes crime**, where their
ratings separate neither (Phase 6). The US text does not: its crime share is as high in
the road-danger archetype (mostly sub-Saharan Africa, 0.44) as in the violent-crime one
(0.42). By archetype (`07_emphasis_by_archetype.csv`), violent-crime places get the
highest crime share from Canada (0.31 vs 0.17 for low risk) and the UK (0.27 vs 0.13).
Conflict places get the most armed-conflict, terrorism and kidnapping text from all three.

## Do the issuers stress the same risks? (`07_issuer_text_agreement.csv`)

Highest agreement: kidnapping (rho 0.73-0.76 for every pair) and armed conflict
(0.58-0.73). Moderate: crime (0.37-0.51) and terrorism (0.40-0.65). Low: road safety
(0.10-0.28), water safety, arbitrary detention and civil unrest (about 0.1-0.5). The
issuers agree on the dramatic risks and diverge on the everyday ones, which kill more
travelers (Phase 10 tests that with the cause-of-death mix).

## Largest gaps (`07_mismatches.csv`, percentile of evidence minus percentile of text)

- **Road deaths high, road text low:** Canada on Thailand, Libya, Guinea, Iraq; the UK on
  Eritrea, DR Congo, Burkina Faso, Yemen, Thailand. In conflict zones the conflict text
  dilutes the road share; Thailand (32 road deaths per 100k) has no such excuse.
- **Crime text high, homicide low:** the Netherlands, Czechia, Ireland, Belgium (Canada),
  Ireland, Denmark, Finland, Malta (UK). This is pickpocketing and theft text, so the crime
  label mixes nuisance and serious crime. That is why it also tracks the perceived index.
- **Homicide high, crime text low:** small Caribbean and Pacific states (St Kitts, St
  Vincent, Dominica, Palau), whose high per-100k rates rest on a handful of deaths (Phase
  3 small-population caveat), and conflict places where conflict text crowds crime out.
- The US road list is mostly ties at a share of zero and is not informative.

## Robustness (`07_robustness_*.csv`)

- **Canada and UK results hold** with thresholds 0.1 lower or higher and with a
  word-weighted share: every rho in the table above moves by at most 0.1 (most by under
  0.06), except Canada's civil unrest (0.13-0.37).
- **"Mentioned at all" loses the crime signal** (Canada rho with homicide 0.39 -> 0.08):
  nearly every advisory mentions crime, so the share carries the information, not the
  mention.
- **Unstable labels:** natural-hazard and arbitrary-detention rankings change with the
  threshold (rho with the main version down to 0.19 for detention and 0.37 for natural hazard at
  +0.1), so their emphasis is
  not interpreted.
- **US results are confounded with length.** US advisories grow with the level (median 1
  chunk at level 1 after the fix, 4, 8, 10 at levels 2-4). Restricted to the 109 US
  advisories with at least 3 chunks (almost no level 1), crime vs homicide holds (0.52) and
  armed conflict weakens to 0.43, but terrorism (0.20) and civil unrest (0.14) fade and
  every correlation with the US level collapses or flips (crime -0.42). Read the US
  emphasis-vs-level rows as partly "longer advisories at higher levels". Canada and UK
  advisories are long enough (3+ chunks for all but 2 UK ones) for this not to arise.

## Caveats

- Silver labels and the US tags are imperfect references; the test F1s are lower bounds
  for the heading task and approximate for the US task.
- Emphasis measures how much text a risk gets, not how strongly it is worded. A short
  grave sentence counts less than a long practical section.
- Rated places only (209); comparisons use whichever evidence exists (n 146-209).

## Rerun, December 2026

The advisory text and the zero-shot tags are unchanged: the notebook reads the cache and
re-tags nothing. Only the comparisons with the updated measures changed.

**Text vs evidence (Spearman, CA / US / UK), old -> new:**

| Text emphasis | Compared with | Old | New |
|---|---|---|---|
| Crime | Murder rate (log; WHO fills) | 0.38 / 0.44 / 0.46 | 0.40 / 0.41 / 0.41 |
| Road safety | Road deaths (WHO 2023) | 0.52 / 0.12 / 0.16 | 0.47 / 0.17 / 0.12 |
| Armed conflict | Conflict deaths (recency-weighted) | 0.67 / 0.55 / 0.62 | 0.71 / 0.58 / 0.64 |
| Terrorism | One-sided violence | 0.22 / 0.37 / 0.20 | 0.24 / 0.43 / 0.22 |

Text vs the issuer's own level is unchanged (same inputs). **The Phase 7 findings hold:**
- crime text follows the murder rate while the levels do not;
- conflict is where text, data and level line up;
- only Canada's road text tracks road deaths.

**New: natural-hazard text vs INFORM natural-hazard exposure** (Mid 2026, 0-10):

| | Canada | US | UK |
|---|---|---|---|
| Hazard text vs hazard exposure | -0.04 (n=188) | -0.02 (175) | **0.16** (187, p=0.03) |
| Hazard text vs the issuer's level | **-0.55** | -0.22 | -0.38 |
| Mean share, 20 most exposed places | 0.15 | 0.04 | 0.14 |
| Mean share, 20 least exposed places | 0.17 | 0.13 | 0.09 |

- **Canada's and the US's natural-hazard text does not follow hazard exposure.** Japan,
  the Philippines and Bangladesh get no more of it than the least exposed places.
- **The share is crowded out by security text**: it is highest where the warning level is
  lowest. Canada gives about 17% of its text to natural hazards on average (Phase 13),
  mostly as a standard "Disasters and climate" section.
- **The UK's tracks exposure weakly** (0.16; 0.30 when counting only whether hazards are
  mentioned at all).
- **Robustness:** Canada stays near zero under every variant except raising the
  thresholds by 0.1 (0.21).
- Shares are compositional, so a section that is always present takes a larger share in
  short, calm advisories. The finding is that hazard text responds to how little else
  there is to say, not to how exposed a place is.

**Kind contrast (road-danger vs violent-crime places):**
- Canada's road text is still higher in road-danger places, but only just: +0.029
  [0.001, 0.058], was +0.047. The rerun road group is broader (Phase 6).
- Canada's and the UK's crime text is still clearly higher in violent-crime places:
  -0.081 and -0.058, intervals exclude zero.
- US text: no difference on either.

**Largest mismatches, Canada road text vs road deaths.** These now come from the WHO 2023
estimates: Libya, Syria, Micronesia, Djibouti, North Korea and China get little road text
despite high road deaths. Fiji, Luxembourg, Egypt and South Korea get a lot despite low
ones.
