# Desktop 0.4 · 2025 development replay

## Acceptance matrix

All 24 replays reproduced the committed journal. The first supported multi-car fork for McLaren #4 returned 768 of 768 completed equal-distance policy pairs, up from 766. The 24 calls remained indeterminate. Identical policies can yield ties, including zero MCSE. Neither completion nor a small simulation error establishes a race advantage.

19 historical schedules reached comparison. Both branches ran the full distance in 524/608 pairs across 18 races. The shared lap comparison admitted 374/608 across 12 races. Its checkpoint is the last lap reached by every completed pair in that race. Each plan must also complete the post-stop crossing. At Imola, for instance, 31 pairs reached L63 but no adaptive out-lap qualified by the shared L62 cutoff. Counts overlap and must never be added. A dash indicates that the schedule was ineligible.

Cars are fork participants / roster. Plans are supported origins / committed records. Crew counts are prior team samples / current event archive measurements for all teams. The latter are retrospective only. Fork pairs compare policies. Single indicates availability of a separate fixed-schedule single-car comparison. Full and shared compare the adaptive grid with a fixed observed schedule out of 32. All counts describe model support.

|GP|Inputs|Cars|Plans|Crew|Fork|Pairs|Single|Full|Shared|Exclusion or limit|
|---|---|---|---|---|---|---|---|---|---|---|
|Australia · Melbourne|Ready|17/20|10/53|71/34|L13|32|UNAVAILABLE|—|—|Unconfirmed laps in matched horizon: [37]|
|China · Shanghai|Ready|2/20|39/56|75/24|L11|32|PAIRED|32|L56 · 32|—|
|Japan · Suzuka|Ready|2/20|41/53|77/21|L6|32|PAIRED|32|L53 · 32|—|
|Bahrain · Sakhir|Ready|3/20|35/56|79/40|L6|32|UNAVAILABLE|—|—|Unconfirmed laps in matched horizon: [33]|
|Saudi Arabia · Jeddah|Ready|7/20|32/48|83/19|L8|32|PAIRED|32|L50 · 32|—|
|Miami · Miami|Ready|15/20|18/57|85/18|L39|32|PAIRED|32|L57 · 32|—|
|Emilia-Romagna · Imola|Ready|4/20|37/63|87/37|L6|32|PAIRED|31|L62 · 0|32 Adaptive out-lap outside shared horizon|
|Monaco · Monte Carlo|Ready|9/20|22/78|91/39|L56|32|PAIRED|32|L78 · 32|—|
|Spain · Catalunya|Partial data|3/19|38/66|95/54|L6|32|UNAVAILABLE|—|—|Historical schedule outside comparison envelope|
|Canada · Montreal|Ready|6/20|49/66|101/33|L6|32|UNAVAILABLE|—|—|Unconfirmed laps in matched horizon: [67, 68, 69, 70]|
|Austria · Spielberg|Ready|16/20|41/70|106/32|L9|32|PAIRED|30|L69 · 22|10 Adaptive out-lap outside shared horizon|
|Great Britain · Silverstone|Ready|2/20|15/46|110/28|L27|32|PAIRED|32|L52 · 32|—|
|Belgium · Spa-Francorchamps|Ready|2/20|25/41|114/26|L9|32|PAIRED|32|L44 · 32|—|
|Hungary · Hungaroring|Ready|4/20|57/70|116/27|L6|32|PAIRED|29|L69 · 0|32 Adaptive out-lap outside shared horizon|
|Netherlands · Zandvoort|Ready|3/20|33/64|119/39|L6|32|UNAVAILABLE|—|—|Unconfirmed laps in matched horizon: [65, 66, 67, 68, 69, 70, 71, 72]|
|Italy · Monza|Ready|2/20|36/53|123/19|L6|32|PAIRED|14|L52 · 32|—|
|Azerbaijan · Baku|Ready|8/20|27/48|125/20|L12|32|PAIRED|25|L50 · 0|32 Adaptive out-lap outside shared horizon|
|Singapore · Singapore|Ready|3/20|36/62|126/21|L6|32|PAIRED|31|L61 · 32|—|
|United States · Austin|Ready|18/20|25/56|128/21|L20|32|PAIRED|32|L56 · 32|—|
|Mexico · Mexico City|Ready|19/20|53/71|130/25|L12|32|PAIRED|29|L70 · 0|32 Adaptive out-lap outside shared horizon|
|São Paulo · Interlagos|Ready|17/20|46/71|133/36|L14|32|PAIRED|0|L69 · 0|32 Adaptive out-lap outside shared horizon|
|Las Vegas · Las Vegas|Ready|10/20|30/50|137/22|L9|32|PAIRED|22|L49 · 0|32 Adaptive out-lap outside shared horizon|
|Qatar · Lusail|Ready|3/20|17/57|139/41|L34|32|PAIRED|32|L57 · 32|—|
|Abu Dhabi · Yas Marina Circuit|Ready|3/20|40/58|143/26|L6|32|PAIRED|25|L57 · 0|32 Adaptive out-lap outside shared horizon|

