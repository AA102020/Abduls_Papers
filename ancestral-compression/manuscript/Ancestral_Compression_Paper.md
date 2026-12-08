---
title: "Ancestral Compression in a Closed Patrilineal Population"
subtitle: "An age-structured agent-based experiment in NetLogo"
author: "Abdul A. Ahmed"
lang: en-US
---

# Abstract

Population growth and continuity of ancestral representation are distinct demographic outcomes. We develop an age-structured agent-based model to examine how 100 founding paternal lines contribute to later generations under mortality and unequal expected fertility. The model is documented with the Overview, Design concepts, and Details protocol and evaluated against age-based renewal and branching-process expectations. Two fertility settings were run for 256 seeds each through year 4,250. Under the baseline mean of 1.018 expected sons per newborn male, generation 100 appeared in 234 runs and represented a median of two founding lines among nonempty cohorts. One founder accounted for a strict majority in 194 of those 234 runs (82.9%). A generation-78 ancestor accounted for at least 64% of generation-100 births in 15 of 234 runs (6.4%). Under the critical mean of 1.000, generation 100 appeared in 155 runs. Among the 154 cohorts with at least two males, the latter share was reached in 50 runs (32.5%). Thus, early founder dominance can coexist with a low probability of dominance by an ancestor at a particular recent generation. Estimated branch probabilities depend on the fertility regime, the calendar cutoff, and the census definition.

**Keywords**  Agent-based modeling, patrilineal descent, founder representation, genealogical demography, stochastic fertility, ODD

# 1. Introduction

A population can contain more people than its founding cohort while representing fewer original ancestral lines. Under patrilineal descent, every male inherits one founding identifier through a continuous father-to-son path. Changes in population size and changes in the distribution of founder representation therefore answer different questions. The former counts living males or births. The latter establishes which original lines contributed to the selected population and how strongly their descendants are concentrated.

The study uses **ancestral compression** to describe this concentration and measurement problem. We assess three features of the pedigree. The first is **founder representation**, the number of original lines present in a stated census. The second is **founder dominance**, the share of the largest founding line. The third is **ancestral depth**, here the latest pedigree generation in which a single ancestor accounts for a specified share of the census. A single founder may contribute most of a cohort through many subsequent branches. That outcome makes founder dominance a weak guide to the depth of the common paternal ancestry associated with any fixed share.

Galton–Watson branching theory gives a starting point for the probability that a line stops reproducing over successive generations (Harris, 1963). Genealogical work traces further aspects of this process. Helgason et al. (2003) report highly skewed descendant counts for ancestral cohorts in Iceland. Song et al. (2015) distinguish survival and growth of paternal lines in historical Chinese genealogies. Murphy (2004) demonstrates how age-structured microsimulation can follow living descendants over long periods. Guyon et al. (2024) use a different population model to study how variation among paternal descent groups and group fission can jointly alter male effective population size. The present analysis uses individual fertility heterogeneity and measures recorded paternal descent. Its founder counts and branch shares describe pedigrees.

We follow the analytical progression used in Janssen's agent-based studies by stating the mechanism and measurable patterns before setting out the experiment, checking model behavior against explicit benchmarks, and then examining sensitivity to a change in assumptions (Janssen & Baggio, 2017; Janssen et al., 2022). The experiment addresses three questions.

1. How many of 100 founder lines are represented in generation 100 by year 4,250, and how often does one line account for a majority?
2. How often does one generation-78 ancestor account for at least 64% of the selected population, and how often is generation 78 the latest qualifying generation?
3. How do the answers change with a small change in mean lifetime sons and with the definition of the observation census?

# 2. Model description

## 2.1 Overview

Ancestral Compression V501 is implemented in NetLogo 6.4.0 (Wilensky, 1999). The model follows a closed population initialized with 100 newborn males at G0. A male's record contains his identifier, father and founder identifiers, pedigree generation, birth and death years, fertility multiplier, and sons fathered. A son inherits his father's founder label and enters the next pedigree generation. Elapsed time increases by one year per update. Male lives and pedigree generations therefore overlap in calendar time.

