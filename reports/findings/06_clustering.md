# Phase 6 findings: risk archetypes (objective 5)

Outputs: `data/processed/archetypes.csv`; tables `06_choose_k.csv`,
`06_archetype_profiles.csv`, `06_rating_contrasts.csv`; figures `06_*.png`.

## Design

- **Dimensions:** homicide, road deaths and conflict deaths (Phase 5 z-scores, kept
  separate because they are distinct kinds of danger), plus the perceived index. z vs the
  209 rated places, clipped at +/-3 so Palestine and Ukraine cannot form one-country
  clusters. Political stability is not a danger measure and is used only to describe the
  clusters.
- 131 places have all four dimensions and are clustered. 50 more are missing exactly one
  and are assigned to the nearest centroid, but **only among archetypes their own data
  supports**: the defining dimension must be present and at least average. This stopped
  Niger (no recent homicide value) being labelled "Violent crime" and Papua New Guinea
  (below-average road deaths) "Road danger". Six assignments with a small margin are
  flagged `uncertain` (Antigua, Cayman Islands, Comoros, Niger, Palau, Turkmenistan).
  181 of 209 rated places get an archetype; the other 28 miss two or more dimensions.
- **The assignments matter for two archetypes.** Clustered vs assigned: Low risk 60 + 8,
  Middling 35 + 13, Road danger **13 + 17**, Violent crime 15 + 5, Armed conflict 8 + 7.
  Most of Road danger is assigned (13 of the 17 lack a recent homicide value: Chad, DR
  Congo, Liberia, Malawi, Mozambique, ...), so its profile leans on places that were never
  part of the fit. The rating comparison below is therefore reported on both samples.

## Choosing k

| k | Silhouette | Bootstrap stability (median ARI) | Sizes |
|---|---|---|---|
| 2 | 0.44 | 0.94 | 81, 50 |
| **3** | **0.46** | 0.91 | 80, 42, 9 |
| 4 | 0.33 | 0.73 | 59, 32, 31, 9 |
| **5** | 0.36 | 0.79 | 60, 35, 15, 13, 8 |
| 6 | 0.28 | 0.62 | ... |

The elbow bends at 3. **k=3 is statistically cleanest but answers "how much"**: low risk /
crime-and-roads / conflict. **k=5 (the second silhouette peak, still stable) answers "what
kind"**: it splits the crime-and-roads group into a homicide-led and a road-led archetype
(the nesting table confirms k=5 refines k=3). Objective 5 asks for kind, so k=5 is
primary. The split is checked below on data the clustering never saw.

## The five archetypes

| Archetype (named by rule from the centroid) | n | Homicide | Road | Conflict | Perceived | Typical places |
|---|---|---|---|---|---|---|
| Low risk | 68 | -0.78 | -0.90 | -0.34 | -0.83 | Europe (63%), Gulf, East Asia |
| Middling | 48 | 0.01 | 0.14 | -0.22 | -0.03 | India, Morocco, Thailand, Iran, Russia |
| Road danger + high perceived | 30 | 0.50 | **1.41** | -0.21 | 1.23 | Sub-Saharan Africa (87%): Kenya, Uganda, Liberia, Dominican Rep. |
| Violent crime + high perceived | 20 | **1.78** | 0.02 | 0.13 | 1.08 | Latin America and Caribbean (85%): Honduras, Colombia, Jamaica, South Africa |
| Armed conflict + high perceived | 15 | 0.03 | 0.07 | **2.64** | 0.56 | Ukraine, Sudan, Yemen, Myanmar, Mexico |

Mexico sits with the conflict archetype because of its cartel (non-state) conflict deaths.

## External validation (variables not used to cluster)

| Archetype | US deaths: road share | homicide share | terrorism/conflict share | UK cases: crime-victim share | US "armed conflict" tag |
|---|---|---|---|---|---|
| Low risk | 0.29 | 0.07 | 0.02 | 0.11 | 12% |
| Middling | 0.30 | 0.12 | 0.04 | 0.15 | 8% |
| Road danger | **0.39** | 0.15 | 0.01 | 0.14 | 0% |
| Violent crime | 0.23 | **0.28** | 0.00 | **0.22** | 0% |
| Armed conflict | 0.31 | 0.18 | **0.21** | 0.14 | 27% |

Each archetype's defining danger shows up in how Americans and Britons actually come to
harm there, and in the advisory text. **The kinds are real, not an artifact of k-means.**
Caveat: the US cause mix exists for only 10-44 places per archetype.

## Do the ratings distinguish the kinds? (mean level difference vs "Middling", 95% CI)

All 181 places with an archetype:

| Archetype | Canada | US | UK |
|---|---|---|---|
| Armed conflict | **+1.80** [1.36, 2.16] | **+1.80** [1.37, 2.17] | **+1.15** [0.60, 1.72] |
| Road danger | +0.30 [-0.05, 0.65] | +0.30 [-0.07, 0.68] | -0.25 [-0.54, 0.05] |
| Violent crime | -0.04 [-0.43, 0.35] | +0.25 [-0.19, 0.69] | -0.20 [-0.57, 0.21] |
| Low risk | -0.45 [-0.77, -0.16] | -0.43 [-0.77, -0.13] | -0.51 [-0.77, -0.29] |

Robustness: only the 131 places clustered on all four dimensions (no assignments):

| Archetype | Canada | US | UK |
|---|---|---|---|
| Armed conflict | **+1.71** [1.09, 2.20] | **+1.72** [1.11, 2.20] | **+1.09** [0.37, 1.81] |
| Road danger | +0.39 [-0.04, 0.84] | +0.36 [-0.10, 0.82] | -0.20 [-0.58, 0.20] |
| Violent crime | +0.29 [-0.11, 0.70] | **+0.50** [0.08, 0.94] | -0.06 [-0.53, 0.46] |
| Low risk | -0.41 [-0.75, -0.09] | -0.45 [-0.80, -0.10] | -0.51 [-0.81, -0.21] |

**Headline for objective 5:** all three issuers strongly separate armed conflict from
everything else (+1.1 to +1.8 levels, robust to the sample). For violent-crime and
road-danger places the gaps are **small (at most half a level) and mostly within noise**:
places where homicide or road deaths run 1.4-1.8 SD above typical get roughly the same
rating as places of average risk. One result depends on the sample: on the
131 clustered places **the US rates violent-crime places half a level higher than
middling ones** (+0.50, CI [0.08, 0.94]); with the assigned places included the gap
shrinks to +0.25 and spans zero. This fits Phase 4 (US-Canada differences concentrate in
crime-tagged Latin American advisories). Canada's road difference is borderline in both
samples (Mann-Whitney p 0.02-0.05, CI touching 0). The UK separates neither. So: one label
hides these kinds of danger, almost completely for the UK and Canada, partly for the US
on crime. With 12 comparisons per sample, a single CI excluding zero at p = 0.03 is weak
evidence on its own.

Two more observations:

- **On the two Phase 5 axes, road-danger and violent-crime places overlap.** They differ
  only in which serious component is high, so the two-axis view alone would hide this
  distinction.
- The political-risk places from Phase 5 (Iran, Russia, Belarus, North Korea, Libya) fall
  in **Middling**: by the measured dangers they are unremarkable, so their 3/3/3-type
  ratings rest on risks outside these dimensions.
