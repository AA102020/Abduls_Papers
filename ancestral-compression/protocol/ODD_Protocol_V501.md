---
title: "Ancestral Compression V501"
subtitle: "Overview, Design concepts, and Details protocol"
author: "Abdul A. Ahmed"
lang: en-US
---

The protocol specifies the executable model `Ancestral_Compression_V501.nlogo` in NetLogo 6.4.0. It follows the seven ODD elements in Grimm et al. (2020). The paper specifies the experiments and interprets their results. All calendar times below are years elapsed since the initial cohort.

# Overview

## 1. Purpose and patterns

V501 is an explanatory model of **patrilineal ancestral compression**. It traces how survival and variation in reproduction affect the number of founding paternal lines represented in a later population, the shares of the surviving lines, and the pedigree generation of an ancestor who accounts for a specified share. The three measures allow a modeler to distinguish disappearance of lines, dominance among lines, and concentration in a recent branch.

The model evaluates these patterns at two scales. At the population scale, age-based renewal provides expected births and living counts under the same inputs. A Galton–Watson benchmark provides the expected size and representation of an entire pedigree generation. At the individual scale, every male in a census must have one founder, every son must have one earlier-born father, and the distribution of descendant counts must agree with the recorded pedigree. Historical genealogies and demographic microsimulation motivate the demographic mechanisms. The model's fit is assessed against analytical expectations and accounting identities for a stylized population.

## 2. Entities, state variables, and scales

| Entity or record | State |
|:---|:---|
| Male agent | Unique ID, father's ID, founder ID, pedigree generation, birth year, death year, sons fathered to date, fertility multiplier. Death year is `-1` while alive. |
| Paternal founder line | All agents inheriting one of the 100 founder identifiers. Line membership derives from paternal links. |
| Population state | Table of all agents ever generated, ordered living-ID list, current year, record count, deepest generation, status, first year that the target generation appears, annual births and deaths, and accumulated target births and their founder IDs. |
| Simulation controls and inputs | Seed, calendar horizon, target generation, expected lifetime sons per newborn, fertility center, record limit, and age-specific survival and fertility schedule. |
| Observation and display | Selected census, ancestor generations, descendant-share threshold, batch size and exact census size filter. Display agents reproduce selected pedigree positions for viewing and export. |

A tick is one calendar year. Founders are at G0, and a son's generation is one greater than his father's. Generations overlap in calendar time. Target pedigree generation is adjustable from 1 to 200. The study sets G100 and calendar year 4,250. The population is closed. Spatial coordinates describe a drawing of the recorded relationships. The state retains deceased males so that later descent can be traced through them.

## 3. Process overview and scheduling

`advance-simulation` proposes one annual update, using the ordered list of males alive at the end of the prior year.

1. For a male born in year $b$ and about to turn age $a=t-b$, draw survival from age $a-1$ to $a$. Record a death in year $t$ if the draw fails.
2. For each survivor aged 15 to 79 with fewer than 21 recorded sons, draw a Poisson number of proposed sons at the attained age. Truncate to his remaining lifetime allowance.
3. Check whether proposed births would exceed the record limit. A limit stop retains the last completed population state. Proposed births and deaths for the interrupted year remain uncommitted.
4. Otherwise, commit deaths, update each father's count, assign new IDs and independent fertility multipliers to newborns, and store their paternal links. The newborns enter the living-ID list and face their first survival draw in the following year.
5. Update the year, deepest generation, target-generation records, and counts. Stop at the requested year or when the living population becomes empty. If these coincide, the status is extinction. The interface updates population plots when advancing the visible run.

The survivor list keeps its relative order. The model assigns newborn IDs in the order of eligible fathers in that update. Conditional on settings and seed, this fixes the sequence in which random draws are consumed. The bulk experiments call the same population update directly and collect metrics at the stop.

# Design concepts

## 4. Design concepts

