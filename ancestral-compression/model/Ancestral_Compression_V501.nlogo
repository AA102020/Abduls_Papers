extensions [array table csv]

breed [pedigree-points pedigree-point]
directed-link-breed [paternal-links paternal-link]
pedigree-points-own [male-id]
paternal-links-own [line-founder]

globals [
  founders son-cap survival survival-from-birth
  simulation run-settings run-schedule
  census-log living-lines target-total target-lines
  drawn-count view-total
  traced-year traced-selection branch-data partition-data power-result
  batch-settings batch-schedule batch-size batch-outcomes batch-attempts
  batch-results
]

; Each record holds father ID, founder ID, generation, birth year, death year,
; lifetime sons so far, and the fertility multiplier. IDs start at zero.
; A simulation table holds records, living IDs, and the census counters.

to setup
  let settings requested-settings
  clear-all
  initialize-inputs
  set run-settings settings
  set run-schedule make-schedule settings
  random-seed item 0 settings
  set simulation new-simulation
  set census-log []
  set traced-year -1
  set batch-settings []
  set batch-attempts 0
  set batch-outcomes []
  set batch-results []
  reset-ticks
  capture-census
  if show-network? [ redraw-network ]
end

to initialize-inputs
  set founders 100
  set son-cap 21
  set survival somalia-survival
  set survival-from-birth [1]
  foreach but-last survival [ chance ->
    set survival-from-birth lput (chance * last survival-from-birth) survival-from-birth
  ]
end

to-report requested-settings
  if run-seed != int run-seed or run-seed < -2147483648 or run-seed > 2147483647 [
    error "Seed must be an integer from -2147483648 to 2147483647."
  ]
  if horizon-years < 1 or horizon-years != int horizon-years [
    error "Final year must be a positive integer."
  ]
  if analysis-generation < 1 or analysis-generation > 200 or analysis-generation != int analysis-generation [
    error "Target generation must be an integer from 1 to 200."
  ]
  if records-limit < 100 or records-limit != int records-limit [
    error "The computational record limit must be an integer of at least 100."
  ]
  if mean-sons < 0 [
    error "Mean lifetime sons must be zero or greater."
  ]
  report (list run-seed horizon-years analysis-generation mean-sons fatherhood-center records-limit)
end

to-report new-simulation
  let state table:make
  let people table:make
  foreach (range founders) [ id ->
    table:put people id (list -1 (id + 1) 0 0 -1 0 draw-fertility)
  ]
  foreach (list
    (list "people" people) (list "living" (range founders))
    ["year" 0] (list "size" founders) ["max-generation" 0]
    ["status" "Running"] ["first-target-year" -1] ["births" 0] ["deaths" 0]
    ["target-born" []] ["target-lines" []]
  ) [ entry -> table:put state first entry last entry ]
  report state
end

to-report draw-fertility
  report ifelse-value (random 2 = 0) [0.5] [1.5]
end

to-report poisson-probabilities [intensity]
  ; Probability vector for min(Poisson(intensity), 21).
  if intensity > 100 [ report sentence (n-values son-cap [0]) [1] ]
  let term exp (- intensity)
  let probabilities (list term)
  foreach (range 1 son-cap) [ k ->
    set term term * intensity / k
    set probabilities lput term probabilities
  ]
  report lput (max (list 0 (1 - sum probabilities))) probabilities
end

to-report capped-mean [intensity]
  if intensity = 0 [ report 0 ]
  if intensity > 100 [ report son-cap ]
  report sum (map [[prob k] -> prob * k] (poisson-probabilities intensity) (range (son-cap + 1)))
end

to-report lifetime-mean [scale cumulative]
  let death-at-age (map [[s p] -> s * (1 - p)] survival-from-birth survival)
  report sum (map [[mass weight] ->
    mass * ((capped-mean (0.5 * scale * weight) + capped-mean (1.5 * scale * weight)) / 2)
  ] death-at-age cumulative)
end

to-report make-schedule [settings]
  let target item 3 settings
  let center item 4 settings
  let age-count length survival
  let weights n-values age-count [ age ->
    ifelse-value (age >= 15 and age <= 79) [exp (-0.5 * (((age - center) / 10) ^ 2))] [0]
  ]
  let weight-total sum weights
  set weights map [weight -> weight / weight-total] weights
  let total-weight 0
  let cumulative []
  ; Build cumulative exposure, then solve for the requested mean at birth.
  foreach weights [ weight ->
    set total-weight total-weight + weight
    set cumulative lput total-weight cumulative
  ]
  let upper-bound son-cap * item 15 survival-from-birth
  if target >= upper-bound [
    error (word "Mean lifetime sons must be below " precision upper-bound 3 " under this survival schedule and the 21-son cap.")
  ]
  let scale 0
  if target > 0 [
    let low 0
    let high max (list 1 target)
    while [lifetime-mean high cumulative < target and high < 1.0E8] [ set high high * 2 ]
    if lifetime-mean high cumulative < target [
      error "The fertility schedule cannot reach this mean at the available precision."
    ]
    repeat 44 [
      set scale (low + high) / 2
      ifelse lifetime-mean scale cumulative < target [ set low scale ] [ set high scale ]
    ]
    set scale (low + high) / 2
  ]
  let rates map [w -> w * scale] weights
  let means map [c -> (capped-mean (0.5 * scale * c) + capped-mean (1.5 * scale * c)) / 2] cumulative
  let increments (map [[here before] -> max (list 0 (here - before))] means (fput 0 but-last means))
  let birth-mass (map [[s fertility] -> s * fertility] survival-from-birth increments)
  let lifetime-law n-values (son-cap + 1) [0]
  foreach (range age-count) [ age ->
    let death-mass (item age survival-from-birth) * (1 - item age survival)
    let intensity scale * item age cumulative
    let lower-law poisson-probabilities (0.5 * intensity)
    let upper-law poisson-probabilities (1.5 * intensity)
    set lifetime-law (map [[p q r] -> p + death-mass * ((q + r) / 2)] lifetime-law lower-law upper-law)
  ]
  report (list (array:from-list rates) birth-mass lifetime-law)
end

to advance-simulation [state settings schedule]
  if table:get state "status" != "Running" [ stop ]
  let year-now (1 + table:get state "year")
  let people table:get state "people"
  let survivors []
  let deaths []
  let families []
  let births 0
  let rates first schedule
  ; Survive to the next birthday, then reproduce at the attained age.
  foreach (table:get state "living") [ id ->
    let male table:get people id
    let age year-now - item 3 male
    ifelse random-float 1 < item (age - 1) survival [
      set survivors fput id survivors
      let rate array:item rates age
      if rate > 0 and item 5 male < son-cap [
        let sons min (list (son-cap - item 5 male) (random-poisson (rate * item 6 male)))
        if sons > 0 [
          set families fput (list id sons) families
          set births births + sons
        ]
      ]
    ] [
      set deaths fput id deaths
    ]
  ]
  let next-id table:get state "size"
  if next-id + births > item 5 settings [
    table:put state "status" "Record limit"
    stop
  ]
  foreach deaths [ id ->
    table:put people id (replace-item 4 (table:get people id) year-now)
  ]
  let newborns []
  let generation-max table:get state "max-generation"
  let target item 2 settings
  let target-born table:get state "target-born"
  let target-founders table:get state "target-lines"
  foreach (reverse families) [ family ->
    let parent first family
    let sons last family
    let male table:get people parent
    let gen 1 + item 2 male
    let founder item 1 male
    set generation-max max (list generation-max gen)
    table:put people parent (replace-item 5 male (item 5 male + sons))
    repeat sons [
      table:put people next-id (list parent founder gen year-now -1 0 draw-fertility)
      set newborns fput next-id newborns
      if gen = target [ set target-born fput next-id target-born ]
      set next-id next-id + 1
    ]
    if gen = target and not member? founder target-founders [
      set target-founders fput founder target-founders
    ]
  ]
  if table:get state "first-target-year" = -1 and generation-max >= target [
    table:put state "first-target-year" year-now
  ]
  let remaining sentence (reverse survivors) (reverse newborns)
  table:put state "living" remaining
  table:put state "year" year-now
  table:put state "births" births
  table:put state "deaths" length deaths
  table:put state "size" next-id
  table:put state "max-generation" generation-max
  table:put state "target-born" target-born
  table:put state "target-lines" target-founders
  if year-now >= item 1 settings [ table:put state "status" "Final year" ]
  if empty? remaining [ table:put state "status" "Extinct" ]
