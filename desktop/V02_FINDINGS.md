# Desktop 0.2 · Model investigation and capability comparison

Both development replays use the same pinned 2025 sources as 0.1. The legacy reproduction and single-assumption perturbations are retained in baseline.json in the release evidence directory. Model settings were chosen without targeting realized pit laps or finishing positions.

| Melbourne / Norris | Evidence |
|---|---|
| L12 commitment in 0.1 | The first decisive model record recommended staying out, then fitting intermediates at L56. The net slope was approximately −1.145 s/lap. Setting the slope to zero in that record moved the near-optimal window to L37–45. Allowing the current set to finish under the endurance assumption selected no stop. |
| L32 field pattern in 0.1 | Norris −0.326 s/lap and L50–56. Verstappen's latest crossing was L31, with −0.438 s/lap and L54–56. Removing Norris's slope moved his window to L38–46. Removing the assumed fresh gain left L56. Raising the common assumed pit loss from 23 to 30 seconds preserved the ordering of compulsory single-stop timings. |
| Time comparison in 0.1 | From the L12 crossing to L57, observed elapsed time was 4,633.3 s. The continuing-green median was 3,929.28 s. The arithmetic difference of 704.02 s mixes environments, interruptions, pace assumptions and strategy. Its components are unidentified. |
| L32 in 0.2 | Sixteen other drivers supplied compatible changes. The shared estimate was −0.320 s/lap, leaving −0.0056 s/lap of the Norris net slope. L33 had the lowest base mean. Doubling trend persistence extended the window through L34, and the immediate action was indeterminate. This supports treating the old net slope as a field-associated trend at this origin. Fuel, track drying and tyre effects cannot be separated. |
| Melbourne finish in 0.2 | 53 confirmed managed origins. Historical entries L34 and L44. From the L12 origin, the ex-ante simulation gave 3,739.3 / 3,851.2 / 3,936.6 s (P10/50/90). Official elapsed and the ex-ante distribution are shown separately. Unconfirmed L37 prevents a matched strategy comparison. |
| Suzuka finish in 0.2 | L6–53 matched horizon. The historical schedule entered on L21. In one preselected simulated world the adaptive branch entered on L9. Under origin conditions, paired GMG-minus-historical strategy P10/50/90 was −31.4 / −16.1 / −0.7 s. Under the hypothetical weather reversal and neutralisation it was −221.0 / −140.2 / −73.8 s. This sensitivity limits interpretation. All figures are model-conditional. |

The v0.1 slope already flattened after one observed span. The sustained old-set offset, restart of the fresh-set curve, future-stint assumptions, legally available alternatives and mandatory one-stop horizon all contribute to model behavior. The source does not identify unique causal contributions.

| Capability | 0.1 | 0.2 |
|---|---|---|
| Timing decisions | First decisive plan held to finish in review | Immutable live advice plus a separate simulated trajectory that replans after each crossing |
| Pace and tyres | Driver net slope, fixed central replacement | Shared and local pace components, decaying persistence, five compound scenarios, conditional no-stop and additional stops |
| Opponents | Reported windows and scenarios | Freshness gating and paired traffic, cover and teammate-queue costs, two-crossing gap scenarios |
| Comparison | Raw historical vs continuing-green time gap | Same-environment counterfactual comparison with explicit coverage and distance gates |
| Application | Native replay and five functional tabs | Integrated timing/map/strategy wall, common lap axis, filtered decision history, post-race delta and tyre timelines |

Race-control exposure is approximated on a historical lap index. The simulator lacks verified set inventories, an identified compound crossover, full-field interaction after divergence and independent predictive validation. Recorded event time proxies historical availability. Sprint 2 remains ACTIVE — CONDITIONAL EXIT. Empirical validation remains NOT_VALIDATED. The 2024 holdout remains SEALED. Task 12 pilot remains NO-GO.