| Concept | V501 specification |
|:---|:---|
| Basic principles | Age-specific survival governs exposure to reproduction. Each newborn draws one of two fixed fertility multipliers. Paternal descent transmits a founder identifier and increments pedigree generation. |
| Emergence | Census size, disappearance of lines, line shares, and depth of common descent follow from individual outcomes. |
| Adaptation | Each male keeps his fertility multiplier. Survival and birth rates depend on his age, with lifetime births limited by the cap. |
| Objectives | Male agents follow stochastic demographic rules. |
| Learning | Rules and inputs are fixed within each replicate. |
| Prediction | Analytical expectations serve as population-level benchmarks. Individual agents draw outcomes from the specified schedules. |
| Sensing | The demographic update uses the agent's age, fertility multiplier, and number of sons already fathered. |
| Interaction | The update creates a directed father–son relation at birth. There is no mating, migration, resource competition, or density feedback. |
| Stochasticity | Independent fertility-class assignments, annual Bernoulli survival draws, and annual Poisson reproduction draws conditional on age and class. |
| Collectives | Founder lines and branches are derived from recorded paternal paths. Each male belongs to one founding line. |
| Observation | Recorded outcomes include births, living counts, founder representation, full pedigree, branch descendant shares, and share-based criteria for the most recent qualifying paternal ancestor. |

A two-class fertility mixture is a parsimonious way to add differences between men beyond variation in annual birth counts. Father and son classes are drawn independently. The two class multipliers represent scenario settings. Schoumaker (2019) motivates the timing of male reproduction, Murphy (2004) motivates age-structured pedigree simulation, and Guyon et al. (2024) and Song et al. (2015) motivate distinguishing survival and unequal contributions of paternal lines.

# Details

## 5. Initialization

At year zero the model creates 100 living male newborns. Their IDs are 0 through 99, their father IDs are `-1`, and their founder labels are 1 through 100. Birth year, pedigree generation, and number of sons are zero. Each multiplier is independently 0.5 or 1.5 with equal probability. The state starts with no target-generation births and first-arrival year `-1`.

| Parameter | Paper baseline | Critical comparison |
|:---|---:|---:|
| Newborn founders | 100 | 100 |
| Sons allowed per father | 21 | 21 |
| Expected lifetime sons per newborn | 1.017966766083255 | 1.000000000000000 |
| Fertility-age center in years | 42.514117485143124 | Same |
| Width of the fertility age profile | 10 years | Same |
| Eligible attained ages | 15–79 | Same |
| Last scheduled year | 4,250 | Same |
| Target pedigree generation | 100 | Same |
| Maximum stored male records | 160,000 | Same |
| Seeds | 20261205 through 20261460 | Same |

The dashboard default for required descendant share is 64%. The interface permits integer thresholds from 1% to 100%. Strict majority uses a separate test of more than one half. Observers can select two ordinal ancestor generations for the pedigree partition. The paper specifies G78 for its share analysis.

## 6. Input data

The model embeds 101 annual survival probabilities $p_0,ldots,p_{100}$ in `somalia-survival`. They correspond to the male Somalia 2004 period life table identified in the model's source as United Nations *World Population Prospects 2024*. The package exposes the exact model values with attained age in the derived birth-schedule tables. The terminal annual probability is set to zero, closing the open terminal age interval in the simulation. Every simulation year uses the same schedule.

The fertility-age center is the value recorded for Somalia in Schoumaker's associated data. The estimate uses the 2006 Somalia Multiple Indicator Cluster Survey with reference year 2004. V501 uses the value to center a Gaussian-shaped schedule. The spread, age bounds, mixture multipliers, and cap are modeling choices. The resulting birth-weighted mean age is determined after weighting by survival and applying the cap. The simulation treats the country-period data as demographic inputs for a scenario with 100 model founders.

## 7. Submodels

### 7.1 Survival and age-specific reproduction

Let $ell_0=1$ and $ell_a=\prod_{j=0}^{a-1}p_j$ be survival from birth to age $a$. Conditional on reaching age $a$, a male of multiplier $c\in\{0.5,1.5\}$ receives an independent Poisson draw with mean $c s w_a$. The normalized weight $w_a$ is proportional to $\exp[-(a-42.5141)^2/(2\,10^2)]$ on ages 15–79 and zero elsewhere. The age center is adjustable. With current recorded sons $S$, the accepted count is the smaller of the draw and $21-S$.

