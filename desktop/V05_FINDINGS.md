# Desktop 0.5 · Release findings

## Controlled reproduction

The preimage is the installed v0.4 archive. Both Windows probes step McLaren #4 from a new journal. Entries are in-laps. The first table holds the original single-compound comparison definition fixed. Wait is the best delayed time alternative for that compound, including a legal finish. The window changes from the old mean screen to the new conditional minimax screen. Intervals are scenario summaries. The position triplet, loss frequency and traffic describe an immediate stop, not the continuation highlighted by the UI. Net loss is the median. Runtime includes stepping and rendering, excluding initial loading. Concurrent CPU load differed.

|GP / origin|Build|Now on|Wait|Now − wait s|MCSE|P90 Δ|Net s|Rejoin P10/50/90 · cars|Loss / traffic|Window|UI seconds|
|---|---|---|---|---:|---:|---:|---:|---|---|---|---:|
|13-10|0.4|INTERMEDIATE|finish|+66.86|6.62|+106.05|23.53|9/12/14 · 15|100.0% / 48.4%|—|0.77|
|13-10|0.5|INTERMEDIATE|finish|+24.80|0.27|+29.29|23.53|9/11/12 · 15|100.0% / 55.7%|[[17, 27]]|1.92|
|8-57|0.4|HARD|L59|-0.04|0.03|+0.10|20.84|3/3/3 · 3|100.0% / 8.3%|[[58, 61]]|6.19|
|8-57|0.5|HARD|finish|+21.16|0.51|+30.18|20.84|3/3/3 · 3|100.0% / 1.0%|—|11.31|
|16-6|0.4|HARD|L9|+0.43|0.07|+1.72|23.53|2/2/2 · 2|0.0% / 0.0%|[[7, 13]]|0.77|
|16-6|0.5|HARD|L52|+15.39|1.67|+46.94|23.53|2/2/2 · 2|0.0% / 0.0%|[[26, 29]]|0.95|
|16-8|0.4|HARD|L18|+0.42|0.31|+6.04|23.53|17/18/18 · 18|100.0% / 37.0%|[[9, 27]]|1.25|
|16-8|0.5|HARD|L52|+9.71|2.13|+46.21|23.53|17/18/18 · 18|100.0% / 34.9%|[[25, 30]]|2.56|

**Belgium L10.** All five compound summaries existed. The main table chose an intermediate again because the reference was already legal and there was no released slick contrast. Six usable laps yielded a +0.5025 s/lap net slope and a +0.767 shared term. The resulting negative reset persisted across the stint. The old +66.86 s decomposes into +24.18 mean pit charge, +54.53 removing the old path, +38.81 reset disbenefit, −51.15 new-set evolution and +0.48 traffic, with rounding. The two-change example repeated intermediates at L21/L32. In 0.5 unchanged surface still favors no stop on mean. Thirty-five age steps exceed field-contrast support on the finish plan. The drying stress with onset L12 suggests L11 medium, pays back at L18 in clean air and reverses sign if the surface switches back after one lap. The 4 s mismatch is assumed. Weather has no fitted path probability.

**Monaco L57.** Three stints satisfy the proxy. No stop was already feasible but ranked 4.80 s slower than L58 under the old reset. The −0.04 s compared adjacent entries only. A hard reset contributed −23.16 s before new-set evolution, despite an unresolved passing opportunity. Three cars cannot identify full-field recovery. The revised central and robust comparisons retain the set. This is distinct from the pre-existing Monaco veto in the simulated branch.

**Italy L6/L8.** Two compounds were required in the dry. The L6 hard contrast was +0.334 ± 0.814 s per lap, hardly evidence of a faster hard tyre. Five laps, local slope +0.320 after shared −0.264, generated a −44.03 s projected reset contribution over 46 laps. Earlier models transferred it across set types. The alternative now has its own age curve. At L6 the central plateau puts the change at L52 and the adverse-age regret screen at L29. L26–29 is conditional, with only two supported cars at L6. At L8 the conditional window is L25–30. Neither fuel nor isolated warm-up nor overtaking is identified. In the first development build, mandatory simulation ignored the adverse-age term and waited to L52, excluding all common L52 out-laps. The released branch also compares plateau and wear regret before committing. The illustrative single-car entry is L30, distinct from the forecast window.

## Compound and rival sensitivity

