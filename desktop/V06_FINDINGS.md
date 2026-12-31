# Desktop 0.6 · 2025 replay audit

Three managed drivers in each of eight development races. Every confirmed origin is retained in the attached CSV. On each row, the old and new recommendations see the same physical crossing, independent of all future entries. Actual in-laps and the first confirmed post-stop compounds are joined only after replay completion. A question mark means that the next numbered lap was unavailable. A recorded in-lap alone need not mean completed service.

The table shows the first supported v0.6 origin per driver. N is supported origins / confirmed crossings. Delta compares the selected plan with the fastest **different** screened route priced by the same v0.6 model. Negative means lower expected time. P10–90 is paired scenario dispersion, in seconds. This is neither a measured saving over the real team nor a cross-version performance estimate. The CSV also provides MCSE, age trajectories, alternative stop counts, rejoin exposure and up to three nearest released rival windows. Empty fields mean unavailable.

| Race | Driver | N old | N new | L | v0.5 call and plan | v0.6 call and plan | Recorded entries | Alternative | Δ s [P10, P90] |
|---|---|---:|---:|---:|---|---|---|---|---:|
| Australia | Norris | 10/53 | 10/53 | 12 | PREPARE COMPOUND CHANGE · L26  →  INTERMEDIATE | FINISH ON CURRENT SET · finish | L34 HARD + L44 INTERMEDIATE | L28 INTERMEDIATE | -16.88 [-215.65, 187.05] |
| Australia | Verstappen | 9/53 | 9/53 | 12 | PREPARE COMPOUND CHANGE · L28  →  INTERMEDIATE | FINISH ON CURRENT SET · finish | L34 MEDIUM + L46 INTERMEDIATE | L28 INTERMEDIATE | -15.63 [-212.93, 185.35] |
| Australia | Leclerc | 9/53 | 9/53 | 12 | PREPARE COMPOUND CHANGE · L29  →  INTERMEDIATE | FINISH ON CURRENT SET · finish | L34 HARD | L28 INTERMEDIATE | -15.67 [-208.21, 180.87] |
| Japan | Norris | 41/53 | 41/53 | 6 | STAY OUT — REASSESS NEXT LAP · L34  →  HARD | EXTEND STINT · L52 HARD | L21 HARD | L51 HARD | -0.38 [-3.04, 2.21] |
| Japan | Verstappen | 41/53 | 41/53 | 6 | STAY OUT — REASSESS NEXT LAP · L32  →  HARD | EXTEND STINT · L52 HARD | L21 HARD | L51 HARD | -0.14 [-7.12, 6.92] |
| Japan | Leclerc | 41/53 | 41/53 | 6 | STAY OUT — REASSESS NEXT LAP · L35  →  HARD | EXTEND STINT · L52 HARD | L21 HARD | L51 HARD | -0.34 [-3.67, 3.00] |
| Bahrain | Norris | 35/56 | 35/56 | 6 | STAY OUT — REASSESS NEXT LAP · L34  →  MEDIUM | EXTEND STINT · L22 HARD | L10 MEDIUM + L32 ? | L23 HARD | -0.07 [-7.12, 6.69] |
| Bahrain | Verstappen | 23/57 | 23/57 | 6 | STAY OUT — REASSESS NEXT LAP · L31  →  HARD | EXTEND STINT · L15 SOFT + L33 HARD | L10 HARD + L26 MEDIUM | L15 HARD + L39 SOFT | -0.01 [0.00, 0.00] |
| Bahrain | Leclerc | 34/56 | 34/56 | 6 | STAY OUT — REASSESS NEXT LAP · L20  →  SOFT | EXTEND STINT · L9 SOFT + L33 SOFT | L17 MEDIUM + L32 ? | L10 SOFT + L33 SOFT | -0.10 [-4.77, 4.49] |
| Monaco | Norris | 22/78 | 45/78 | 16 | INSUFFICIENT EVIDENCE · unavailable | EXTEND STINT · L25 SOFT + L52 MEDIUM | L19 HARD + L50 HARD | L26 SOFT + L53 MEDIUM | 0.00 [0.00, 0.00] |
| Monaco | Verstappen | 0/78 | 47/78 | 16 | INSUFFICIENT EVIDENCE · unavailable | WAIT ONE LAP · L18 MEDIUM + L48 MEDIUM | L28 MEDIUM + L77 SOFT | L17 MEDIUM + L47 MEDIUM | 0.31 [-10.37, 11.25] |
| Monaco | Leclerc | 23/78 | 45/78 | 16 | INSUFFICIENT EVIDENCE · unavailable | EXTEND STINT · L25 MEDIUM + L51 SOFT | L22 HARD + L49 MEDIUM | L26 MEDIUM + L51 SOFT | -0.01 [0.00, 0.00] |
| Great Britain | Norris | 15/46 | 15/46 | 27 | PREPARE COMPOUND CHANGE · L29  →  INTERMEDIATE | TARGET PIT WINDOW · L32 INTERMEDIATE | L11 INTERMEDIATE + L44 MEDIUM | L33 INTERMEDIATE | -0.05 [-1.23, 0.81] |
| Great Britain | Verstappen | 15/46 | 15/46 | 27 | PREPARE COMPOUND CHANGE · L30  →  INTERMEDIATE | FINISH ON CURRENT SET · finish | L11 INTERMEDIATE + L41 MEDIUM | L42 INTERMEDIATE | -19.82 [-108.37, 77.41] |
| Great Britain | Leclerc | 12/47 | 12/47 | 27 | PREPARE COMPOUND CHANGE · L31  →  INTERMEDIATE | FINISH ON CURRENT SET · finish | L10 INTERMEDIATE + L42 SOFT | L42 INTERMEDIATE | -19.48 [-105.84, 73.70] |
| Belgium | Norris | 25/41 | 25/41 | 9 | PREPARE COMPOUND CHANGE · L19  →  INTERMEDIATE | WAIT ONE LAP · L11 INTERMEDIATE + L22 INTERMEDIATE + L33 INTERMEDIATE | L13 HARD | L10 INTERMEDIATE + L21 INTERMEDIATE + L32 INTERMEDIATE | -0.29 [-1.80, 0.84] |
| Belgium | Verstappen | 29/41 | 29/41 | 9 | PREPARE COMPOUND CHANGE · L26  →  INTERMEDIATE | WAIT ONE LAP · L11 INTERMEDIATE + L22 INTERMEDIATE + L33 INTERMEDIATE | L12 MEDIUM | L12 INTERMEDIATE + L23 INTERMEDIATE + L33 INTERMEDIATE | -1.14 [-3.68, 1.28] |
| Belgium | Leclerc | 29/41 | 29/41 | 9 | PREPARE COMPOUND CHANGE · L19  →  INTERMEDIATE | WAIT ONE LAP · L11 INTERMEDIATE + L22 INTERMEDIATE + L33 INTERMEDIATE | L12 MEDIUM | L12 INTERMEDIATE + L23 INTERMEDIATE + L33 INTERMEDIATE | -0.95 [-2.77, 0.92] |
| Italy | Norris | 36/53 | 36/53 | 6 | STAY OUT — REASSESS NEXT LAP · L29  →  HARD | WAIT ONE LAP · L8 SOFT | L46 SOFT | L7 SOFT | 0.95 [-17.70, 17.39] |
| Italy | Verstappen | 38/53 | 38/53 | 6 | STAY OUT — REASSESS NEXT LAP · L28  →  HARD | WAIT ONE LAP · L8 SOFT | L37 HARD | L7 SOFT | 0.25 [-5.16, 4.85] |
| Italy | Leclerc | 33/53 | 33/53 | 9 | STAY OUT — REASSESS NEXT LAP · L31  →  HARD | EXTEND STINT · L52 SOFT | L33 HARD | L51 SOFT | -0.15 [-5.76, 5.45] |
| Qatar | Norris | 17/57 | 27/57 | 6 | INSUFFICIENT EVIDENCE · unavailable | EXTEND STINT · L25 SOFT + L32 MEDIUM | L25 MEDIUM + L44 HARD | L22 SOFT + L32 MEDIUM | -0.05 [-4.53, 4.54] |
| Qatar | Verstappen | 36/57 | 37/57 | 6 | INSUFFICIENT EVIDENCE · unavailable | EXTEND STINT · L25 SOFT + L32 MEDIUM | L7 MEDIUM + L32 HARD | L25 MEDIUM + L50 SOFT | -0.01 [0.00, 0.00] |
| Qatar | Leclerc | 34/57 | 35/57 | 6 | INSUFFICIENT EVIDENCE · unavailable | EXTEND STINT · L25 SOFT + L32 MEDIUM | L7 MEDIUM + L32 HARD | L25 MEDIUM + L50 SOFT | -0.05 [0.00, 0.00] |

## Accounting

1313 crossings, 607 earlier and 711 current supported calls. 690 have another distinct route. Additional stops 0 / 1 / 2 / 3 occurred at 355 / 305 / 35 / 16 crossings. These are overlapping forecasts, not realized visits or independent trials.

Review uses the frozen admission and event clock of each version. Differences may combine timing, constraints, context and model changes. The recorded reasons are a diagnostic explanation, not a controlled attribution. Early and long-range plans are particularly sensitive to the wear allocation. The expected times are scheduled-distance scenarios. Historical retirements, interruptions and lapped finishes can have different endpoints. No safety, calibration or performance claim follows from the comparison.