end

to step-year
  advance-live true
end

to run-years
  if is-number? simulation [ stop ]
  if table:get simulation "status" != "Running" [ stop ]
  advance-live false
  if table:get simulation "status" != "Running" [ stop ]
end

to advance-live [single?]
  if is-number? simulation [ stop ]
  if table:get simulation "status" != "Running" [ stop ]
  advance-simulation simulation run-settings run-schedule
  if table:get simulation "year" = ticks [
    if show-network? [ redraw-network ]
    stop
  ]
  tick
  capture-census
  if show-network? and (single? or ticks mod redraw-every = 0 or run-status != "Running") [
    redraw-network
  ]
end

to capture-census
  let living table:get simulation "living"
  let counts founder-counts-for simulation living
  set living-lines length filter [n -> n > 0] counts
  set target-total length (table:get simulation "target-born")
  set target-lines length (table:get simulation "target-lines")
  set census-log fput (list ticks length living (table:get simulation "births")
    (table:get simulation "deaths") living-lines target-total target-lines
    (table:get simulation "max-generation")) census-log
  set-current-plot "Population"
  set-current-plot-pen "Living"
  plotxy ticks length living
  set-current-plot-pen "Births"
  plotxy ticks (table:get simulation "births")
  set-current-plot "Founder lines"
  set-current-plot-pen "Living"
  plotxy ticks living-lines
  set-current-plot-pen "Target cohort"
  plotxy ticks target-lines
end

to-report run-status
  if is-number? simulation [ report "Click Setup" ]
  let state table:get simulation "status"
  if state = "Record limit" [ report "Record limit at last complete census" ]
  report state
end

to-report census-population
  if is-number? simulation [ report 0 ]
  report length (table:get simulation "living")
end

to-report deepest-generation
  if is-number? simulation [ report 0 ]
  report table:get simulation "max-generation"
end

to-report target-first-year
  if is-number? simulation [ report "" ]
  let y table:get simulation "first-target-year"
  report ifelse-value (y < 0) ["Pending"] [y]
end

to-report target-label
  if is-number? simulation [ report "" ]
  report (word "G" item 2 run-settings " through year " ticks)
end

to-report current-cohorts
  if is-number? simulation [ report "" ]
  let people table:get simulation "people"
  let counts table:make
  foreach (table:get simulation "living") [ id ->
    let gen item 2 (table:get people id)
    table:put counts gen (1 + table:get-or-default counts gen 0)
  ]
  let generations reverse sort table:keys counts
  report reduce [[earlier later] -> (word earlier "  " later)] (fput "" (map [g ->
    (word "G" g ":" table:get counts g)
  ] (sublist generations 0 (min (list 8 length generations)))))
end

to-report founder-counts-for [state ids]
  let people table:get state "people"
  let counts array:from-list (n-values founders [0])
  foreach ids [ id ->
    let slot (item 1 (table:get people id)) - 1
    array:set counts slot (1 + array:item counts slot)
  ]
  report array:to-list counts
end

to-report census-ids [state settings selection]
  if selection = "Target birth cohort" [ report table:get state "target-born" ]
  let living table:get state "living"
  if selection = "All living males" [ report living ]
  let top item 2 settings
  let bottom max (list 0 (top - ifelse-value (selection = "Living G to G-3") [3] [2]))
  let people table:get state "people"
  report filter [id -> in-generation-window? (table:get people id) bottom top] living
end

to-report in-generation-window? [male bottom top]
  report item 2 male >= bottom and item 2 male <= top
end

to-report rank-founders [counts]
  let ids filter [i -> item (i - 1) counts > 0] (range 1 (founders + 1))
  report sort-by [[a b] ->
    (item (a - 1) counts > item (b - 1) counts) or
    (item (a - 1) counts = item (b - 1) counts and a < b)
  ] ids
end

; Analysis of either all living males, a living generation window, or a birth cohort.

to-report ancestry-profile [state selected]
  let people table:get state "people"
  let record-total table:get state "size"
  let counts array:from-list (n-values record-total [0])
  let depth 1 + table:get state "max-generation"
  let largest array:from-list (n-values depth [0])
  let best-ids array:from-list (n-values depth [-1])
  ; Start each male's contribution at his father, excluding self-descendants.
  foreach selected [ id ->
    let father first (table:get people id)
    if father >= 0 [ array:set counts father (1 + array:item counts father) ]
  ]
  let id record-total - 1
  while [id >= 0] [
    let descendants array:item counts id
    if descendants > 0 [
      let record table:get people id
      let father first record
      let gen item 2 record
      if descendants >= array:item largest gen [
        array:set largest gen descendants
        array:set best-ids gen id
      ]
      if father >= 0 [ array:set counts father (descendants + array:item counts father) ]
    ]
    set id id - 1
  ]
  report (list counts (array:to-list largest) (array:to-list best-ids))
end

to-report branch-count [maxima gen]
  if gen < 0 or gen >= length maxima [ report 0 ]
  report item gen maxima
end

to-report qualifies? [count-males denominator share]
  report denominator > 0 and 100 * count-males >= share * denominator
end

to-report strict-majority? [count-males denominator]
  report denominator > 0 and 2 * count-males > denominator
end

to-report latest-qualifying [maxima denominator share]
  report latest-generation maxima [n -> qualifies? n denominator share]
end

to-report latest-majority [maxima denominator]
  report latest-generation maxima [n -> strict-majority? n denominator]
end

to-report latest-generation [maxima reaches-cutoff?]
  let gen length maxima - 1
  while [gen >= 0] [
    if (runresult reaches-cutoff? (item gen maxima)) [ report gen ]
    set gen gen - 1
  ]
  report -1
end

to-report branches-at [state counts gen]
  let people table:get state "people"
  let rows []
  let id 0
  while [id < array:length counts] [
    let descendants array:item counts id
    if descendants > 0 and item 2 (table:get people id) = gen [
      set rows fput (list id descendants) rows
    ]
    set id id + 1
  ]
  report sort-by [[a b] -> last a > last b or (last a = last b and first a < first b)] rows
end

to-report ancestor-at [people id gen]
  let person first (table:get people id)
  while [person >= 0] [
    let record table:get people person
    if item 2 record = gen [ report person ]
    if item 2 record < gen [ report -1 ]
    set person first record
  ]
  report -1
end