Each compound cell is its immediate mean Δ seconds against the common delayed reference shown. A dash is an infeasible immediate entry. Unsupported offsets are stress cases. The last two columns show the selected rival and model share ahead for matching our immediate reference stop against the rival holding or stopping first. Neither arm predicts a real driver decision.

|Round-lap|Common reference|Soft|Medium|Hard|Inter|Wet|Target|Hold / pits first|
|---|---|---:|---:|---:|---:|---:|---|---|
|13-10|Finish · no stop|+15.96|+28.54|+30.10|+24.80|+29.58|LEC|0.0% / 77.6%|
|8-57|Finish · no stop|+19.34|+30.35|+21.16|+22.13|+21.15|LEC|0.0% / 70.8%|
|16-6|L52  →  HARD|+0.78|—|+15.39|-7.87|-1.83|VER|0.0% / 22.4%|
|16-8|L52  →  HARD|+2.07|—|+9.71|+3.94|+6.21|VER|0.0% / 22.4%|

## 2025 acceptance matrix

Norris replayed all 24 races. The paired first-fork check compares the adaptive policy to delaying one lap. In v0.4, 23 races tied in elapsed time across all worlds. Canada had nonzero differences but lacked support for promotion. The new screen keeps missing cars, extrapolation, numerical precision and the practical margin separate. A conditional review action at a crossing has a different meaning from an ex-ante directional simulation verdict.

|Version|Plans / records|First-fork pairs / 768|Tied GPs|Indeterminate GPs|Comparable schedules|Common pairs|Full-distance pairs|
|---|---|---|---|---|---|---|---|
|0.4|802/1413|768|23|24|19|374/608|524/608|
|0.5|802/1413|768|24|24|19|608/608|540/608|

Paired worlds are indexed within a race. Full and common cohorts overlap and can differ. Full requires both arms to reach the scheduled distance. Common requires an out-lap by the latest shared crossing. A dash is missing support. Every row passed journal/fork parity and every eligible schedule passed matched reconstruction. Spain has relative timing only and no car telemetry. Replay seconds cover the chronological worker before post-race comparison.

|GP|Inputs|Plans / records|Fork cars|Pairs|Age extrapolated pairs|MCSE s|Shared lap / N|Full N|Exclusions|Seconds|
|---|---|---|---:|---:|---:|---:|---|---|---|---:|
|Australia · Melbourne|Ready|10/53|17|32|32|0.000|— / —|—|Unconfirmed laps in matched horizon: [37]|7.3|
|China · Shanghai|Ready|39/56|2|32|32|0.000|56 / 32|32|—|24.0|
|Japan · Suzuka|Ready|41/53|2|32|32|0.000|53 / 32|32|—|25.8|
|Bahrain · Sakhir|Ready|35/56|3|32|32|0.000|— / —|—|Unconfirmed laps in matched horizon: [33]|25.2|
|Saudi Arabia · Jeddah|Ready|32/48|7|32|32|0.000|50 / 32|32|—|19.2|
|Miami · Miami|Ready|18/57|15|32|32|0.000|57 / 32|32|—|9.9|
|Emilia-Romagna · Imola|Ready|37/63|4|32|32|0.000|62 / 32|16|—|28.7|
|Monaco · Monte Carlo|Ready|22/78|9|32|0|0.000|78 / 32|32|—|19.3|
|Spain · Catalunya|Partial data|38/66|3|32|32|0.000|— / —|—|Historical schedule outside comparison envelope|35.3|
|Canada · Montreal|Ready|49/66|6|32|32|0.000|— / —|—|Unconfirmed laps in matched horizon: [67, 68, 69, 70]|39.0|
|Austria · Spielberg|Ready|41/70|16|32|32|0.000|68 / 32|20|—|28.4|
|Great Britain · Silverstone|Ready|15/46|2|32|32|0.000|51 / 32|29|—|7.2|
|Belgium · Spa-Francorchamps|Ready|25/41|2|32|32|0.000|44 / 32|32|—|14.0|
|Hungary · Hungaroring|Ready|57/70|4|32|32|0.000|70 / 32|32|—|42.9|
|Netherlands · Zandvoort|Ready|33/64|3|32|32|0.000|— / —|—|Unconfirmed laps in matched horizon: [65, 66, 67, 68, 69, 70, 71, 72]|27.2|
|Italy · Monza|Ready|36/53|2|32|32|0.000|52 / 32|30|—|19.4|
|Azerbaijan · Baku|Ready|27/48|8|32|32|0.000|50 / 32|30|—|11.7|
|Singapore · Singapore|Ready|36/62|3|32|32|0.000|62 / 32|32|—|21.4|
|United States · Austin|Ready|25/56|18|32|32|0.000|56 / 32|32|—|13.3|
|Mexico · Mexico City|Ready|53/71|19|32|32|0.000|71 / 32|32|—|24.7|
|São Paulo · Interlagos|Ready|46/71|17|32|32|0.000|69 / 32|7|—|20.4|
|Las Vegas · Las Vegas|Ready|30/50|10|32|32|0.000|49 / 32|26|—|9.3|
|Qatar · Lusail|Ready|17/57|3|32|0|0.000|56 / 32|30|—|7.6|
|Abu Dhabi · Yas Marina Circuit|Ready|40/58|3|32|32|0.000|58 / 32|32|—|14.4|