Spain preserves relative timing without a verified absolute time origin or car telemetry. Its observed schedule exceeds the comparison envelope. For the other four unpaired schedules the recorded unconfirmed laps remain gaps.

## Targeted replay checks

Shown below are illustrative **single-car** simulated in-laps after each fork. An observed out-lap has a different clock convention and can predate the fork. None means no simulated change in that branch. The final column is the Red Bull #1 grid fork support. Race history was never a tuning target.

|GP|#4 v0.3.1|#4 v0.4|#4 recorded out-laps|#1 v0.4|#1 pairs|
|---|---|---|---|---|---|
|Australia · Melbourne|L14 INTERMEDIATE|None|L5 INTERMEDIATE, L35 HARD, L45 INTERMEDIATE|None|32/32|
|Japan · Suzuka|L9 HARD|L52 HARD|L22 HARD|L52 HARD|32/32|
|Bahrain · Sakhir|L8 HARD|L55 HARD|L11 MEDIUM|L55 HARD|32/32|
|Monaco · Monte Carlo|L57 MEDIUM|None|L20 HARD, L51 HARD|None|0/32|
|Great Britain · Silverstone|L29 INTERMEDIATE|L34 INTERMEDIATE|L12 INTERMEDIATE, L45 MEDIUM|None|32/32|
|Belgium · Spa-Francorchamps|L12 INTERMEDIATE|None|L1 INTERMEDIATE, L14 HARD|None|32/32|
|Italy · Monza|L8 HARD|L10 HARD|L47 SOFT|L52 HARD|32/32|
|Qatar · Lusail|L50 HARD|L50 HARD|L26 MEDIUM, L45 HARD|L32 HARD|32/32|

## What changed and what remains uncertain

- **Monza.** At L6 the old 1/32 counted the historical schedule at full distance. Of the remaining pairs, 28 finished on L53/L52 and three on L52/L52. The season tally counted a different comparison, with 32/32 policy pairs here. Revised timing and policy paths give 14 full pairs, 15 mixed and three short pairs. All 32 have comparable L52 crossings. No L52 finish is extrapolated to L53. The early hard switch persists in the single-car example. Reduced support at the finish matters.
- **Australia.** A common fresh-tyre benefit plus persistent rain and shared trigger logic encouraged simultaneous changes. Independent clocks, driver evidence and a conservative reset reduce forced changes. Long intermediate runs remain extrapolations. Synchronized triggers can still occur. No physical tyre survival claim follows.
- **Spa and Silverstone.** Rain persistence alone cannot identify a drying line. Reference paths still miss historical slick changes. The separate drying grid scenario yields illustrative medium entries at L12 and L30 respectively in world one. Standing water can trigger wets. No future rain enters the reference.
- **Monaco.** The former time objective could reset after the mandatory changes. With position recovery unsupported the new scenario defers that discretionary stop at the L56 fork. #1 has no supported grid fork before its late third stint. No simulated pass probability is assigned.
- **Japan and Bahrain.** Restricting the assumed fresh reset can push a mandatory change to the last legal opportunity. Neither the resulting long run nor an undercut is established by local net stint slopes. #1 in Japan has no admissible shared post-stop checkpoint. Bahrain's missing L33 prevents the #4 schedule comparison.
- **Qatar.** The 25-lap per-set cap includes prior mileage. Fresh spares are assumed and specific set identity remains unknown. Stint count is only a proxy for set changes.

See [methods and limitations](V04_METHOD.md). These retrospective and hypothetical scenarios describe an engineering check. Empirical validation remains NOT_VALIDATED. Sprint 2 remains ACTIVE — CONDITIONAL EXIT. The holdout is sealed and the Task 12 pilot remains NO-GO.