to-report excluded-branch [people ids gen excluded-id]
  if excluded-id < 0 [ report ids ]
  report filter [id -> ancestor-at people id gen != excluded-id] ids
end

to-report largest-branch [people ids gen]
  let counts table:make
  foreach ids [ id ->
    let ancestor ancestor-at people id gen
    if ancestor >= 0 [ table:put counts ancestor (1 + table:get-or-default counts ancestor 0) ]
  ]
  if table:length counts = 0 [ report [-1 0] ]
  let highest max table:values counts
  let winner min filter [id -> table:get counts id = highest] table:keys counts
  report (list winner highest)
end

to-report disjoint-branches [state ids primary-id other-gen]
  let people table:get state "people"
  let primary-size 0
  let alternate [-1 0]
  let leftover ids
  if primary-id >= 0 [
    set leftover excluded-branch people ids ancestor-generation primary-id
    set primary-size length ids - length leftover
  ]
  if other-gen < ancestor-generation [
    set alternate largest-branch people leftover other-gen
    set leftover excluded-branch people leftover other-gen (first alternate)
  ]
  report (list (list primary-id primary-size) alternate
    (founder-counts-for state leftover) length leftover)
end

to trace-ancestry
  if is-number? simulation [ stop ]
  set traced-year ticks
  set traced-selection (list analysis-group ancestor-generation secondary-generation)
  let ids census-ids simulation run-settings analysis-group
  set branch-data ancestry-profile simulation ids
  let maxima item 1 branch-data
  let primary ifelse-value (branch-count maxima ancestor-generation > 0)
    [item ancestor-generation item 2 branch-data] [-1]
  set partition-data disjoint-branches simulation ids primary secondary-generation
  set power-result ""
  set-current-plot "Branch sizes"
  clear-plot
  set-current-plot-pen "Observed"
  let ranks branches-at simulation (first branch-data) ancestor-generation
  let ordinal 1
  foreach ranks [ row ->
    plotxy (log ordinal 10) (log (last row) 10)
    set ordinal ordinal + 1
  ]
end

to-report current-trace?
  if is-number? simulation [ report false ]
  report traced-year = ticks and traced-selection = (list analysis-group ancestor-generation secondary-generation)
end

to-report labelled-branch [id n denominator]
  if id < 0 [ report "No qualifying branch" ]
  let record table:get (table:get simulation "people") id
  report (word "ID " id " · G" item 2 record " · " n "/" denominator " (" precision (100 * n / denominator) 1 "%)")
end

to-report branch-readout
  if not current-trace? [ report "Click Trace ancestry" ]
  let n length census-ids simulation run-settings analysis-group
  let primary first partition-data
  report labelled-branch first primary last primary n
end

to-report latest-readout
  if not current-trace? [ report "" ]
  let n length census-ids simulation run-settings analysis-group
  let maxima item 1 branch-data
  let g latest-qualifying maxima n share-percent
  if g < 0 [ report "No paternal ancestor reaches the share" ]
  report labelled-branch (item g (last branch-data)) (item g maxima) n
end

to-report latest-majority-readout
  if not current-trace? [ report "" ]
  let n length census-ids simulation run-settings analysis-group
  let maxima item 1 branch-data
  let g latest-majority maxima n
  if g < 0 [ report "No paternal ancestor has a strict majority" ]
  report labelled-branch (item g (last branch-data)) (item g maxima) n
end

to-report residual-readout
  if not current-trace? [ report "" ]
  let alternative item 1 partition-data
  let rest-size last partition-data
  let rest-founders length filter [n -> n > 0] item 2 partition-data
  let cohort length census-ids simulation run-settings analysis-group
  let residual ifelse-value (first alternative >= 0)
    [labelled-branch first alternative last alternative cohort] ["No second branch"]
  report (word residual " · remaining " rest-size " in " rest-founders " founder lines")
end

to-report concentration-summary
  if not current-trace? [ report "" ]
  let ids census-ids simulation run-settings analysis-group
  if empty? ids [ report "Empty census" ]
  let counts founder-counts-for simulation ids
  let n length ids
  let shares map [x -> x / n] counts
  let total 0
  let k 0
  foreach (reverse sort counts) [ count-males ->
    if not qualifies? total n share-percent [
      set k k + 1
      set total total + count-males
    ]
  ]
  let hhi sum map [r -> r * r] shares
  let compression 1 - length (filter [x -> x > 0] counts) / founders
  report (word "N " n " · compression " precision compression 3 " · effective founders "
    precision (1 / hhi) 2 " · " k " lines for " share-percent "%")
end

to fit-branch-sizes
  if not current-trace? [ trace-ancestry ]
  if not current-trace? [ stop ]
  let sizes map [row -> last row] branches-at simulation (first branch-data) ancestor-generation
  if length sizes < 12 or length (remove-duplicates sizes) < 2 [
    set power-result "Too few distinct surviving branches for a distribution comparison."
    stop
  ]
  let maximum-size length census-ids simulation run-settings analysis-group
  let power-values n-values maximum-size [i -> ln (i + 1)]
  let geometric-values n-values maximum-size [i -> i]
  let power-fit fit-exponential-family power-values (map [x -> ln x] sizes)
  let geometric-fit fit-exponential-family geometric-values (map [x -> x - 1] sizes)
  set power-result (word "Power law α " precision first power-fit 2 " · Δ log likelihood (power minus geometric) "
    precision (last power-fit - last geometric-fit) 2 " · " length sizes " branches")
end

to-report fit-exponential-family [support observations]
  ; On the fixed support, both reference distributions are exponential families.
  let data-mean mean observations
  let low 0
  let high 20
  repeat 28 [
    let mid (low + high) / 2
    let weights map [v -> exp (- mid * v)] support
    let prediction (sum (map [[w v] -> w * v] weights support)) / sum weights
    ifelse prediction > data-mean [ set low mid ] [ set high mid ]
  ]
  let rate (low + high) / 2
  let log-normalizer ln sum map [v -> exp (- rate * v)] support
  report (list rate ((- rate * sum observations) - (length observations * log-normalizer)))
end

; The benchmark uses the identical calibrated lifetime offspring distribution.

to-report branching-benchmark [law depth]
  let m sum (map [[p k] -> p * k] law (range length law))
  let q 0
  repeat depth [
    let next-q 0
    ; Horner form defines the polynomial at q = 0 without 0^0.
    foreach (reverse law) [p -> set next-q p + q * next-q]
    set q min (list 1 next-q)
  ]
  report (list m (founders * m ^ depth) (founders * (1 - q)) (1 - q ^ founders))
end

to-report expected-born-and-living [end-year schedule]
  let birth-mass item 1 schedule
  let births array:from-list (n-values (end-year + 1) [0])
  array:set births 0 founders
  foreach (range 1 (end-year + 1)) [year-now ->
    let expected 0
    let last-age min (list year-now (length birth-mass - 1))
    foreach (range 15 (last-age + 1)) [ age ->
      set expected expected + item age birth-mass * array:item births (year-now - age)
    ]
    array:set births year-now expected
  ]
  let living 0
  foreach (range (1 + min (list end-year (length survival - 1)))) [age ->
    set living living + item age survival-from-birth * array:item births (end-year - age)
  ]
  report (list (array:item births end-year) living)
end

