# Green Means Go · Desktop 0.6

**Public clone:** open **Launch.cmd** after installing Python 3.11 dependencies
as in the root README. This launches the self-contained synthetic frontier demo.
Use `python -B desktop/app.py --json` for headless output or
`--plot docs/demo-frontier.png` to generate a real output chart (from root).
For the full historical replay, the authorized, hash-matching
`season_2025.json`, `season_pit/` and `pit_sources/` must be supplied locally;
they are deliberately not included in this repository. From the root run
`python -B desktop/app.py --historical` only with those inputs.

**Historical replay (requires authorized inputs):** Choose any 2025 Grand Prix and a driver, then use **Next window** to reach a supported decision. **Start**, **Pause**, **Step lap**, the speed selector and **Finish replay** control the event clock. Each restart creates its own SQLite journal under `%LOCALAPPDATA%\GreenMeansGo\replays`.

**Ready** indicates local inputs are present. The loader checks their hashes. **Partial data** allows replay with missing channels. **Download required** requests a timing rebuild from an intact snapshot or a FastF1 fetch for the selected round. **Pause** cancels an active download. Only matching timing bytes enter `%LOCALAPPDATA%\GreenMeansGo\season-2025`. Upstream revisions and broken source bindings can result in **Unsupported**. Restore the verified feed if a hash check fails. Optional missing telemetry remains unavailable.

Select **Next window** and **Pit intelligence →**. Compare the supported stop timings, rival responses and surface-change stress paths. Grid scenarios run from **Strategy lab**. **Actual vs GMG** opens at the finish. Both the strict scheduled finish and the common checkpoint have separate denominators. See [0.6 assumptions and search](V06_METHOD.md) and [the eight-race replay comparison](V06_FINDINGS.md). The v0.5 reports are retained for comparison.

## Workstation

| Screen | How to read it |
|---|---|
| Pit stop intelligence | Compare keeping the option open with finishing on the present set. The first row projects a continuation. Read the selected plan below the table. Switch between alternatives, rival response, weather stress and tyre evidence. Dashed lines mark unsupported ages. |
| Pit wall | The tower shows the last confirmed crossing, source position, tyre, age and pit visits or entry/exit status. The map draws released position measurements. The managed-driver panel compares pit-now with the best feasible delay. The bottom strip shares a lap axis across current windows and the observed stint. |
| Competitor windows | Each driver's last supported origin, elapsed estimate age, relative pace, gap, scenario range and current support are shown separately. Incomplete, expired and interrupted estimates lose their current window. A window identifies low model cost, not the driver's future action. |
| Strategy lab | The latest supported origin is selected on entry. Compare tyre, pit loss, fresh-set gain, inventory, tolerance and rival response. The engine prices up to three additional stops on the same released inputs. A short-history preview is explicitly assumption-based. |
| Decision history | Filter committed decisions or changes, inspect the cutoff and inputs, or reopen a saved journal. An analyst can lock one separate plan at a current crossing. Each record binds the previous record and its own payload. |
| Actual vs GMG | After the finish, inspect the historical trajectory, the original adaptive branch and the paired cost difference between the observed and simulated policies. An incomplete observed schedule suppresses the paired result. Negative paired seconds favor GMG within the specified scenario. |
| Pit crew intelligence | Inspect individual service times, team distributions, event-block uncertainty and the current circuit breakdown. The panel identifies the source and fallback at the selected cutoff. |
| Pit stop intelligence | A recorded time scenario, uncertainty screen, alternative stop table, shared garage, rival and weather stresses. A blank cell indicates absent support. |
| Grid simulation | In Strategy lab choose the crew model, rival policy, shared track scenario and world count, then select **Run field scenario**. Compare elapsed-time and same-distance gap changes. Inspect the first valid paired world's per-driver stops, laps and gaps. |

## Strategy and information

The desktop engine receives only released archive events. Historical first-arrival and revision times are unavailable. Replay uses session event time as a proxy. Measured telemetry is display-only. All 24 completed-lap and source snapshot pairs are SHA-256 pinned. Optional local car and position caches are verified before decoding.

Each supported crossing has a single managed action, a conditional schedule, and a separate set of alternatives. A green track alone does not confirm pit access. Check the lane, stock and extrapolation flags. The schedule table shows the best continuation per first entry. The inspector compares complete alternatives, their time, downside and position exposure.

The first supported origin starts a single-car branch. The field branch requires at least two supported cars. Pit now forces the earliest entry. Wait one defers and reprices after a simulated lap. Extend, Other tyre and Other stops use origin-feasible alternatives when available. Identical action paths carry no evidence for preferring an action. Opponent responses, SC, VSC and weather changes are assumptions. See [the method](V06_METHOD.md) for the numerical screens and remaining identification limits.

Post-race pairing requires a common time origin, complete numbered-lap coverage and bound entries, exits and compounds through the same finish. Both policies run under identical random draws and exogenous conditions. The realized-schedule variant uses rain and control exposure by historical lap index. The hypothetical weather reversal and neutralisation deliberately stress the result. SC/VSC delays and pit factors are assumed. A red interruption or unresolved weather suppresses the realized-schedule variant. The realized historical elapsed time includes actual interruptions and is displayed separately.

## Reproduction

The verified public test command is `python -B scripts/run_public_checks.py`
from the repository root. The following legacy historical integration commands
are out of scope for the public tests and require matching authorized data.
Do not treat them as passed by running the synthetic demo.

From the desktop directory, run these commands using the project's Python environment.

```powershell
..\.venv\Scripts\python.exe -B -m unittest -v test_desktop test_adaptive test_pit_grid test_season test_intervention test_frontier test_v06
..\.venv\Scripts\python.exe -B season_replay_audit.py "$env:TEMP\gmg-season-check"
..\.venv\Scripts\python.exe -B gui_check.py "C:\Users\<USER>\Documents\Codex\gmg-desktop-gui-check"
```

The GUI check exercises native controls in a temporary replay directory and saves native window captures across eight circuits. V04_FINDINGS.md records the preceding release. **V02_FINDINGS.md** preserves the previous release investigation.

