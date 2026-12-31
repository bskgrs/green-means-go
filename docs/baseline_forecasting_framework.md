# Task 5 — Baseline forecasting design and feasibility

Green Means Go — A Robust Statistical Decision Support System for Formula 1 Race Strategy

Date: 2026-10-04. Scope: retrospective pseudo-real-time h=1 point benchmarks.
See [the exact policy](baseline_forecast_policy.md) and
[validation/acceptance report](../reports/task5_validation.md).

## Evidence and scientific question

The Task 4 canonical receipt at
`reports/deliveries/task4_closure_20261003T2111396025582Z/receipt.json` was checked:
all 16 applied hashes match. Task 4 COMPLETE; Sprint 2 ACTIVE. AGENTS, context,
README, the three Task 4 contracts, closure evidence, completed-lap construction,
comparability/eligibility/recovery/support methodology and relevant source/tests
were reviewed. The older task assignment in AGENTS is historical; the explicit
Task 5 request authorizes this bounded work.

At completion of driver lap n, what can simple past-only benchmarks say about
the location of confirmed LapTime for numbered n+1, conditional on Task 4's
observed continuation scenario? The parent estimand remains
`P(Y_(d,n+1) <= y | I_t^P, Q_r=1, C_r=1)`.

This task investigates point benchmarks relevant to that distribution. It does
not claim to have estimated the distribution itself. Final corrected historical
values and final retrospective cohort selection are inherited limitations;
event-time truncation is not verified live availability. No causal stay-out
effect, degradation coefficient or driver/car performance is identified.

## Zero support and a distinct experimental path

Direct empirical origin support remains **0/0/0/0** under the accepted exact-age
contract. Recorded age increases within the current stint, so an earlier origin
does not match the current origin age. This does not make a falsifiable naive
forecasting benchmark impossible, but it makes that forecast model-based age
extrapolation. It must not receive the empirical SUPPORTED label.

The strict-support path remains INSUFFICIENT EVIDENCE. Task 5 separately defines
an experimental point path under named persistence/location transport assumptions.
Its admissibility is an experiment design decision, not a claim that those
assumptions have been empirically verified. No accepted Task 4 policy is edited.

## The ladder and selected scope

B0 repeats the current completed origin duration. B1 takes the median of the
maximal contiguous compatible same-stint past suffix. Both use Level 0 borrowing
only, and both extrapolate one recorded age beyond their input history. The
window resets at a missing, unknown or incompatible preceding transition.
There is no hand-chosen five-lap window, search over windows or cross-driver pool.

B2 is assessed only for mathematical rank (two distinct age points). No trend
is fitted, and no linear/nonlinear shape is selected. More points do not isolate
fuel burn, traffic, track evolution, weather, management or physical tyre wear.
B3 uncertainty is designed conceptually but not estimated. A residual transport
and scale assumption would be needed; one or a few errors do not prove coverage.

After metadata feasibility, implementation gate A authorized only B0/B1 point
benchmarks. This is recorded in `reports/task5_baseline/implementation_gate.md`
before point evaluation. Requests needing intervals/distributions still abstain.
Different-stint, different-driver and broad-session borrowing stay disabled.

## Evaluation and interpretation

Each origin's input is whitelisted and temporally restricted. Point payloads
freeze before a separate evaluator reveals n+1. Target observation and scenario
membership are separate from point availability. Every R remains a separate
sensitivity population; all-origin rows and abstentions remain in the ledger.

No future record or full-session statistic tunes these methods. Evaluation is
prequential within one already-studied race, not a pristine confirmation set.
MAE, median absolute error and RMSE describe the issued, observed, scenario-
compatible population. Their denominators, driver/stint/compound composition
and target losses accompany them. Do not infer IID uncertainty or cross-race
superiority. B0 and B1 are compared on identical eligible scoring keys.

Null interval fields mean unavailable uncertainty, not zero spread. Coverage,
interval width, interval score and PIT are not fabricated for points. If future
intervals are accepted, freeze levels and evaluate coverage and sharpness with
dependence-aware uncertainty and sparse-group counts. Do not choose a method
merely because the current race's score is smaller.

## Software and audit boundaries

The minimal implementation reuses the existing PowerShell research-evidence
pattern from Task 4. It lives under `reports/task5_baseline/`, with a validation
entry point under `scripts/`, focused tests under `tests/`, and saved artifacts
under `outputs/runs/task5_20261004/`. It is not integrated into the production
Python package or a live service. No Python launch, dependency installation,
architecture change or existing-policy mutation was needed.

The source adapter takes origin-only fields. History construction may use a
previous transition's realized label only after its target ends by the query
origin. Tests remove all query/future rows, mutate target values/labels, reorder
inputs, and change a legitimate past value as a positive control. A future-
ended link cannot change even the frozen explanation metadata. These checks
cover the fixed accepted cohort's feature path, not upstream feed revision parity.

Forecast records preserve requested/used method, history keys/count/age range,
origin/scenario age, direct support, exact borrowing mechanism, extrapolation,
R, source rows, maximum admitted time, uncertainty and abstention reasons.
Evaluation labels and errors are separate artifacts. No silent fallback occurs.

## Acceptance boundary and next action

Task 5 can close for the bounded design/feasibility and B0/B1 **point experiment**
if the report's leakage, arithmetic, provenance and deterministic-rebuild checks
pass and canonical delivery is verified. It must not be described as acceptance
of calibrated probabilistic pace estimation, deployment, or the full Sprint 2
objective. B2/B3, cross-race validation and live reconstruction remain unimplemented.

The immediate next action is controlled delivery/receipt verification. Do not
start the next modelling task automatically. Any future uncertainty or trend
development needs a separate decision with diagnostics and a locked evaluation
design. Sprint 2 remains ACTIVE, never COMPLETE through this task.

## Methodological references

- [FPP3: Simple forecasting methods](https://otexts.com/fpp3/simple-methods.html)
  provides the naive last-observation benchmark. It does not validate persistence
  for this Formula 1 population.
- [FPP3: Time series cross-validation](https://otexts.com/fpp3/tscv.html)
  motivates training on preceding information at successive forecast origins.
- [FPP3: Point forecast accuracy](https://otexts.com/fpp3/accuracy.html)
  distinguishes forecast errors and standard point-loss summaries.

Accessed 2026-10-04. The same-stint suffix, support separation and abstention
contracts are explicit project decisions, not claims established by these sources.