to-report expected-target-born [end-year target schedule]
  ; Generation-specific renewal with the same calendar cutoff as the observed cohort.
  if target * 15 > end-year [ report 0 ]
  let mass array:from-list (item 1 schedule)
  let previous array:from-list (n-values (end-year + 1) [0])
  array:set previous 0 founders
  foreach (range 1 (target + 1)) [g ->
    let current array:from-list (n-values (end-year + 1) [0])
    let year-low (g - 1) * 15
    let year-high min (list ((g - 1) * 79) (end-year - 15))
    foreach (range year-low (year-high + 1)) [parent-year ->
      let weight array:item previous parent-year
      if weight > 0 [
        let last-age min (list 79 (end-year - parent-year))
        foreach (range 15 (last-age + 1)) [age ->
          let year-of-birth parent-year + age
          array:set current year-of-birth
            (array:item current year-of-birth + weight * array:item mass age)
        ]
      ]
    ]
    set previous current
  ]
  report sum array:to-list previous
end

to-report benchmark-readout
  if is-number? simulation [ report "" ]
  let depth item 2 run-settings
  let values branching-benchmark (last run-schedule) depth
  report (word "G" depth " · E births " precision (item 1 values) 2 " · E founder lines "
    precision (item 2 values) 2 " · P(any line) " precision (100 * item 3 values) 1 "%")
end

to compare-benchmark
  if is-number? simulation [ stop ]
  let expectation expected-born-and-living ticks run-schedule
  let target item 2 run-settings
  let cohort-expected expected-target-born ticks target run-schedule
  user-message (word "Model and expectation at calendar year " ticks
    "\nLiving males " census-population " · expected " precision (last expectation) 2
    "\nCumulative G" target " births " target-total " · expected " precision cohort-expected 2
    "\n\nFull-generation Galton–Watson expectation without a year cutoff\n" benchmark-readout)
end

; Seeded replication uses the same annual engine and keeps the displayed run intact.

to prepare-batch
  let settings requested-settings
  if replications < 1 or replications != int replications [
    error "Replications must be a positive integer."
  ]
  if first settings + replications - 1 > 2147483647 [
    error "Choose a seed with room for the consecutive replication seeds."
  ]
  if not is-list? survival [ initialize-inputs ]
  set batch-schedule make-schedule settings
  set batch-settings settings
  set batch-size replications
  set batch-outcomes []
  set batch-attempts 0
  set batch-results (list analysis-group)
end

to batch-step
  if not is-list? batch-settings or empty? batch-settings [ prepare-batch ]
  if batch-attempts >= batch-size [ stop ]
  let seed-now first batch-settings + batch-attempts
  let finished false
  with-local-randomness [
    random-seed seed-now
    set finished new-simulation
    while [table:get finished "status" = "Running"] [
      advance-simulation finished batch-settings batch-schedule
    ]
  ]
  let n-live length (table:get finished "living")
  let target-size length (table:get finished "target-born")
  let ids census-ids finished batch-settings first batch-results
  let maxima []
  if length ids >= 2 and table:get finished "status" != "Record limit" [
    set maxima item 1 (ancestry-profile finished ids)
  ]
  let line-count length filter [v -> v > 0] (founder-counts-for finished (table:get finished "living"))
  set batch-outcomes fput (list seed-now (table:get finished "status") (table:get finished "year")
    n-live line-count target-size (length (table:get finished "target-lines")) length ids maxima) batch-outcomes
  set batch-attempts batch-attempts + 1
end

to-report batch-progress
  if not is-list? batch-settings or empty? batch-settings [ report "Ready" ]
  let limited length filter [record -> item 1 record = "Record limit"] batch-outcomes
  report (word batch-attempts "/" batch-size " · " limited " capacity-limited · " first batch-results)
end

to-report eligible-batch
  if not is-list? batch-outcomes [ report [] ]
  report filter [record -> eligible? record] batch-outcomes
end

to-report eligible? [record]
  report item 1 record != "Record limit" and item 7 record >= 2 and
    (size-filter = 0 or item 7 record = size-filter)
end

to-report batch-probability [latest-only?]
  report summarize-batch [record -> batch-hit? record latest-only?]
end

to-report batch-majority-probability [latest-only?]
  report summarize-batch [record -> batch-majority-hit? record latest-only?]
end

to-report summarize-batch [counts-as-hit?]
  if not is-list? batch-settings or empty? batch-settings [ report "" ]
  if size-filter != int size-filter or (size-filter != 0 and size-filter < 2) [
    report "Use size 0 or an integer of at least 2."
  ]
  let chosen eligible-batch
  let n length chosen
  if n = 0 [ report "No eligible runs" ]
  let hits length filter counts-as-hit? chosen
  let estimate hits / n
  let z 1.95996398454005
  let center (estimate + z ^ 2 / (2 * n)) / (1 + z ^ 2 / n)
  let width z * sqrt (estimate * (1 - estimate) / n + z ^ 2 / (4 * n ^ 2)) / (1 + z ^ 2 / n)
  report (word hits "/" n " (" precision (100 * estimate) 1 "%) · 95% "
    precision (100 * max (list 0 (center - width))) 1 " to "
    precision (100 * min (list 1 (center + width))) 1 "%")
end

to-report batch-hit? [record latest-only?]
  let maxima last record
  if latest-only? [
    report latest-qualifying maxima (item 7 record) share-percent = ancestor-generation
  ]
  report qualifies? (branch-count maxima ancestor-generation) (item 7 record) share-percent
end

to-report batch-majority-hit? [record latest-only?]
  let maxima last record
  if latest-only? [
    report latest-majority maxima (item 7 record) = ancestor-generation
  ]
  report strict-majority? (branch-count maxima ancestor-generation) (item 7 record)
end

to-report batch-living-mean
  if not is-list? batch-outcomes or empty? batch-outcomes [ report "" ]
  let resolved filter [record -> item 1 record != "Record limit"] batch-outcomes
  if empty? resolved [ report "No complete runs" ]
  report precision (mean map [record -> item 3 record] resolved) 2
end

; The view is redrawn from records. Drawing never consumes simulation randomness.

to-report picture-data
  let people table:get simulation "people"
  let ids ifelse-value (network-scope = "Full pedigree")
    [range (table:get simulation "size")] [table:get simulation "living"]
  let ranking rank-founders (founder-counts-for simulation (census-ids simulation run-settings analysis-group))
  let highlighted remove-duplicates sentence (sublist ranking 0 (min (list 2 length ranking)))
    (ifelse-value (empty? ranking) [[]] [(list last ranking)])
  if focus-ranked? [ set ids filter [id -> member? (item 1 (table:get people id)) highlighted] ids ]
  let original-size length ids
  let limit 2400
  if original-size > limit [
    ifelse network-scope = "Full pedigree" [
      let living filter [id -> item 4 (table:get people id) = -1] ids
      let anchors sentence (spread-sample living 220) (spread-sample ids limit)
      let retained table:make
      foreach anchors [ id ->
        let person id
        while [person >= 0 and table:length retained < limit and not table:has-key? retained person] [
          table:put retained person true
          set person first (table:get people person)
        ]
      ]
      set ids sort table:keys retained
    ] [
      set ids spread-sample ids limit
    ]
  ]
  let leaves table:make
  let first-leaf table:make
  let next-leaf table:make
  foreach ids [id -> table:put leaves id 1]
  foreach ids [id ->
    let father first (table:get people id)
    if table:has-key? leaves father [ table:put leaves father 0 ]
  ]
  foreach (reverse ids) [id ->
    let father first (table:get people id)
    if table:has-key? leaves father [
      table:put leaves father (table:get leaves father + table:get leaves id)
    ]
  ]
  let roots filter [id -> not table:has-key? leaves (first (table:get people id))] ids
  set roots sort-by [[a b] -> comes-before? people a b] roots
  let leaf-total 0
  foreach roots [id ->
    table:put first-leaf id leaf-total
    table:put next-leaf id leaf-total
    set leaf-total leaf-total + table:get leaves id
  ]
  let positions table:make
  let depth max (list 1 (table:get simulation "max-generation"))
  foreach ids [id ->
    let record table:get people id
    let father first record
    let width-of-branch table:get leaves id
    if table:has-key? leaves father [
      let first-descendant-leaf table:get next-leaf father
      table:put first-leaf id first-descendant-leaf
      table:put next-leaf id first-descendant-leaf
      table:put next-leaf father (first-descendant-leaf + width-of-branch)
    ]
    let gen item 2 record
    let midpoint (table:get first-leaf id + 0.5 * width-of-branch) / leaf-total
    let angle 5 + 350 * midpoint
    let radius 4 + 43 * gen / depth
    let x ifelse-value (network-layout = "Top view") [radius * sin angle] [-47 + 94 * gen / depth]
    let y ifelse-value (network-layout = "Top view") [radius * cos angle] [47 - 94 * midpoint]
    table:put positions id (list x y)
  ]
  report (list ids positions highlighted original-size)