Let $W_a=\sum_{j\leq a}w_j$ and $C(\lambda)=E[\min\{X,21\}]$ for $X\sim\mathrm{Poisson}(\lambda)$. Mixing over the two fertility classes gives

$$
C_a(s)=\tfrac12 C(0.5sW_a)+\tfrac12 C(1.5sW_a).
$$

The implementation solves $m=\sum_a \ell_a(1-p_a)C_a(s)$ for $s$ by bisection. Thus $m$ is the expected completed son count averaged across newborn males, including those who die before reproducing. The upper attainable limit is $21\ell_{15}$. At $m=0$ the fertility scale is zero. The numerical Poisson routine uses the tail probability for 21 or more and rounds rates above 100 to the cap for the analytical probability vector.

### 7.2 Paternal inheritance and recording

A newborn receives the father's ID and founder label. He enters the next pedigree generation and draws a new fertility multiplier. Agent IDs increase with birth order. The ordered record permits a backwards pedigree traversal because every internal father ID is smaller than that of his son. Birth, death, and generation metrics come from the records. Display coordinates and display sampling operate after the demographic state is determined.

### 7.3 Census definitions and lineage outcomes

At cutoff $T$ and target generation $G$, the available censuses are cumulative births in $G$ by $T$, all living males at $T$, living males in $G-2$ through $G$, and living males in $G-3$ through $G$. The target birth cohort includes members who died before $T$. The windowed groups use pedigree generation and survival jointly.

Within a selected set of $N$ males, let $n_f$ count those with founder $f$. Report the number of positive counts, $F$, and the loss of founder representation $1-F/100$. The model also reports $1/\sum_f(n_f/N)^2$ and the minimum number of ranked founder lines whose combined share reaches the selected threshold. Founder counts include a founder himself when he belongs to the selected census. Numerical concentration shares are defined for nonempty censuses.

A strict descendant excludes the ancestor himself. For each member of the selected set, `ancestry-profile` first contributes one to his father's descendant count. Traversal from the largest ID backwards propagates those counts along the unique paternal path. At each generation the profile records the largest branch and its ancestor ID. For ties in branch size the smaller ID is preferred. If two generations are requested in the partition, the primary branch is removed before counting the secondary branch among the remaining selected males. Remaining males are assigned to their founder groups.

At threshold $q$ percent an ancestor with $D$ descendants qualifies if $100D\ge qN$ for $N>0$. Strict majority uses $2D>N$. The most recent qualifying generation is the largest ordinal generation meeting the chosen test. The batch reports both whether a branch at the chosen generation passes and whether that generation is the latest to pass. Share probabilities use resolved replicates with at least two census members. Batch size filters can further restrict the census denominator. The analysis includes empty resolved outcomes in population and founder-count distributions.

### 7.4 Analytical benchmarks

Expected sons born at age $a$ per newborn male are $\beta_a=\ell_a[C_a(s)-C_{a-1}(s)]$. With 100 births in year zero, the expected birth series follows convolution with $\beta$. Expected living males at a given year are the convolution of expected births and $\ell$. Applying the birth schedule repeatedly along exactly $G$ links gives expected births in $G$ by the calendar cutoff.

For a fully observed generation, let $f(z)$ be the probability-generating function of the completed capped lifetime son count. The model computes it from the terminal-age mixture with weights $\ell_a(1-p_a)$. Starting with one founder, generation-$g$ nonrepresentation has probability $q_g=f^{\circ g}(0)$. Independent founder lines give expected representation $100(1-q_g)$ and probability of any represented line $1-q_g^{100}$. Expected births in the full generation are $100m^g$ (Harris, 1963). These quantities address a different follow-up interval from the calendar-capped estimands.

### 7.5 Observation, plot, and export