**Origin actions** · STAY OUT — REASSESS NEXT LAP 618, INSUFFICIENT EVIDENCE 611, EXTEND STINT 163, PREPARE COMPOUND CHANGE 21

**Overlapping caution counts** · access unconfirmed 802, partial field 777, position recovery unverified 759, beyond age support 606, age extrapolation 603, inside practical margin 159, compound or age support 72, conditional pace 58, shared trend unknown 38, immediate stop lacks dominance 32, passing unverified 22, weather stress only 21, no legal immediate stop in envelope 21, set stock assumed 17

**First-grid limits** · pit access assumed 24, partial field 24, access unconfirmed 24, identical elapsed paths 24, practical margin 24, missing rivals 24, age extrapolation 23, beyond age support 23, nonlinear wear sensitivity 21, inside practical margin 12, position recovery unverified 9, compound transport 5, compound or age support 5, weather stress only 3, conditional pace 2, passing unverified 1, set inventory assumed 1, set stock assumed 1

## Other drivers, weather and chronological checks

Illustrative independent single-car world one. Each v0.5 cell gives the entry, new set and first-fork policy pair count. No change includes cases without a supported branch. Verstappen at Monaco has no supported first grid after the third stint. In drying grid stress #4 uses a medium at the entries shown below. The reference holds surface conditions constant.

|Round|#4 v0.4|#4 v0.5|#1 v0.5|#16 v0.5|Drying #4|
|---|---|---|---|---|---|
|1|—|— · 32/32|— · 32/32|— · 32/32|[17, 'MEDIUM']|
|3|L52 HARD|L41 HARD · 32/32|L39 HARD · 32/32|L44 HARD · 32/32|—|
|4|L55 HARD|L31 HARD · 32/32|L31 HARD · 32/32|L24 SOFT · 32/32|—|
|8|—|— · 32/32|— · 0/32|— · 32/32|—|
|12|L34 INTERMEDIATE|— · 32/32|— · 32/32|— · 32/32|[31, 'MEDIUM']|
|13|—|— · 32/32|— · 32/32|— · 32/32|[12, 'MEDIUM']|
|16|L10 HARD|L30 HARD · 32/32|L29 HARD · 32/32|L36 HARD · 32/32|—|
|23|L50 HARD|L50 HARD · 32/32|L32 HARD · 32/32|L32 HARD · 32/32|—|

## Distinct intervention check

All 24 initial Adaptive vs Wait-one arms tied on elapsed time in 0.5. A tie does not measure the effect of an immediate pit. The following diagnostic fixes the first entry to Pit now in the challenger, retaining the comparison origin and allowing the reference to defer. The independent and cover arms have their own equal-distance exclusions. Conditional means should not be subtracted across different valid samples. No down-selection or tuning used these results.

