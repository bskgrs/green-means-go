# Desktop 0.3.1 · 2025 Grand Prix acceptance matrix

All tests below used Norris (#4). Each replay starts before the race and consumes events chronologically until the feed ends. The first multi-car origin anchors the grid test. Counts describe a limited subfield under simulated conditions. They cannot establish whole-grid strategy support or estimate operational success.

- Positions counts drivers with measured coordinates. Crossings counts drivers with at least one confirmed crossing over the roster. No circuit shape was invented.
- Options counts origins with a feasible alternative set over all committed origins. Crew counts prior McLaren stationary times / all-team stationary times in the event. Only the former is a pre-race service distribution.
- Fork shows lap / cars. Grid shows valid pairs out of 32 under independent pace, adaptive versus deferring the first entry. Single is the separate single-driver schedule comparison. Match shows valid team-service grid pairs against the historical plan out of 32. A dash means the comparison was not admissible. A zero means it was attempted with no valid pair. Neither is a zero-second difference.
- D = dry compound rule. M = Monaco three-set check. Q = Qatar stint cap. All events assume replacement inventory. † indicates that simulated managed tyre age left observed support in at least one ex-ante pair.

|Round / GP | Data | Replay | Positions | Crossings | Options | Crew | Fork | Grid | Single | Match | Rule | Additional limits |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| 01 Australia | Ready | COMPLETE | 20 | 17/20 | 10/53 | 71/34 | L13/17 | 32† | UNAVAILABLE | — | D | Unconfirmed laps in matched horizon: [37] |
| 02 China | Ready | COMPLETE | 20 | 20/20 | 39/56 | 75/24 | L11/2 | 32† | PAIRED | 32 | D | Subfield only |
| 03 Japan | Ready | COMPLETE | 20 | 20/20 | 41/53 | 77/21 | L6/2 | 32† | PAIRED | 32 | D | Subfield only |
| 04 Bahrain | Ready | COMPLETE | 20 | 20/20 | 35/56 | 79/40 | L6/3 | 32† | UNAVAILABLE | — | D | Unconfirmed laps in matched horizon: [33] |
| 05 Saudi Arabia | Ready | COMPLETE | 20 | 19/20 | 32/48 | 83/19 | L8/7 | 32† | PAIRED | 32 | D | Subfield only |
| 06 Miami | Ready | COMPLETE | 20 | 19/20 | 18/57 | 85/18 | L39/15 | 32† | PAIRED | 32 | D | Subfield only |
| 07 Emilia-Romagna | Ready | COMPLETE | 20 | 20/20 | 37/63 | 87/37 | L6/4 | 32† | PAIRED | 12 | D | Unequal or incomplete matched horizon |
| 08 Monaco | Ready | COMPLETE | 20 | 20/20 | 22/78 | 91/39 | L56/9 | 32 | PAIRED | 32 | M | Stint proxy |
| 09 Spain | Partial data | COMPLETE | 19 | 19/19 | 38/66 | 95/54 | L6/3 | 32† | UNAVAILABLE | — | D | No car channel or UTC anchor · Historical schedule outside comparison envelope |
| 10 Canada | Ready | COMPLETE | 20 | 20/20 | 49/66 | 101/33 | L6/6 | 32† | UNAVAILABLE | — | D | Unconfirmed laps in matched horizon: [67, 68, 69, 70] |
| 11 Austria | Ready | COMPLETE | 20 | 17/20 | 41/70 | 106/32 | L9/16 | 31† | PAIRED | 19 | D | Unequal or incomplete matched horizon · Grid exclusions 1 |
| 12 Great Britain | Ready | COMPLETE | 20 | 18/20 | 15/46 | 110/28 | L27/2 | 32† | PAIRED | 32 | D | Subfield only |
| 13 Belgium | Ready | COMPLETE | 20 | 20/20 | 25/41 | 114/26 | L9/2 | 32† | PAIRED | 32 | D | Subfield only |
| 14 Hungary | Ready | COMPLETE | 20 | 20/20 | 57/70 | 116/27 | L6/4 | 32† | PAIRED | 32 | D | Subfield only |
| 15 Netherlands | Ready | COMPLETE | 20 | 20/20 | 33/64 | 119/39 | L6/3 | 32† | UNAVAILABLE | — | D | Unconfirmed laps in matched horizon: [65, 66, 67, 68, 69, 70, 71, 72] |
| 16 Italy | Ready | COMPLETE | 20 | 19/20 | 36/53 | 123/19 | L6/2 | 32† | PAIRED | 1 | D | Unequal or incomplete matched horizon |
| 17 Azerbaijan | Ready | COMPLETE | 20 | 19/20 | 27/48 | 125/20 | L12/8 | 32† | PAIRED | 16 | D | Unequal or incomplete matched horizon |
| 18 Singapore | Ready | COMPLETE | 20 | 20/20 | 36/62 | 126/21 | L6/3 | 31† | PAIRED | 21 | D | Unequal or incomplete matched horizon · Grid exclusions 1 |
| 19 United States | Ready | COMPLETE | 20 | 20/20 | 25/56 | 128/21 | L20/18 | 32† | PAIRED | 32 | D | Subfield only |
| 20 Mexico | Ready | COMPLETE | 20 | 20/20 | 53/71 | 130/25 | L12/19 | 32† | PAIRED | 32 | D | Subfield only |
| 21 São Paulo | Ready | COMPLETE | 20 | 19/20 | 46/71 | 133/36 | L14/17 | 32† | PAIRED | 0 | D | Unequal or incomplete matched horizon |
| 22 Las Vegas | Ready | COMPLETE | 20 | 19/20 | 30/50 | 137/22 | L9/10 | 32† | PAIRED | 20 | D | Unequal or incomplete matched horizon |
| 23 Qatar | Ready | COMPLETE | 20 | 20/20 | 17/57 | 139/41 | L34/3 | 32 | PAIRED | 32 | Q | Fresh spares assumed |
| 24 Abu Dhabi | Ready | COMPLETE | 20 | 20/20 | 40/58 | 143/26 | L6/3 | 32† | PAIRED | 28 | D | Unequal or incomplete matched horizon |

**Totals** · 802 / 1413 decision origins had options. 766 / 768 ex-ante pairs reached equal managed distance. 23 grid comparisons were indeterminate. The matched analysis admitted schedules at 19 rounds, with at least one pair at 18 and all 32 at 11. Direct and journal-based grid results were compared in full, including exclusions and individual sample trajectories.

## Melbourne · v0.3 to v0.3.1

Same L13 fork, managed #4, 17 supported cars. The old simulation sampled a whole lap for drivers already partway round. In 28/32 pairs at least one crossing would have preceded the fork. The interface displayed a failed first world, with #1 and #81 stuck on lap 12 and negative elapsed time. The corrected simulator samples the remaining innovation conditional on the car still running at the fork, within each pace and shared-condition scenario. It uses the Gaussian survival tail in log space. A deterministic lap that cannot survive is unsupported. No actual next crossing supplies its duration.

The new sample has 32/32 valid pairs. Both #1 and #81 reach lap 57 in the first valid world. The two strategies tie in all pairs. The old common fresh-set gain favored simultaneous L14 stops. A same-compound reset now uses the driver's local slope over at most the observed span when peer evidence exists. Cover responses follow the managed rival. In this example nobody stops after the fork under unchanged conditions. Intermediates reach 57 laps. This exposes missing endurance and crossover information. It does **not** validate a no-stop plan. The display flags extrapolation and suppresses direction. Lap 37 still blocks historical matching.

## Reading the comparisons

The simulator can use 32, 96, 192 or 384 paired worlds. A valid pair requires two feasible continuations and equal managed distance, plus the full scheduled horizon for a historical match. The first valid pair illustrates one trajectory. Faster frequency is conditional on valid pairs. MCSE is the sample SD of paired time differences divided by the square root of paired N, undefined below two. It measures sampling noise within this scenario only.

For a directional grid label every attempted pair must survive, so excluded trajectories cannot tilt the result. The smallest fixed budget supplies two 16-pair halves. Both the approximate 1.96 MCSE half-width and the split-half difference must fit the existing planning margin. The absolute mean difference must exceed the margin plus that half-width, with no managed age extrapolation. Auto checks precision at 96 and 192 before the 384 cap. These are numerical stability screens, without sequential confidence guarantees. Ties convey no preference. A single historical pair cannot support a directional result. Pit draws use sorted race keys so the journal and live inputs address identical seeded samples.

## Event and data limits

The [2025 calendar](https://www.formula1.com/en/racing/2025) and round-specific timing sources identify race sessions only. Scheduled distance adjusts for released aborted starts. See [FIA article 30.5](https://api.fia.com/system/files/documents/fia_2025_formula_1_sporting_regulations_-_issue_5_-_2025-04-30.pdf#page=37) and the [Qatar tyre instructions](https://www.fia.com/system/files/decision-document/2025_qatar_grand_prix_-_event_notes_-_pirelli_preview_v3.pdf#page=2). Dry running requires two specifications with a mandatory race compound. Intermediate or wet use waives the usual dry condition. Monaco also needs three sets. The planner conservatively waits for three recorded stints on a complete trace. Stint IDs cannot prove distinct physical sets. Qatar uses a 25-lap cap with reported starting tyre life and fresh replacement assumptions. Earlier set usage and exceptions cannot be independently certified. Early multi-stop requirements can leave the one-stop look-ahead unavailable. Elsewhere the planning envelope is no evidence of physical tyre life.

FastF1 snapshots and caches supply timing and sampled tracks. The pinned season inventory binds [OpenF1](https://openf1.org/docs/) race drivers, pit and session_result feeds by session key. Spain (9971) uses post-start OpenF1 location, weather and race control. Shared start markers align FastF1 3553.393 s with OpenF1 13:03:17.590 UTC on June 1. Both finish markers follow 5577.620 s later. This is elapsed-event alignment only. No car telemetry, absolute FastF1 UTC origin or same-race stationary service match is inferred. Replay cannot prove historical publication times or revisions. Results and DNS/DNF/DSQ flags appear after the replay only.

The prior uses 697 DHL-derived 2023 stops and eligible earlier 2025 races. Across 2025 there are 702 measured stationary durations. Earlier events enter after the later of scheduled end and last observed service plus 24 h as a conservative proxy. The source flags 54 archive services as irregular, including damage. All remain in the distribution. The five-second indicator is descriptive. OpenF1 provides no comparable universal cause field. The identity map joins Red Bull and Haas name variants. Racing Bulls and Kick Sauber start at zero in Melbourne because predecessor crew continuity is unverified. Missing service evidence leaves circuit totals or an explicit cost scenario. Stationary duration alone is not a net loss.

This is development replay. Real tyre inventory, degradation outside observed ages, future rain, red flags, traffic and strategic responses remain uncertain. Conditional comparisons cannot establish causal gains. Sprint 2 ACTIVE — CONDITIONAL EXIT · empirical validation NOT_VALIDATED · 2024 SEALED · Task 12 pilot NO-GO.