The update processes each male alive at the previous census. It draws survival to the next birthday and then gives eligible survivors an opportunity to father sons. Deaths and births are committed together for that year, and newborns first enter the survival process in the following year. V501 keeps deceased individuals in the pedigree. Recording stops at the scheduled year, population extinction, or the computational limit of 160,000 male records. The accompanying ODD protocol specifies entity state, update order, numerical parameters, rules, and code entry points following Grimm et al. (2020).

## 2.2 Design concepts and demographic rules

The aim is to isolate stochastic demographic contributions to concentration. Founder labels do not change an individual's reproduction. Every newborn draws a permanent fertility multiplier of 0.5 or 1.5 with equal probability, independently of his father's multiplier. The model embeds an annual survival schedule from the Somalia male period life table for 2004, identified in the model as part of *World Population Prospects 2024* (United Nations, 2024). Survival probabilities are applied repeatedly across the scenario. The terminal age interval is closed in the model.

Among survivors, reproduction is modeled on attained ages 15–79. The age weights form a normalized Gaussian profile with center 42.514 years and width 10 years. Schoumaker's (2019) associated country data supply the reference for the center. The profile's spread and the two fertility classes are modeling choices. On reaching age $a$, a male draws a Poisson count with mean $c s w_a$, where $c$ is his multiplier, $w_a$ the age weight, and $s$ the calibrated scale. Each male can father at most 21 sons over his life. The model adjusts $s$ so that $m$ is the expected total number of sons **per newborn male**, integrating across both fertility classes, mortality, and the cap. The model-based birth-weighted paternal age is 41.48 years in both settings.

## 2.3 Descent measures

Let $N$ be the number of males in the observation census, and let $n_f$ count members belonging to founder $f$. The number of represented founders is $F=\sum_{f=1}^{100}\mathbf{1}(n_f>0)$. Founder representation loss is $1-F/100$. For $N>0$, the largest founder share is $\max_f n_f/N$. We retain empty outcomes in the distribution of $F$, and report dominance for an eligible cohort. This keeps failure to reach the target generation visible in the results.

For an ancestor $i$ at generation $g$, $D_{ig}$ counts strict paternal descendants in the chosen census. A male contributes along his unique paternal path and does not contribute to his own strict-descendant count. Let $M_g=\max_i D_{ig}/N$. A generation reaches threshold $q$ when $M_g\ge q/100$. The latest qualifying generation is the largest such $g$. V501 permits $q$ from 1 to 100 and reports strict majority separately using $2D_{ig}>N$. A branch that accounts for exactly half the census qualifies at a 50% threshold. Strict majority starts with the next person above half.

For a fixed selected census, every strict descendant credited to a branch at $g$ also belongs to the paternal branch one generation earlier. The maximum share can therefore stay constant or increase when tracing backward. The event that G78 contains a branch reaching 64% and the event that G78 is the *latest* qualifying generation have different meanings. The first also occurs when a more recent branch qualifies.

# 3. Simulation experiments and verification

## 3.1 Fertility settings and observation censuses

Each setting used 256 seeds from 20261205 through 20261460. The baseline used the model's default $m=1.017966766083255$. The critical comparison set $m=1.000$, the branching-process replacement mean. Age-specific survival, founder count, fertility multipliers, cap, target generation, and the calendar cutoff were held fixed. The seed list was reused across settings for reproducibility. Different demographic histories consume random draws in different orders, so the two settings are summarized as separate Monte Carlo ensembles.

The primary census comprises **all births in G100 by year 4,250**, including those who died by that year. The secondary census comprises **all males alive at year 4,250**, irrespective of pedigree generation. Two additional censuses contain living males within G98–G100 and G97–G100. A run can reach G100 and subsequently become extinct before the cutoff. It can also retain living males at the cutoff while recording zero G100 births.