The GUI provides calendar-year plots, founder rankings, a top or generation view of paternal links, and count-based and probability-based ancestry readouts. A redraw may sample the display to at most 2,400 agents. All statistical measures use the entire selected census. The rank-size display compares bounded geometric and power-law likelihoods descriptively when the branch sample is large enough. The paper's estimands use ancestry counts and seeded replication, with a separate analysis of branching and census sensitivity.

`Export results` writes CSVs for the complete pedigree, annual census, ancestors, founder counts, selected branch partition, settings, and benchmark. If a batch was prepared and run, export also includes the replication results. It saves a 17-by-11-inch SVG of the rendered network. The final archive provides one such export for seed 20261205. The paper's broader batches keep full founder-count and maximum-by-generation vectors for each analyzed census.

# Implementation map and checks

| Model component | Procedure |
|:---|:---|
| Validate settings and seed | `requested-settings`, `setup` |
| Load input and form lifetime law | `initialize-inputs`, `somalia-survival`, `make-schedule` |
| Initialize agents and advance a year | `new-simulation`, `advance-simulation` |
| Select a census and count lines | `census-ids`, `founder-counts-for` |
| Trace ancestry and determine depth | `ancestry-profile`, `latest-qualifying`, `latest-majority` |
| Compute benchmark | `expected-born-and-living`, `expected-target-born`, `branching-benchmark` |
| Replicate, render, and export | `batch-step`, `redraw-network`, `save-results` |

The package records the exact model bytes and experiment settings. Verification uses a fixed-seed run, accounting of one founder per male and one father per son, population and ancestor-vector invariants across all replications, and an independent calculation of the lifetime law and age-based expectations. Model evaluation concerns internal consistency and uncertainty under specified demography. Additional historical inputs and external genealogies would be needed to evaluate region-specific historical claims.

# Sources

Grimm, V., Railsback, S. F., Vincenot, C. E., Berger, U., Gallagher, C., DeAngelis, D. L., Edmonds, B., Ge, J., Giske, J., Groeneveld, J., Johnston, A. S. A., Milles, A., Nabe-Nielsen, J., Polhill, J. G., Radchuk, V., Rohwäder, M.-S., Stillman, R. A., Thiele, J. C., & Ayllón, D. (2020). The ODD protocol for describing agent-based and other simulation models: A second update to improve clarity, replication, and structural realism. *Journal of Artificial Societies and Social Simulation, 23*(2), 7. [https://doi.org/10.18564/jasss.4259](https://doi.org/10.18564/jasss.4259)

Guyon, L., Guez, J., Toupance, B., Heyer, E., & Chaix, R. (2024). Patrilineal segmentary systems provide a peaceful explanation for the post-Neolithic Y-chromosome bottleneck. *Nature Communications, 15*, 3243. [https://doi.org/10.1038/s41467-024-47618-5](https://doi.org/10.1038/s41467-024-47618-5)

Harris, T. E. (1963). *The theory of branching processes*. Springer. [Publisher edition](https://link.springer.com/book/9783642518683)

Murphy, M. (2004). Tracing very long-term kinship networks using SOCSIM. *Demographic Research, 10*, 171–196. [https://doi.org/10.4054/DemRes.2004.10.7](https://doi.org/10.4054/DemRes.2004.10.7)

Schoumaker, B. (2019). Male fertility around the world and over time: How different is it from female fertility? *Population and Development Review, 45*(3), 459–487. [https://doi.org/10.1111/padr.12273](https://doi.org/10.1111/padr.12273) · [Associated country data](https://perso.uclouvain.be/bruno.schoumaker/data/)

Song, X., Campbell, C. D., & Lee, J. Z. (2015). Ancestry matters: Patrilineage growth and extinction. *American Sociological Review, 80*(3), 574–602. [https://doi.org/10.1177/0003122415576516](https://doi.org/10.1177/0003122415576516)

United Nations, Department of Economic and Social Affairs, Population Division. (2024). *World Population Prospects 2024* [Data set]. [https://population.un.org/wpp/](https://population.un.org/wpp/)