end

to-report comes-before? [people a b]
  let founder-a item 1 (table:get people a)
  let founder-b item 1 (table:get people b)
  report founder-a < founder-b or (founder-a = founder-b and a < b)
end

to-report spread-sample [ids maximum-count]
  if length ids <= maximum-count [ report ids ]
  let source array:from-list ids
  let step-width (length ids - 1) / (maximum-count - 1)
  report n-values maximum-count [i -> array:item source floor (i * step-width)]
end

to-report founder-color [id highlighted]
  if focus-ranked? and not member? id highlighted [ report gray ]
  if length highlighted > 0 and id = first highlighted [ report turquoise + 2 ]
  if length highlighted > 1 and id = item 1 highlighted [ report orange + 1 ]
  if length highlighted > 2 and id = last highlighted [ report violet + 2 ]
  report item ((id - 1) mod length base-colors) base-colors + 1
end

to redraw-network
  if is-number? simulation [ stop ]
  let picture picture-data
  let ids first picture
  let positions item 1 picture
  let highlights item 2 picture
  set drawn-count length ids
  set view-total last picture
  let people table:get simulation "people"
  with-local-randomness [
    clear-turtles
    let displayed table:make
    foreach ids [ id ->
      let record table:get people id
      let placement table:get positions id
      create-pedigree-points 1 [
        set male-id id
        set shape "circle"
        setxy first placement last placement
        set color founder-color (item 1 record) highlights
        set size (ifelse-value (item 4 record >= 0) [0.28]
          [ifelse-value (item 3 record = ticks) [0.8] [0.55]])
        table:put displayed id self
      ]
    ]
    foreach ids [ id ->
      let record table:get people id
      let father first record
      if table:has-key? displayed father [
        ask table:get displayed id [
          create-paternal-link-from (table:get displayed father) [
            set line-founder item 1 record
            set color founder-color line-founder highlights
            set thickness 0.06
          ]
        ]
      ]
    ]
  ]
end

to-report rankings-readout
  if is-number? simulation [ report "" ]
  let counts founder-counts-for simulation (census-ids simulation run-settings analysis-group)
  let ordered rank-founders counts
  if empty? ordered [ report "No lines in the selected census" ]
  let labels map [id -> (word "F" id " (" item (id - 1) counts ")")] ordered
  if length labels = 1 [ report (word "Only " first labels) ]
  report (word "Top " first labels ", " item 1 labels " · smallest continuing " last labels)
end

to-report display-summary
  if is-number? simulation [ report "" ]
  report (word drawn-count " of " view-total " males at last redraw")
end

; An export uses one prefix and refuses to overwrite existing files.

to export-results
  if is-number? simulation [ stop ]
  if not current-trace? [ trace-ancestry ]
  let prefix user-new-file
  if prefix = false [ stop ]
  save-results prefix
end

to save-results [prefix]
  let outputs ["-pedigree.csv" "-annual.csv" "-ancestors.csv" "-founders.csv"
    "-partition.csv" "-parameters.csv" "-benchmark.csv" "-network.svg"]
  if is-list? batch-outcomes and not empty? batch-outcomes [
    set outputs sentence outputs ["-replications.csv"]
  ]
  foreach outputs [suffix ->
    if file-exists? (word prefix suffix) [ error "An export already uses this prefix. Choose a new prefix." ]
  ]
  let people table:get simulation "people"
  let total length census-ids simulation run-settings analysis-group
  let counts first branch-data
  file-open (word prefix "-pedigree.csv")
  file-print "male_id,father_id,founder,generation,birth_year,death_year,sons,fertility_multiplier"
  foreach (range (table:get simulation "size")) [ id ->
    file-print csv:to-row (fput id (table:get people id))
  ]
  file-close

  csv:to-file (word prefix "-annual.csv") (fput
    ["year" "living_males" "births" "deaths" "living_founder_lines" "target_birth_cohort" "target_founder_lines" "largest_pedigree_generation"]
    reverse census-log)

  file-open (word prefix "-ancestors.csv")
  file-print "ancestor_id,generation,birth_year,founder,strict_descendants,share,denominator"
  foreach (range (array:length counts)) [ id ->
    let n array:item counts id
    let record table:get people id
    if n > 0 or item 5 record > 0 [
      let share ifelse-value (total > 0) [n / total] [""]
      file-print csv:to-row (list id (item 2 record) (item 3 record) (item 1 record) n share total)
    ]
  ]
  file-close

  let founder-counts founder-counts-for simulation (census-ids simulation run-settings analysis-group)
  let founder-ranks rank-founders founder-counts
  let order sentence founder-ranks (filter [id -> item (id - 1) founder-counts = 0] (range 1 (founders + 1)))
  let founder-rows map [id -> (list id (item (id - 1) founder-counts)
    (ifelse-value (total > 0) [item (id - 1) founder-counts / total] [""]) total)] order
  csv:to-file (word prefix "-founders.csv") (fput ["founder" "descendants" "share" "denominator"] founder-rows)
  save-partition (word prefix "-partition.csv") total

  csv:to-file (word prefix "-parameters.csv") (list
    ["seed" "final_year" "target_generation" "mean_sons" "fatherhood_center" "record_limit"
     "census_year" "census_definition" "primary_generation" "secondary_generation" "share_percent" "status"]
    (sentence run-settings (list ticks analysis-group ancestor-generation secondary-generation share-percent run-status)))
  save-benchmark (word prefix "-benchmark.csv")
  if is-list? batch-outcomes and not empty? batch-outcomes [
    save-replications (word prefix "-replications.csv")
  ]
  save-network-svg (word prefix "-network.svg")
end

to save-partition [path n]
  let primary first partition-data
  let secondary item 1 partition-data
  let counts item 2 partition-data
  let rows (list
    (list "Primary" (first primary) ancestor-generation (last primary) n)
    (list "Largest remaining at secondary generation" (first secondary) secondary-generation (last secondary) n))
  foreach (rank-founders counts) [id ->
    set rows lput (list "Remaining founder" id 0 (item (id - 1) counts) n) rows
  ]
  csv:to-file path (fput ["group" "ancestor_or_founder_id" "generation" "descendants" "full_denominator"] rows)