We report founder counts and first arrival in G100 across resolved runs, retaining zero outcomes. Ancestor-share probabilities and strict-majority founder rates use resolved runs with at least two members of the stated census. The 95% Wilson intervals describe Monte Carlo uncertainty for those conditions (Wilson, 1927). Frequencies across the 100 thresholds are computed on a common eligible sample within each curve. The plotted intervals are pointwise. No replicate hit the record limit.

## 3.2 Analytical and implementation checks

Let $\ell_a$ be survival from birth to age $a$ and $\beta_a$ expected sons born at age $a$ per newborn male, including the probability of survival to the relevant age. Starting from 100 newborns, the age-based renewal recursion gives expected first and later births by calendar year. Convolution with $\ell_a$ gives expected living counts. Iterating the birth kernel exactly 100 times and summing through year 4,250 gives expected G100 births on the same follow-up as the simulations.

The same calibrated offspring law also generates a Galton–Watson benchmark for full generations. If $f$ is the lifetime offspring probability-generating function, then $q_g=f^{\circ g}(0)$ is the probability that one founder is unrepresented in completed generation $g$. Expected founder representation is $100(1-q_g)$ and expected births are $100m^g$. The full-generation benchmark includes births after year 4,250. The age-based expectation supplies the direct comparison for the truncated census.

The analysis independently recomputes the calibrated lifetime law and renewal expectations. It checks one founder assignment per census member, valid branch counts and their generational order, target-arrival consistency, and the nesting of the two living-generation windows across replications. The exported seed trajectory permits checking one recorded father per nonfounder, chronological ordering, the son cap, and the stock-flow identity for every year. The batch settings, raw BehaviorSpace metrics, and analysis script accompany the paper.

# 4. Results

## 4.1 First arrival, population size, and founder representation

All 512 runs reached a resolved stop. G100 appeared in 234 baseline runs and 155 critical runs. Among runs that reached it, the median first arrival was year 3,948 in the baseline and 4,028 in the critical setting. Whole-population extinction by year 4,250 occurred in 23 baseline and 97 critical runs. Empty G100 cohorts occurred in 22 and 101 runs, respectively. These are distinct outcomes because they use different observations of the pedigree.

\Needspace{15\baselineskip}

| Outcome | Baseline, $m=1.018$ | Critical, $m=1.000$ |
|:---|---:|---:|
| G100 reached by year 4,250 | 234/256 (91.4%) | 155/256 (60.5%) |
| Living population extinct | 23/256 (9.0%) | 97/256 (37.9%) |
| Mean G100 births by cutoff | 516.6 | 70.6 |
| Analytical expected G100 births by cutoff | 507.9 | 85.6 |
| Mean living males at cutoff | 747.4 | 103.8 |
| Analytical expected living males at cutoff | 733.3 | 119.8 |
| Median represented founders in nonempty G100 | 2 | 1 |
| Exactly five founders in G100, all resolved runs | 15/256 (5.9%) | 1/256 (0.4%) |

*Table 1. Calendar-capped demographic outcomes. Mean populations include zero outcomes. Founder counts refer to founder labels represented in the G100 birth cohort.*

The baseline G100 cohort exceeded its starting founder count on average while representing only 2.30 original lines on average across all runs. Of the 234 nonempty G100 cohorts, 61 had exactly one represented founder, and 228 had one to five. A single founder accounted for a strict majority in 194 of 234 eligible baseline cohorts (82.9%, 95% interval 77.6–87.2%). In the critical setting the corresponding proportion was 147 of 154 (95.5%, 90.9–97.8%). The larger concentration in the critical cohorts is observed among a smaller fraction of runs reaching the target.

