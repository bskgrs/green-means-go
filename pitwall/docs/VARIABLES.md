# Variables: where each comes from, when it is known, what it did

One table per group in `src/pitwall/features.py`. A test keeps this file complete.

**When known.** *Before*: published before the start. *Live*: from rows up to 3 s before the
question, which is asked 30 s after the car crosses the line. *Learned*: from races that ended
before this one. **Kind.** *M* measured, *P* a stand-in for something not published, *R* a rule or
published plan. **Missing** is the share of pair questions without a value, 2018-2022 / 2023-2025.
Per pair question every car variable is used twice: the front car's, and the difference behind
minus front. Sources: OpenF1 (2023 on), TracingInsights (2018-2022), season files with a link per
fact. OpenF1 gives event times, not arrival times: how late a row really is published could not be
measured, 3 s is what OpenF1 states.

## Per car, from the race

| variable | unit | made from | known | kind | missing % |
|---|---|---|---|---|---|
| `softness` | 0 hard .. 2 soft | tyre set named by the feed after its first lap | live | M | 16 / 10 |
| `wet_tyre`, `tyre_named` | yes/no | same | live | M | 0 |
| `age`, `age_when_fitted` | laps | tyre age at the start of the set, laps since | live | M | 0 |
| `stops`, `compounds_used` | count | pit visits that changed tyres | live | M | 0 |
| `must_stop` | yes/no | tyre rule of the race and sets used so far | live | R | 0 |
| `on_outlap` | yes/no | pit visit on the lap before | live | M | 0 |
| `gap_ahead`, `gap_behind`, `gap_ahead_2`, `gap_behind_2` | s, at most 60 | line crossings; followers still on the lap are estimated | live | M | 0 |
| `gap_leader`, `position` | s, place | line crossings | live | M | 0 |
| `gap_ahead_trend` | s over 3 laps | line crossings | live | M | 5 / 4 |
| `cars_within_3s`, `laps_in_dirty_air` | count | line crossings | live | P for lost downforce | 0 |
| `level`, `spell`, `level_sd` | s a lap | tracker: pace of the car, short-lived form, its uncertainty | live | P for car, driver, fuel saving, engine mode together | 0 |
| `tyre_now`, `tyre_in_5`, `tyre_in_10`, `wear_rate` | s a lap | tracker: offset and wear of the compound | live | P for tyre state | 0 |
| `last_vs_expected`, `recent_vs_expected`, `slowing` | s, s a lap | clean laps against the tracker | live | P for damage, tyre cliff, saving | 2 / 1, `slowing` 22 / 20 |
| `pit_gain`, `planned_in` | s, laps | shortest remaining race over all legal tyre plans | live | P for the team's plan | `pit_gain` 5 / 6, `planned_in` 0 |
| `stop_1`, `stop_3`, `stop_5`, `stop_10`, `stop_15` | chance | learned stopping habit, planned laps ahead | live, learned | P | 0 |
| `rejoin_gap_ahead`, `rejoin_gap_behind`, `places_lost` | s, count | gaps and the usual loss of a stop | live | P for traffic after a stop | 0 |
| `undercut_threat`, `rival_answered` | yes/no | stops of the cars around | live | P | 0 |
| `penalty_seconds`, `penalty_stop` | s, yes/no | race control messages, not yet served | live | M | 0 |
| `speed_1`, `speed_2`, `speed_trap` | km/h against the field | median of clean laps so far | live | P for drag, engine and battery | 2 / 2 |
| `sector_1`, `sector_2`, `sector_3` | s against the field | last 5 laps, clean ones | live | P for corners and straights | 5 / 3 |

## Per car, from the weekend and from earlier races

| variable | unit | made from | known | kind | missing % |
|---|---|---|---|---|---|
| `quali`, `quali_vs_mate` | % of the best lap | best qualifying lap; deleted laps are not marked and count | before | M | 2 / 2, `quali_vs_mate` 4 / 3 |
| `practice`, `long_run` | % of the best / of the median car | best lap; runs of 6 laps | before | P for race pace; fuel load unknown | 0 / 1, `long_run` 19 / 26 |
| `quali_trap` | km/h against the field | 90th percentile of trap speeds | before | P for drag and engine | 1 / 2 |
| `grid` | place | starting grid | before | M | 3 / 0 |
| `driver_pace`, `driver_vs_mate`, `driver_wear` | s a lap | shrunk, fading means over the driver's races | learned | P for skill; only `vs_mate` takes the car out | 0 |
| `driver_start`, `driver_retires`, `driver_races` | places, share, count | same | learned | M of the past | 0 |
| `team_pace`, `team_sd` | s a lap | same, renamed teams joined by `id` | learned | P for chassis and aero | 0 |
| `team_retires`, `team_stop_loss`, `team_stop_spread`, `team_stop_lap` | share, s, s, share of race | same; stops against the median of the race | learned | P for reliability and the pit crew | 0 |
| `unit_pace`, `unit_trap`, `unit_retires` | s a lap, km/h, share | same, by who built the power unit | learned | P; cannot be told apart from the teams that use it | 0 |