end

to save-benchmark [path]
  let law last run-schedule
  let by-gen map [g -> (fput g (branching-benchmark law g))] (range (1 + item 2 run-settings))
  let year-expected expected-born-and-living ticks run-schedule
  let target item 2 run-settings
  let by-year (list (list "calendar_year" ticks "" (first year-expected) (last year-expected) "" "")
    (list "target_cohort_by_year" ticks target (expected-target-born ticks target run-schedule) "" "" ""))
  let cohorts map [row -> (list "full_generation" "" (first row) (item 2 row) "" (item 3 row) (last row))] by-gen
  csv:to-file path (sentence (list ["metric" "year" "generation" "expected_births" "expected_living" "expected_founder_lines" "probability_any_line"])
    by-year cohorts)
end

to save-replications [path]
  let rows map [row -> replication-row row] (reverse batch-outcomes)
  csv:to-file path (fput ["seed" "status" "last_year" "living_males" "living_founder_lines" "target_cohort"
    "target_founder_lines" "denominator" "largest_branch_at_ancestor_generation" "latest_qualifying_generation"
    "census_definition" "vintage_final_year" "target_generation" "mean_sons" "fatherhood_center" "record_limit"
    "query_ancestor_generation" "query_share_percent" "query_size_filter" "query_eligible"
    "strict_majority_at_ancestor_generation" "latest_strict_majority_generation"] rows)
end

to-report replication-row [row]
  let maxima last row
  let n item 7 row
  report (sentence (but-last row) (list
    (ifelse-value (empty? maxima) [""] [branch-count maxima ancestor-generation])
    (ifelse-value (empty? maxima) [""] [latest-qualifying maxima n share-percent])
    (first batch-results))
    (but-first batch-settings) (list ancestor-generation share-percent size-filter (eligible? row)
    (ifelse-value (empty? maxima) [""] [batch-majority-hit? row false])
    (ifelse-value (empty? maxima) [""] [latest-majority maxima n])))
end

to-report svg-x [point]
  report 540 + 8.7 * first point
end

to-report svg-y [point]
  report 590 - 8.7 * last point
end

to-report svg-color [shade]
  let channels extract-rgb shade
  report (word "rgb(" (round first channels) "," (round item 1 channels) "," (round last channels) ")")
end

to-report svg-line [start-point end-point color-label]
  report (word "<line x1=\"" precision (svg-x start-point) 2 "\" y1=\"" precision (svg-y start-point) 2
    "\" x2=\"" precision (svg-x end-point) 2 "\" y2=\"" precision (svg-y end-point) 2
    "\" stroke=\"" color-label "\" stroke-width=\"0.7\" opacity=\"0.6\"/>")
end

to save-network-svg [path]
  let picture picture-data
  let ids first picture
  let positions item 1 picture
  let highlights item 2 picture
  let people table:get simulation "people"
  let selected census-ids simulation run-settings analysis-group
  let census-count length selected
  let counts founder-counts-for simulation selected
  file-open path
  file-print "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"17in\" height=\"11in\" viewBox=\"0 0 1700 1100\">"
  file-print "<rect width=\"1700\" height=\"1100\" fill=\"#f8fafb\"/>"
  file-print "<g fill=\"#122c38\" font-family=\"sans-serif\">"
  file-print "<text x=\"70\" y=\"75\" font-size=\"42\" font-weight=\"700\">Ancestral Compression</text>"
  file-print (word "<text x=\"72\" y=\"123\" font-size=\"24\">" network-layout " · year " ticks " · seed "
    (first run-settings) "</text>")
  file-print (word "<text x=\"1080\" y=\"275\" font-size=\"24\" font-weight=\"700\">" analysis-group "</text>")
  file-print (word "<text x=\"1080\" y=\"320\" font-size=\"20\">" census-count " males in the analysis census</text>")
  file-print (word "<text x=\"1080\" y=\"365\" font-size=\"20\">" length ids " of " last picture " males drawn</text>")
  let legend-y 430
  foreach highlights [id ->
    file-print (word "<text x=\"1080\" y=\"" legend-y "\" font-size=\"20\" fill=\""
      svg-color (founder-color id highlights) "\">Founder " id " · "
      item (id - 1) counts " descendants</text>")
    set legend-y legend-y + 34
  ]
  file-print "<text x=\"72\" y=\"1060\" font-size=\"20\">Each solid line connects a recorded father and son.</text></g>"
  if network-layout = "Top view" [
    let depth max (list 1 (table:get simulation "max-generation"))
    let levels remove-duplicates (sentence (range 0 depth (max (list 1 (round (depth / 4 / 5) * 5)))) (list depth))
    foreach levels [g ->
      let radius 8.7 * (4 + 43 * g / depth)
      file-print (word "<circle cx=\"540\" cy=\"590\" r=\"" precision radius 2
        "\" fill=\"none\" stroke=\"#d7e1e4\" stroke-width=\"1\"/>")
      file-print (word "<text x=\"549\" y=\"" precision (585 - radius) 2
        "\" font-family=\"sans-serif\" font-size=\"13\" fill=\"#4a6570\">G" g "</text>")
    ]
  ]
  foreach ids [id ->
    let record table:get people id
    let father first record
    if table:has-key? positions father [
      file-print svg-line (table:get positions father) (table:get positions id) (svg-color (founder-color (item 1 record) highlights))
    ]
  ]
  foreach ids [id ->
    let record table:get people id
    let point table:get positions id
    let live? item 4 record < 0
    file-print (word "<circle cx=\"" precision (svg-x point) 2 "\" cy=\"" precision (svg-y point) 2
      "\" r=\"" ifelse-value live? [2.2] [1.4] "\" fill=\"" svg-color (founder-color (item 1 record) highlights)
      "\" opacity=\"" ifelse-value live? [1] [0.47] "\"/>")
  ]
  file-print "</svg>"
  file-close
end


to-report somalia-survival
  report [
    0.88921141 0.97201692 0.97862064 0.98361388 0.98736066 0.99014839 0.99220097 0.99369703 0.99477409 0.99553313
    0.99604643 0.99636341 0.99651985 0.99653055 0.9964089 0.9961689 0.99582685 0.99540222 0.99490516 0.99436454
    0.99383801 0.99339041 0.99307321 0.99289906 0.99283383 0.99284353 0.99288171 0.99290213 0.99288463 0.99281973
    0.99271485 0.9925865 0.99244806 0.99231193 0.9921765 0.99202933 0.99185298 0.99162802 0.99134815 0.99101568
    0.99064575 0.99026384 0.9898887 0.98953324 0.98918947 0.98882947 0.98841835 0.98791665 0.98730405 0.98657872
    0.98576091 0.98489544 0.98402177 0.98316568 0.98232221 0.9814497 0.9804889 0.97936596 0.97802222 0.97642581
    0.97457544 0.97251005 0.97027254 0.96789521 0.96538244 0.96268879 0.95974222 0.9564462 0.95270959 0.94847882
    0.94373617 0.93851514 0.93286255 0.926816 0.92038218 0.91350526 0.90609793 0.89804468 0.88922166 0.87954022
    0.86894262 0.85741021 0.84495036 0.8315893 0.81737623 0.80239709 0.78675672 0.77056079 0.75390886 0.73687399
    0.71952145 0.70190136 0.68406615 0.66609172 0.64805858 0.63005641 0.612184 0.59454497 0.5772116 0.56027457
    0
  ]
