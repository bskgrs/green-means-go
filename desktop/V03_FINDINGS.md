# Desktop 0.3 · Data, pit losses and field simulation

The previous release estimated total pit loss and carried a single adaptive car beyond the first two projected rival crossings. This release retains that trajectory alongside a separate asynchronous field branch. Historical replay, ex-ante simulation and replay-conditioned comparisons have separate labels.

## Admissible pit observations

| Source | Lane visits | Stationary measurements | Use |
|---|---:|---:|---|
| 2023 DHL-derived public archive | Unavailable | 697 across 20 races | Historical team service, including 54 irregular flags. Two event placeholders supply no observation. |
| Melbourne 2025 | 82 | 34 | Service and timing matches when released. Prior for later demos only. |
| Shanghai 2025 | 25 | 24 | Earlier-event prior for Suzuka. |
| Suzuka 2025 | 21 | 21 | Released same-event timing matches. |

OpenF1 stop_duration measures stationary service. Its lane_duration measures lane passage. The DHL-derived source is a community archive of individual service observations. Raw files retain original identifiers, dates, flags and notes. A missing stop duration contributes no service observation. An archive record without separate entry/exit or verified stop ordinal leaves those quantities unknown. Driver number, event and lap bind records within their season. Only explicit team aliases are transferred. The full source URLs and downloaded SHA-256 values are in pit_sources/manifest.json. [OpenF1 field definitions](https://openf1.org/docs/#pit) · [2023 archive publisher](https://www.reddit.com/r/F1Technical/comments/1b4cqbt/)

The publication-date proxy is March 3, 2024 for the 2023 archive. For 2025 prior-race data the proxy is 24 hours after the last recorded race or service time. Same-race timing uses completed events at or before the decision. None of these proxies establishes first receipt or historical revision history. Team continuity, regulations and crew composition can change. The archive supplies no error adjudication for every slow stop. Durations above five seconds are retained and reported descriptively.

Before Australia, McLaren has 71 observations across 20 events. Its median is 2.83 s, mean 4.71 s and maximum 42.57 s. Before Japan, 77 observations across 22 events are available. The within-team distribution describes operational variability. Resampling whole races gives an illustrative mean-estimation band. Separate race-weight and individual-stop draws propagate uncertainty about the event mix. They provide no verified predictive coverage.

## Loss and chronology

The circuit comparator uses completed in/out laps against adjacent completed running. Driver, lap, passage time and lane duration must agree before observed stationary time can be removed from total loss. A total lacking a decomposition retains embedded service. Green-flag comparisons contain joint transit, transition, warm-up and incidental traffic effects. Rejoin and following delays in the simulator are additional explicit traffic scenarios. Lane elapsed time alone cannot identify net loss. The SC/VSC stress scales are assumptions about the nonservice component where service is separately identified.

## Worked strategy comparisons

- **Melbourne, Norris.** In v0.2 the L32 lowest-mean entry was L33 with an indeterminate immediate call. In v0.3 that call remains indeterminate. The crew panel shows the empirical stop distribution. In the replay there were 53 confirmed managed-driver origins and observed stops on L34 and L44. Missing L37 prevents the matched finish comparison.
- **Suzuka, Norris.** The v0.2 representative single-car branch stopped on L9 against the observed L21. The new comparison also advances supported rivals under the same random world. The installed GUI evidence records the supported field size, matched worlds, paired time difference and Monte Carlo standard error under fixed-total, empirical and cover scenarios. A common stop cost can cancel in a paired contrast when the schedules incur the same visit.
- **Controlled two-car comparison.** With a nine-lap distance, one-second starting gap, a three-second total stop and a one-second assumed fresh-set gain, an early stop worsens the managed car's finish gap by 0.246 s when the rival follows independent pace. If the rival covers on L8 the early stop improves that gap by 2.754 s. Both cars complete the same distance. This demonstrates a change in the competitive objective under specified assumptions.

The field simulator excludes drivers with stale or insufficient evidence. Its checkered flag, tyre inventory and retirement scenarios cannot establish official finishing-position distributions. Split-half means and Monte Carlo standard error describe sampling noise. Wider percentile bands describe variability under the model. Sprint 2 remains ACTIVE — CONDITIONAL EXIT, empirical validation NOT_VALIDATED, 2024 SEALED and the Task 12 pilot NO-GO.