The analytical expectations provide a scale check. Baseline differences were 8.7 G100 births and 14.1 living males, approximately 0.3 and 0.4 Monte Carlo standard errors. The critical means were 15.0 and 16.0 below the analytical expectations, approximately 2.3 and 1.7 Monte Carlo standard errors. The critical G100 comparison shows the precision limits of a 256-run ensemble with a broad count distribution. Full-generation branching-process expectations for founder representation were 2.25 and 1.05. Completion of a pedigree generation and observation at a calendar year are distinct benchmarks.

![Figure 1. The distribution of represented founders in G100 and the cumulative distribution of males alive. The founder panel includes zero G100 births. The count axis in the living panel uses a symmetric logarithmic scale to retain extinction at zero.](../figures/figure_1_founder_representation.png){width=100%}

## 4.2 Dominant founders and recent paternal branches

The frequency of one dominant founding line exceeded the frequency of a dominant branch at G78. In baseline G100 cohorts a single G78 ancestor had a strict majority in 25 of 234 runs (10.7%, 95% interval 7.3–15.3%). The 64% test at G78 yielded 15 of 234 (6.4%, 3.9–10.3%). G78 was the latest 64%-qualifying generation in one run (0.4%, 0.1–2.4%). In the critical scenario, 50 of 154 G100 cohorts met the 64% test at G78, and one placed the latest qualifying ancestor exactly at G78. Figure 2 shows the probabilities across the full threshold range. The maximum branch may still have a substantial share at lower cutoffs.

| Outcome within G100 | Baseline, $n=234$ | Critical, $n=154$ |
|:---|---:|---:|
| A founder has a strict majority | 194 (82.9%) | 147 (95.5%) |
| A G78 ancestor has a strict majority | 25 (10.7%) | 65 (42.2%) |
| A G78 ancestor reaches 64% | 15 (6.4%) | 50 (32.5%) |
| The latest 64% ancestor is exactly at G78 | 1 (0.4%) | 1 (0.6%) |

*Table 2. Founder dominance and depth of concentration. Each denominator is the number of runs with at least two G100 births by the cutoff. Full event counts and Wilson intervals are included in the package.*

![Figure 2. Estimated probability that one G78 branch meets or exceeds the selected share. Shading represents pointwise 95% Wilson intervals. The dashed line marks 64%. All thresholds within a curve use the same eligible runs.](../figures/figure_2_g78_share_probability.png){width=100%}

## 4.3 Census sensitivity

The chosen census changes who can contribute to a branch. Under the baseline, 14 of 233 living censuses met the G78 64% condition. Restricting the living group to G98–G100 returned 31 of 221, and including G97 returned 33 of 221. The critical setting showed the same broad ordering between the all-living and the restricted living censuses. The restricted windows also exclude resolved runs with too few members in the window. The resulting frequencies describe the population selected by each rule.

| Census at year 4,250 | Baseline hits / eligible | Critical hits / eligible |
|:---|---:|---:|
| G100 births | 15/234 (6.4%) | 50/154 (32.5%) |
| All living males | 14/233 (6.0%) | 55/159 (34.6%) |
| Living G98–G100 | 31/221 (14.0%) | 64/128 (50.0%) |
| Living G97–G100 | 33/221 (14.9%) | 63/128 (49.2%) |

*Table 3. Probability that a G78 ancestor accounts for at least 64% of the indicated census. Each pair of counts specifies the event and eligibility denominator.*

As a check on changes in eligibility, the runs with both a living census and a G100 cohort of at least two males were also examined. The baseline returned 14 of 233 in each census, and the critical setting returned 49 of 153 in each. In the matched baseline sample, nine runs qualified in both censuses and five qualified under each definition alone. In the matched critical sample, 41 qualified in both and eight under each definition alone. The regional scenario therefore benefits from stating the calendar horizon and census before interpreting an ancestor share.

## 4.4 How one pedigree produces the aggregate measures