end
@#$#@#$#@
GRAPHICS-WINDOW
322
16
832
526
-1
-1
5.0
1
13
1
1
1
0
0
0
1
-50
50
-50
50
1
1
1
Year
30.0

TEXTBOX
12
14
309
36
Annual simulation
13
0.0
0

INPUTBOX
12
40
152
96
run-seed
20261205.0
1
0
Number

INPUTBOX
161
40
305
96
horizon-years
4250.0
1
0
Number

INPUTBOX
12
104
152
160
mean-sons
1.017966766083255
1
0
Number

INPUTBOX
161
104
305
160
records-limit
160000.0
1
0
Number

SLIDER
12
168
305
201
analysis-generation
analysis-generation
1
200
100.0
1
1
NIL
HORIZONTAL

SLIDER
12
207
305
240
fatherhood-center
fatherhood-center
15
79
42.514117485143124
0.1
1
NIL
HORIZONTAL

BUTTON
12
247
87
281
Setup
setup
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
1

BUTTON
93
247
205
281
Step 1 year
step-year
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

BUTTON
211
247
305
281
Run / Pause
run-years
T
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

MONITOR
12
289
305
337
Run status
run-status
0
1
11

MONITOR
12
345
118
393
Living males
census-population
0
1
11

MONITOR
124
345
205
393
Living lines
living-lines
0
1
11

MONITOR
211
345
305
393
Deepest G
deepest-generation
0
1
11

MONITOR
12
401
151
449
Target born so far
target-total
0
1
11

MONITOR
159
401
305
449
Target founder lines
target-lines
0
1
11

MONITOR
12
457
151
505
First target year
target-first-year
0
1
11

MONITOR
159
457
305
505
Target and census year
target-label
0
1
11

PLOT
12
516
305
704
Population
Year
Males
0.0
10.0
0.0
100.0
true
true
"" ""
PENS
"Living" 1.0 0 -10899396 true "" ""
"Births" 1.0 0 -955883 true "" ""

PLOT
12
714
305
900
Founder lines
Year
Lines
0.0
10.0
0.0
100.0
true
true
"" ""
PENS
"Living" 1.0 0 -10899396 true "" ""
"Target cohort" 1.0 0 -8630108 true "" ""

CHOOSER
322
538
489
587
network-layout
network-layout
"Top view" "Generation view"
0

CHOOSER
498
538
666
587
network-scope
network-scope
"Full pedigree" "Living males"
0

BUTTON
675
542
832
576
Redraw
redraw-network
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

SLIDER
322
595
540
628
redraw-every
redraw-every
1
100
25.0
1
1
NIL
HORIZONTAL

SWITCH
548
594
673
627
show-network?
show-network?
0
1
-1000

SWITCH
680
594
832
627
focus-ranked?
focus-ranked?
1
1
-1000

MONITOR
322
635
832
682
Network coverage
display-summary
0
1
11

MONITOR
322
691
832
738
Living counts by pedigree generation
current-cohorts
0
1
11

MONITOR
322
747
832
795
Ranked founders in the analysis census
rankings-readout
0
1
11

MONITOR
322
803
832
850
Full-generation Galton–Watson expectation
benchmark-readout
0
1
11

BUTTON
322
858
566
897
Compare annual expectation
compare-benchmark
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

BUTTON
576
858
832
897
Export results
export-results
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

TEXTBOX
850
13
1220
35
Paternal ancestry
13
0.0
0

CHOOSER
850
39
1220
88
analysis-group
analysis-group
"All living males" "Target birth cohort" "Living G to G-2" "Living G to G-3"
0

SLIDER
850
94
1033
127
ancestor-generation
ancestor-generation
0
200
78.0
1
1
NIL
HORIZONTAL

SLIDER
1040
94
1220
127
secondary-generation
secondary-generation
0
200
54.0
1
1
NIL
HORIZONTAL

SLIDER
850
135
1033
169
share-percent
share-percent
1
100
64.0
1
1
NIL
HORIZONTAL

BUTTON
1040
135
1220
169
Trace ancestry
trace-ancestry
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

MONITOR
850
177
1220
222
Largest branch at primary generation
branch-readout
0
1
11

MONITOR
850
229
1220
274
Most recent qualifying ancestor
latest-readout
0
1
11

MONITOR
850
281
1220
326
Most recent strict-majority ancestor
latest-majority-readout
0
1
11

MONITOR
850
333
1220
378
Secondary branch and remaining males
residual-readout
0
1
11

MONITOR
850
385
1220
430
Founder concentration
concentration-summary
0
1
11

PLOT
850
438
1220
584
Branch sizes
log10 rank
log10 descendants
0.0
10.0
0.0
3.0
true
false
"" ""
PENS
"Observed" 1.0 2 -10899396 true "" ""

BUTTON
850
591
1000
623
Compare branch sizes
fit-branch-sizes
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

MONITOR
850
629
1220
673
Power-law vs geometric fit
ifelse-value (current-trace? and is-string? power-result) [power-result] [""]
0
1
11

TEXTBOX
850
682
1220
703
Repeated simulations
13
0.0
0

INPUTBOX
850
708
958
763
replications
64.0
1
0
Number

INPUTBOX
966
708
1069
763
size-filter
0.0
1
0
Number

BUTTON
1077
709
1220
732
Prepare batch
prepare-batch
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
1

BUTTON
1077
739
1220
763
Run / Pause batch
batch-step
T
1
T
OBSERVER
NIL
NIL
NIL
NIL
1

MONITOR
850
768
1220
808
Batch status
batch-progress
0
1
11

MONITOR
850
814
1220
854
Chance of reaching selected share at primary
batch-probability false
0
1
11

MONITOR
850
860
1220
900
Chance latest qualifying generation is primary
batch-probability true
0
1
11

MONITOR
850
906
1220
946
Chance of strict majority at primary
batch-majority-probability false
0
1
11

MONITOR
850
952
1220
992
Chance latest strict-majority generation is primary
batch-majority-probability true
0
1
11

MONITOR
850
998
1220
1042
Batch mean living males at horizon
batch-living-mean
2
1
11
@#$#@#$#@
# Ancestral Compression V501

## Run the model

1. Set the seed, final calendar year, target pedigree generation, and mean lifetime sons. Click **Setup**.
2. Click **Step 1 year** for one annual update. Switch **Run / Pause** on or off to advance continuously. **Redraw** applies network settings at the current census.
3. Choose **Analysis group**, the primary and second ancestor generations, and a descendant share from 1% to 100%. Click **Trace ancestry**. The second result searches the remainder after removing the first branch.
4. Click **Prepare batch** and **Run / Pause batch** to estimate probabilities across consecutive seeds. The age-structured simulation and its settings are shared by the live run and batch. Each click of the forever button pauses between completed replicates.
5. **Export results** writes CSV tables and a 17 × 11-inch landscape SVG beside the selected filename prefix. Use a new prefix for each export.

## Overview

### Purpose and patterns

Ancestral compression is the concentration of a specified population into fewer paternal lines. The model asks how many of 100 founding lines continue, how unevenly descendants are distributed among them, and how recently a single paternal ancestor can account for a specified share. It lets the user compare a chosen birth generation with living males at the same calendar date.

### Entities, state variables, and scales