An unknown name starts at the average of the field, so "missing" is 0 by design, not by knowledge.

## Of the race

| variable | unit | made from | known | kind | missing % |
|---|---|---|---|---|---|
| `lap`, `laps_left`, `share_done` | laps, share | scheduled distance | live, before | M | 0 |
| `status_vsc`, `status_sc`, `laps_since_neutral`, `neutral_laps` | yes/no, laps | race control | live | M | 0 |
| `wet`, `rain` | yes/no | tyres in use; rain sensor | live | M | 0 |
| `share_stopped`, `mean_stops`, `mean_age`, `running` | share, count, laps, count | field | live | M | 0 |
| `field_change` | s | same cars' clean laps, last 5 against the 5 before | live | P for the track drying or gripping up | 21 / 17 |
| `trend`, `base_level` | s a lap, s | tracker | live | P for fuel and track together | 0 |
| `wear_soft`, `wear_medium`, `wear_hard`, `offset_soft`, `offset_hard` | s a lap, s | tracker | live | P | 0 |
| `pit_loss`, `pit_loss_sc` | s | stops at this circuit and others | learned | M of the past | 0 |
| `passing`, `passing_sd`, `hold` | s, s, s | how much faster a car must be to pass | learned | P | 0 |
| `vsc_rate`, `sc_rate` | chance a lap | neutral phases of earlier races | learned | M of the past | 0 |
| `circuit_stops`, `circuit_first_stop`, `circuit_retires` | count, share, share | dry races at this circuit | learned | M of the past | 0 |
| `lap_length` | s | best qualifying or practice lap | before | M | 0 |
| `track_temp`, `air_temp`, `humidity`, `wind`, `pressure` | °C, °C, %, m/s, hPa | trackside station | live | M | 0 |
| `track_since_start`, `track_last_20` | °C | same | live | M | 0, 2 / 0 |
| `track_vs_practice` | °C | same, against practice | live, before | M | 0 |
| `hardness`, `tyre_step` | C-number | tyres brought to the race, season files | before, 2 weeks | R; the numbers are not a scale of grip and were renumbered in 2023 | 18 / 0 |

Measured on the 10,470 pair questions of 2018-2022 and the 8,356 of 2023-2025. Practice and qualifying of
2018-2022 come from the same source as its races; their times of publication are not known, the
sessions end hours or days before the race.

**Two more inputs of the forecast of who is ahead, made from the variables above.** Live place: the
place of every car in the OpenF1 `position` feed, newest row at most 3 s before the question, tells
whether the car behind has got past since the line (2023 on; the older source has none). Pit
states: trees that read the same variables say which of the two will stop first within 5, 10 and 15 laps.

## Evidence

Who is ahead, Brier error, 48 races of 2024-2025, paired by race, 95 %. Trees of the chosen size without pair network and pit states, which read all
variables themselves. **Left:** error *added* when the group is taken out of all variables (plus: the group was useful). **Right:** change when the
group alone joins the forecasts of the single models (minus: useful). Bold: the interval excludes zero.