For baseline seed 20261205, the first G100 birth occurred in year 3,851. At year 4,250 there were 1,497 living males and 1,010 G100 births, tracing to two founders. Founder 37 accounted for 938 G100 births and founder 69 for 72. Within the same cohort, the largest G78 branch accounted for 93 males (9.2%). The latest ancestor with a strict majority was ID 3901 at G25, with 656 descendants (65.0%). At a 1% cutoff the latest qualifying ancestor was ID 44202 at G98, with 13 descendants (1.3%). One pedigree thus yields different answers as the observation moves from founder representation to local branch dominance and threshold depth.

Partitioning the example on G78 and G54 also illustrates why nested shares need disjoint accounting. The largest G78 branch accounts for 93 males. Among the remainder, the largest G54 branch accounts for 244. After these assignments, 601 males remain in founder line 37 and 72 in founder line 69. The four counts sum to the original G100 census.

![Figure 3. Annual living count for seed 20261205 with the renewal expectation, and the largest paternal branch share of G100 births by ancestor generation. A theoretical expectation summarizes replicate behavior across seeds. The individual path illustrates stochastic variation.](../figures/figure_3_seeded_run.png){width=100%}

![Figure 4. V501 top view of the recorded paternal network for seed 20261205. Each edge follows a recorded father-to-son link. Rings mark pedigree generation. The display samples 2,400 of 55,391 records, and founder counts refer to all 1,010 G100 births. The archive includes the original 17-by-11-inch vector export.](../figures/figure_4_paternal_network.png){width=89%}

# 5. Discussion

The simulations support a specific mechanism for ancestral compression. Random survival and birth events remove some lines early. Fertility variation and continued stochastic reproduction redistribute the size of the lines that remain. Population growth can occur because surviving lines more than make up for the losses. The baseline illustrates this pattern. Its G100 population typically exceeds the founder cohort in size, while a small fraction of founders supplies those births.

The critical setting shows why founder compression and recent ancestry should be considered together with cohort availability. Reducing mean lifetime sons by about 0.018 lowered the probability of reaching G100 and reduced the number of represented founding lines. Among eligible cohorts, it raised the probability of a recent large branch. That conditional result concerns the pedigrees that appear under each scenario. A joint probability across all resolved runs is also identifiable. In the baseline 15 of 256 runs had an eligible G100 census and met the G78 64% test, compared with 50 of 256 in the critical setting. Reporting both quantities makes the selection of the denominator visible.

The model's strengths derive from the separation of age and generation and the exact linkage of measures to observed sets. Different measures capture different processes even when they are calculated on the same recorded people. An ancestor who accounts for at least 64% of a cohort from G78 or later need not have his latest qualifying appearance precisely at G78. The example pedigree also shows that a large founder share can be distributed across many recent branches. This is the relationship between founder loss and ancestral depth that an age-structured model can describe.

The experimental setting uses a closed male population with fixed annual survival, independently drawn fertility classes, and no social or migration mechanisms. Its demographic inputs are a period schedule and a fertility-age reference, applied over a long synthetic horizon. The probabilities are conditional on those rules and settings. Historical application would require time-varying regional inputs and external information on migration, reproductive inequality, and lineage histories. Reproductive status can persist over generations in empirical settings (Song et al., 2015). A future experiment could hold mean lifetime sons fixed while varying fertility dispersion, and could then compare independent assignment against persistent group-level differences inspired by Guyon et al. (2024). That design would isolate variation in reproductive shares more directly than changing the mean.

# 6. Conclusion

Ancestral compression can be measured with the number of represented founder lines, the shares they contribute, and the depth of threshold-qualified paternal ancestry. These are complementary outcomes. In the default V501 scenario most G100 cohorts were dominated by one founder, while a 64% branch at G78 was uncommon and an exact latest qualifying generation of 78 was rarer. Small differences in expected sons changed cohort availability and the frequency of recent dominance. An explicit annual clock and a stated census are therefore essential to interpreting any reported ancestry probability.

# Model and data availability