|Round|Origin|Independent N|Δ s|MCSE|Cover N|Δ s|MCSE|
|---|---|---|---|---|---|---|---|
|2025-01-R|13|14|+83.075|+8.760|25|+35.515|+4.663|
|2025-02-R|11|32|+7.852|+0.276|32|+7.914|+0.272|
|2025-03-R|6|32|+15.275|+0.569|32|+15.326|+0.563|
|2025-04-R|6|32|-1.597|+1.308|32|-1.441|+1.286|
|2025-05-R|8|32|-13.098|+3.969|32|-16.737|+3.674|
|2025-06-R|39|32|+21.453|+1.453|32|+21.304|+1.378|
|2025-07-R|6|32|+0.429|+0.400|32|+0.791|+0.465|
|2025-08-R|56|31|+45.795|+4.276|31|+45.795|+4.276|
|2025-09-R|6|32|-11.243|+2.037|32|-8.025|+1.707|
|2025-10-R|6|32|-7.946|+3.201|32|-4.699|+3.303|
|2025-11-R|9|0|—|—|31|+3.795|+2.911|
|2025-12-R|27|30|+12.698|+3.284|30|+12.364|+3.285|
|2025-13-R|9|32|+23.026|+0.525|32|+23.026|+0.525|
|2025-14-R|6|32|-7.031|+1.189|32|-4.826|+1.313|
|2025-15-R|6|31|+15.271|+0.753|31|+15.393|+0.774|
|2025-16-R|6|31|+7.187|+0.194|32|+7.217|+0.187|
|2025-17-R|12|31|-1.732|+0.971|31|-2.465|+1.264|
|2025-18-R|6|32|-6.106|+1.322|32|-5.721|+1.405|
|2025-19-R|20|31|+27.282|+1.269|31|+26.945|+1.206|
|2025-20-R|12|32|+46.528|+1.960|32|+44.010|+1.951|
|2025-21-R|14|26|+17.799|+2.520|24|+18.550|+2.603|
|2025-22-R|9|20|+24.580|+4.403|21|+20.590|+4.891|
|2025-23-R|34|30|-4.020|+4.536|30|-4.016|+4.536|
|2025-24-R|6|32|+4.449|+0.938|32|+4.511|+0.927|

Forced entry supports 691 / 768 independent pairs and 733 / 768 cover pairs. Positive Δ means a slower immediate strategy.

**Chronological engineering diagnostic.** Across those eight circuits, the same three drivers supplied 595 eligible continuation estimates with peer trend and curve support. 557 had a comparable next numbered lap in the same stint and rain context. Mean absolute next-lap pace error with equal race weights was 0.502 s. Race means ranged from 0.165 to 1.017 s. The origin anchor, curve and common change were computed before consuming that next lap. This excludes transitions, represents selected dependent observations and cannot validate a tyre change or strategy.

## Acceptance scope

|Criterion|Status|Evidence or limit|
|---|---|---|
|Native integration and replay|IMPLEMENTED|Versioned journal, four integrated views, eight-circuit native check, 24 replays.|
|Reproduction and model decomposition|IMPLEMENTED|Four captured crossings and paired charge decomposition above.|
|Tyre pace model|IMPLEMENTED|Released driver baseline, robust compound slopes, hinge, scatter, correlated draws and age bands.|
|Physical endurance and cliff|PARTIAL|Stress exposures and event restrictions. No labelled failure outcomes, cliff hazard or complete stock.|
|Surface evolution and crossover|PARTIAL|Weather history, four change directions and reversal scenarios. No calibrated wetness, thermal response or empirical crossing time.|
|Traffic and recovery|PARTIAL|Asynchronous restricted field, shared service, response arms and impediment. Lapped traffic, legal DRS and actual passes unidentified.|
|Multiple objectives|IMPLEMENTED|Separate means, tail costs, position guard, regret and numerical screen.|
|Dynamic planning|PARTIAL|Replanning, legal finish, multiple compounds, two-change example and up to two simulated changes. No general inventory-aware global search.|
|Decision hierarchy|IMPLEMENTED|Conditional action, evidence limits and separate comparison verdict. No requirement that every label occur.|
|Native graphics|PARTIAL|Age evidence, dispersion and unsupported regions. Surface crossover is tabulated under stress. No supported physical crossover band.|
|Actual vs GMG|IMPLEMENTED|Common and scheduled endpoints, paired differences, matched gaps, conditional ranks, changed crew and rival policies.|
|Official finish probability and real operational superiority|BLOCKED|Incomplete causal, information-time and position evidence.|

The 2025 replays are development checks only. No fitting to observed pit laps. Empirical validation NOT_VALIDATED. Sprint 2 ACTIVE — CONDITIONAL EXIT. Holdout SEALED. Task 12 pilot NO-GO. See [method](V05_METHOD.md) for model boundaries.