| group | taken out of all | added alone |
|---|---|---|
| tyre | +0.00024 [-0.00004, +0.00051] | **-0.00055 [-0.00104, -0.00007]** |
| gaps | -0.00002 [-0.00022, +0.00017] | -0.00020 [-0.00063, +0.00023] |
| pace | +0.00002 [-0.00021, +0.00025] | -0.00030 [-0.00091, +0.00030] |
| plan | -0.00003 [-0.00021, +0.00013] | -0.00033 [-0.00072, +0.00004] |
| penalty | +0.00002 [-0.00012, +0.00016] | -0.00002 [-0.00014, +0.00010] |
| speed | -0.00001 [-0.00020, +0.00017] | +0.00001 [-0.00036, +0.00040] |
| weekend | +0.00003 [-0.00073, +0.00081] | -0.00046 [-0.00156, +0.00063] |
| driver | +0.00013 [-0.00030, +0.00055] | -0.00088 [-0.00200, +0.00025] |
| team | +0.00012 [-0.00018, +0.00040] | -0.00069 [-0.00184, +0.00048] |
| unit | +0.00002 [-0.00013, +0.00018] | +0.00001 [-0.00020, +0.00022] |
| clock | +0.00002 [-0.00013, +0.00017] | **-0.00037 [-0.00068, -0.00006]** |
| field | +0.00005 [-0.00008, +0.00018] | -0.00006 [-0.00088, +0.00057] |
| circuit | +0.00030 [-0.00011, +0.00091] | -0.00066 [-0.00223, +0.00042] |
| weather | -0.00000 [-0.00017, +0.00016] | -0.00022 [-0.00061, +0.00015] |
| nominated | -0.00005 [-0.00020, +0.00009] | +0.00002 [-0.00029, +0.00031] |
| random, one draw per question | +0.00004 [-0.00012, +0.00019] (added to all) | **+0.00013 [+0.00002, +0.00024]** |
| random, one draw per car | +0.00002 [-0.00014, +0.00018] (added to all) | **+0.00030 [+0.00007, +0.00050]** |
| random, one draw per team | +0.00006 [-0.00010, +0.00022] (added to all) | **+0.00033 [+0.00007, +0.00060]** |
| random, one draw per race | +0.00002 [-0.00015, +0.00019] (added to all) | +0.00023 [-0.00004, +0.00049] |

Error with all variables and the single models 2024 0.15170, 2025 0.14087. Against it: only the single models **+0.00183 [+0.00034, +0.00345]**;
only the variables **+0.00868 [+0.00615, +0.01108]**; no interactions **+0.00131 [+0.00032, +0.00241]**; only interactions of two
**+0.00046 [+0.00009, +0.00084]**; other seeds -0.00001 [-0.00012, +0.00010] and -0.00007 [-0.00022, +0.00009].

**What this shows.** The variables together help, and they help through interactions. **No single group is shown to be needed**: what one says the others
mostly say too. Alone, tyres and laps done and left are shown to help; all other groups, names of driver and team included, are not shown to. Random
numbers never helped, and made the small model slightly worse. With 45 comparisons about two intervals exclude zero by luck alone. All groups stay in: the setting was
chosen before this study, and the study changes nothing.

## Looked at, not used, and why

| candidate | source | status |
|---|---|---|
| Power of the engine, actual weight, fuel load, grip and wear of a compound | none | **unknowable** from open data; only the minimum weight and the fuel limit are published |
| Energy use, battery, brake, throttle | OpenF1 car data, 3.7 Hz | measured, 60-80 MB a race (estimate); not tried yet; speeds at three points stand in |
| Declared upgrades | FIA car presentation, about 53 h before | 2024 and 2025 only: too short to learn an effect that holds for a new car |
| Engine parts used, new parts | FIA, 26-75 h before | 2019-2025; for retirement, not tried yet |
| Tyre sets left per driver | no document | stand-in from practice and qualifying possible, not tried |
| Pirelli's ratings of a circuit (1-5) | images, 3-13 days before | 2019-2025 read by eye once, no second reading; not used until checked |
| Tyre pressure and camber limits | FIA preview | 2022 on; not used |
| Length, corners, straights, height | circuit_geometry.csv, 34 circuits | last layout only, one source without a licence; the learned effects of a circuit stand in |
| Age of the surface | no structured source | not used |
| Weather forecast | Open-Meteo day-ahead runs | from 2024; before that a new decoder and about 10-20 MB a race (estimate); not used |
| Weather archives | Open-Meteo archive, Meteostat | only known **after** the race: must not be used |
| Wind direction | OpenF1 | does not agree with any archive (70° apart): not used |
| Team radio, news | OpenF1, web | not used: no transcript, time of publication unknown |

Effects that change together with the year (cars, tyres, rules, line-ups) cannot be separated by
these data. A driver's number is a driver in that car; a unit's number is that of its teams.

## Terms

OpenF1 and Jolpica: CC BY-NC-SA 4.0. TracingInsights: MIT or Apache on files whose data belong to
Formula 1. FIA and Pirelli pages: personal use, no republication. So raw data stays out of the
repository, use is non-commercial, and the season files hold single facts with a link.