The final package includes the V501 NetLogo model, the separate ODD protocol, the two BehaviorSpace experiments, the complete replication outputs, the example pedigree and vector network, and code that rebuilds the numerical summaries and plots. The model and analysis versions and reproduction commands are provided in the README. The data are simulated. Table entries use the specified seed ranges, cutoff, and observation definitions.

# References

\small

Grimm, V., Railsback, S. F., Vincenot, C. E., Berger, U., Gallagher, C., DeAngelis, D. L., Edmonds, B., Ge, J., Giske, J., Groeneveld, J., Johnston, A. S. A., Milles, A., Nabe-Nielsen, J., Polhill, J. G., Radchuk, V., Rohwäder, M.-S., Stillman, R. A., Thiele, J. C., & Ayllón, D. (2020). The ODD protocol for describing agent-based and other simulation models: A second update to improve clarity, replication, and structural realism. *Journal of Artificial Societies and Social Simulation, 23*(2), 7. [https://doi.org/10.18564/jasss.4259](https://doi.org/10.18564/jasss.4259)

Guyon, L., Guez, J., Toupance, B., Heyer, E., & Chaix, R. (2024). Patrilineal segmentary systems provide a peaceful explanation for the post-Neolithic Y-chromosome bottleneck. *Nature Communications, 15*, 3243. [https://doi.org/10.1038/s41467-024-47618-5](https://doi.org/10.1038/s41467-024-47618-5)

Harris, T. E. (1963). *The theory of branching processes*. Springer. [Publisher edition](https://link.springer.com/book/9783642518683)

Helgason, A., Hrafnkelsson, B., Gulcher, J. R., Ward, R., & Stefánsson, K. (2003). A populationwide coalescent analysis of Icelandic matrilineal and patrilineal genealogies: Evidence for a faster evolutionary rate of mtDNA lineages than Y chromosomes. *American Journal of Human Genetics, 72*(6), 1370–1388. [https://doi.org/10.1086/375453](https://doi.org/10.1086/375453)

Janssen, M. A., & Baggio, J. A. (2017). Using agent-based models to compare behavioral theories on experimental data: Application for irrigation games. *Journal of Environmental Psychology, 52*, 194–203. [https://doi.org/10.1016/j.jenvp.2016.04.018](https://doi.org/10.1016/j.jenvp.2016.04.018)

Janssen, M. A., DeCaro, D. A., & Lee, A. (2022). An agent-based model of the interaction between inequality, trust, and communication in common pool experiments. *Journal of Artificial Societies and Social Simulation, 25*(4), 3. [https://doi.org/10.18564/jasss.4922](https://doi.org/10.18564/jasss.4922)

Murphy, M. (2004). Tracing very long-term kinship networks using SOCSIM. *Demographic Research, 10*, 171–196. [https://doi.org/10.4054/DemRes.2004.10.7](https://doi.org/10.4054/DemRes.2004.10.7)

Schoumaker, B. (2019). Male fertility around the world and over time: How different is it from female fertility? *Population and Development Review, 45*(3), 459–487. [https://doi.org/10.1111/padr.12273](https://doi.org/10.1111/padr.12273) · [Associated country data](https://perso.uclouvain.be/bruno.schoumaker/data/)

Song, X., Campbell, C. D., & Lee, J. Z. (2015). Ancestry matters: Patrilineage growth and extinction. *American Sociological Review, 80*(3), 574–602. [https://doi.org/10.1177/0003122415576516](https://doi.org/10.1177/0003122415576516)

United Nations, Department of Economic and Social Affairs, Population Division. (2024). *World Population Prospects 2024* [Data set]. [https://population.un.org/wpp/](https://population.un.org/wpp/)

Wilensky, U. (1999). *NetLogo* [Computer software]. Center for Connected Learning and Computer-Based Modeling, Northwestern University. [https://www.netlogo.org/](https://www.netlogo.org/)

Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association, 22*(158), 209–212. [https://doi.org/10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953)