The closed population starts with 100 newborn male founders. Each male agent has a unique ID, one recorded paternal parent except at foundation, an inherited founder ID, a pedigree generation, birth and death years, a fertility multiplier, and a son count. The model keeps deceased agents' records for ancestry. A tick is one calendar year. A son's pedigree generation is his father's generation plus one. The target-generation control runs from G1 to G200. The year cutoff determines how long a birth cohort has to accumulate.

### Process overview and scheduling

Each year, every living male draws survival to his next birthday. A survivor of eligible attained age can father sons. Newborns enter the next year's survival process. The model tallies births, deaths, living males, and founder representation after the annual update. It stops at the final year, extinction, or the computational record limit. At the record limit the last fully calculated census remains available. This limit constrains computer resources. Population size follows from survival and births.

## Design concepts

The simulation follows strictly paternal paths. The population has no migration or density regulation. The two equally likely fertility multipliers, 0.5 and 1.5, are drawn independently at birth. The code uses a fixed seed and a consistent male ID order. Display commands and replication draws preserve the live run's random sequence. In the network each solid edge joins a recorded father and son. The display draws up to 2,400 males per frame. Census and ancestry calculations use every eligible agent. The ranked view highlights the top two and the smallest continuing founder line by descendants in the selected analysis group.

A living census counts all surviving males or the living males in the target generation and two or three preceding generations. **Target birth cohort** counts all males born in the selected generation by the observation year, including cohort members who have died. A strict paternal descendant excludes the ancestor himself. The share uses the whole selected census as its denominator, counting each male once. An ancestor qualifies when his descendants account for at least the selected share, from 1% through 100%. Exactly half qualifies at a 50% threshold. The separate strict-majority measure requires more than half. When several ancestors qualify in the latest generation, the readout shows the branch with the largest descendant count. A founder's identity counts toward his founder line if he is himself in the census. Under strict paternal descent every recorded male has exactly one founder, so average founders per person is one. Concentration measures therefore use founder representation, the share of each founder line, the inverse Herfindahl index, and the number of lines needed for the specified share.

The disjoint partition assigns descendants of the largest primary branch first, then assigns the largest branch at the secondary generation among the remainder. The remaining males are counted by founder. The ancestor export lists recorded fathers and their strict branch counts by paternal ID and generation. The founder export includes zero counts. The rank-size plot gives empirical branch sizes on logarithmic axes. **Compare branch sizes** fits finite-support discrete power-law and geometric references, reports their log-likelihood difference, and requires at least 12 branches with varying sizes. Branches share a census, so the likelihood comparison is descriptive. The partition and probabilities are simulation outputs.

## Details

### Initialization and input data

The world starts at year zero with the 100 distinct founders. The age-specific male survival probabilities are embedded from the Somalia 2004 complete period life table in *World Population Prospects 2024*. They represent a constant scenario across simulated years. The source life table's open terminal age group is closed in the simulation. The fertility schedule has a Gaussian age profile centered by default at 42.514 years with a width of 10 years and eligible attained ages from 15 through 79. The center is a schedule input. Survival and the cap determine the realized age distribution of fatherhood. The center uses the Somalia estimate in Schoumaker's country data, derived from the 2006 Somalia MICS with reference year 2004. The Gaussian shape is a model assumption. Settings are fixed on Setup for the live run and on Prepare batch for replications. View settings, the ancestry share, and the exact batch size filter are query controls.

### Submodels and benchmark

Annual birth opportunities follow Poisson draws with the age-specific rate times the male's fertility multiplier. A father can have at most 21 sons over his life. The scale of the fertility schedule is calibrated to the requested **expected lifetime sons per newborn** after mortality and the cap. The structural maximum is 21 times the probability of surviving to age 15.

The benchmark derives the lifetime offspring distribution from the same survival probabilities, two fertility types, and capped Poisson schedule. If P is its probability generating function, founder-line extinction by generation g is P iterated g times from zero, with q(0)=0. The expected number of founders represented is 100 × (1 − q(g)), and expected generation size is 100 × m^g. These Galton–Watson results concern full pedigree generations without a calendar cutoff. The age-structured renewal calculation gives expected annual births, living males, and cumulative births in the target pedigree generation at the chosen year. These are matched calendar comparisons.

Each batch records its seed, settings, year reached, output population, and whether it stopped at the record limit. Probability denominators include runs with at least two males in the selected analysis group and exclude record-limited runs. **Size filter = 0** accepts all eligible sizes. A positive size selects exactly that many males. The model reports the probability of a qualifying ancestor at the chosen generation and the probability that this is the latest qualifying generation. Both probabilities are shown for the selected share and for strict majority. You can change the selected share after a batch to query the same replications. The replication export includes both measures. Intervals are 95% Wilson binomial intervals for the eligible draws.

### Methodological sources

- United Nations Population Division, *World Population Prospects 2024*. [Data portal](https://population.un.org/wpp/)
- Bruno Schoumaker, *Male Fertility around the World and over Time*. [Associated country estimates](https://perso.uclouvain.be/bruno.schoumaker/data/)
- Michael Murphy, *Tracing Very Long-term Kinship Networks Using SOCSIM*. [Demographic Research](https://doi.org/10.4054/DemRes.2004.10.7)
- Lea Guyon, *PatriSim*. [Software archive](https://doi.org/10.5281/zenodo.10854124)
- Volker Grimm and colleagues, *The ODD Protocol for Describing Agent-Based and Other Simulation Models*. [Journal of Artificial Societies and Social Simulation](https://doi.org/10.18564/jasss.4259)

@#$#@#$#@
default
true
0
Polygon -7500403 true true 150 5 40 250 150 205 260 250

circle
false
0
Circle -7500403 true true 0 0 300
@#$#@#$#@
NetLogo 6.4.0
@#$#@#$#@
setup
repeat 150 [run-years]
@#$#@#$#@

@#$#@#$#@
<experiments>
  <experiment name="annual-seed" repetitions="1" runMetricsEveryStep="false">
    <setup>set show-network? false
setup</setup>
    <go>run-years</go>
    <exitCondition>run-status != "Running"</exitCondition>
    <metric>run-seed</metric>
    <metric>ticks</metric>
    <metric>run-status</metric>
    <metric>census-population</metric>
    <metric>living-lines</metric>
    <metric>target-total</metric>
    <metric>target-lines</metric>
    <metric>target-first-year</metric>
    <metric>deepest-generation</metric>
    <metric>benchmark-readout</metric>
  </experiment>
  <experiment name="annual-replications" repetitions="64" runMetricsEveryStep="false">
    <setup>set run-seed (20261204 + behaviorspace-run-number)
set show-network? false
setup</setup>
    <go>run-years</go>
    <exitCondition>run-status != "Running"</exitCondition>
    <metric>run-seed</metric>
    <metric>ticks</metric>
    <metric>run-status</metric>
    <metric>census-population</metric>
    <metric>living-lines</metric>
    <metric>target-total</metric>
    <metric>target-lines</metric>
    <metric>target-first-year</metric>
    <metric>deepest-generation</metric>
    <metric>benchmark-readout</metric>
  </experiment>
</experiments>
@#$#@#$#@

@#$#@#$#@
default
0.0
-0.2 0 0.0 1.0
0.0 1 1.0 0.0
0.2 0 0.0 1.0
link direction
true
0
Line -7500403 true 150 150 90 180
Line -7500403 true 150 150 210 180
@#$#@#$#@
0
@#$#@#$#@

