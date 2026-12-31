"""Versioned descriptive support, separate from eligibility and causal inference."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import hashlib
import json
from pathlib import Path

from .completed_laps import build_dataset, digest, number
from .eligibility import key

POLICY_VERSION = "comparison-support/1.0.0"
BASE_VERSION = "analysis-eligibility/1.0.0"
RECOVERY_VERSION = "recovery-sensitivity/1.0.0"
DEFINITIONS = ("R0", "R1", "R2", "R3")
MODES = ("within_driver", "between_driver", "within_driver_stint")
UNAVAILABLE = ("fuel_load", "traffic_exposure", "physical_tyre_set", "tyre_temperature",
               "car_setup", "track_grip", "latent_car_performance", "strategic_intent")
WEIGHTING = ("unweighted", "equal_observation", "future_cluster_aware",
             "future_target_population", "future_balancing")
FIELDS = {"driver_number", "source_stint", "compound", "tyre_age", "lap_number",
          "preceding_episode", "rainfall_context", "lap_start", "lap_end"} | set(UNAVAILABLE)
POLICY = {
    "version": POLICY_VERSION, "schema_version": 1,
    "support_scope": "existence of observed compatible contributions to a restricted descriptive population",
    "aggregation": "pair: known failure > unknown > supported; population: supported witness > possible witness > none",
    "default_recovery": None, "case_study": "same recorded tyre-age compound contrast; explicit within/between temporal rules",
    "interval": "positive intersection of [lap_start,lap_end), not equal leader lap numbers",
    "matching": "none: retain all feasible support witnesses; no assignment, sampling or balancing",
    "precision_adequacy": "unresolved; SUPPORTED never certifies adequate inferential information",
    "causal_interpretation_permitted": False, "effective_sample_size": None,
}


def estimands(session_id):
    """Explicit 3 compound contrasts x 4 definitions x 3 comparison scopes."""
    output = []
    for definition in DEFINITIONS:
        for left, right in combinations(("INTERMEDIATE", "HARD", "MEDIUM"), 2):
            for mode in MODES:
                output.append({
                    "estimand_id": f"compound/{left.lower()}-{right.lower()}/{mode}/{definition}",
                    "estimand_version": "1.0.0", "analysis_profile": "green_flag_pace",
                    "target_population": {"population_id": f"{session_id}/green_flag_pace/{definition}",
                        "version": "1.0.0", "session_id": session_id,
                        "definition": "confirmed completed source laps eligible under the named recovery definition",
                        "transport": "none beyond this recorded session; participation/completion selection remains"},
                    "comparison_groups": {"field": "compound", "values": [left, right]},
                    "comparison_mode": mode,
                    "outcome": {"variable": "lap_time_s", "functional": "F_group0(t | selected observed support population) - F_group1(t | selected observed support population), t in seconds; no standardization or effect interpretation",
                                "estimated": False},
                    "conditioning_variables": ["driver_number", "source_stint", "tyre_age", "preceding_episode", "rainfall_context"],
                    "support_variables": {
                        "exact": ["preceding_episode", "rainfall_context", "tyre_age"],
                        "interval_overlap": mode == "between_driver",
                        "bounded_distance": [] if mode == "between_driver" else [
                            {"field": "lap_start", "maximum": None, "justification": None, "evidence_ref": None}],
                        "stratification": ["preceding_episode", "rainfall_context"],
                        "descriptive_only": ["lap_number", "source_stint"],
                        "unavailable": list(UNAVAILABLE), "required_unavailable": []},
                    "recovery_definition": definition, "statistical_unit": "completed_driver_lap",
                    "dependence_units": ["session", "driver", "driver/source_stint", "preceding_control_episode", "driver_temporal_sequence"],
                    "weighting_rule": "unweighted", "weights_applied": False,
                    "missingness_rule": "no imputation; a possible counterpart yields UNKNOWN unless a known condition fails",
                    "interpretation_scope": "descriptive_associational",
                    "causal_interpretation_permitted": False,
                    "information_scope": "retrospective_snapshot",
                    "comparison_population": "eligible members having at least one observed opposite-group support witness",
                    "support_rationale": "Exact recorded age defines the target, not a physical tolerance. Between-driver positive clock overlap defines contemporaneous exposure. Within-driver laps cannot be simultaneous; their permissible time separation is unresolved. Episode and sampled rainfall separate observed regimes; no dry-track inference.",
                    "unresolved_thresholds": {"permissible_age_difference": None, "additional_time_distance_s": None,
                                              "minimum_independent_information": None},
                })
    return output


def validate_contract(contract):
    required = {"estimand_id", "estimand_version", "analysis_profile", "target_population", "comparison_groups",
                "comparison_mode", "outcome", "conditioning_variables", "support_variables", "recovery_definition",
                "statistical_unit", "dependence_units", "weighting_rule", "weights_applied", "missingness_rule",
                "interpretation_scope", "causal_interpretation_permitted", "support_rationale"}
    if required - contract.keys():
        raise ValueError("Incomplete estimand contract")
    if contract["analysis_profile"] != "green_flag_pace" or contract["recovery_definition"] not in DEFINITIONS:
        raise ValueError("This version supports explicit green_flag_pace recovery definitions only")
    if contract["causal_interpretation_permitted"] is not False or contract["interpretation_scope"] != "descriptive_associational":
        raise ValueError("Causal interpretation is not established")
    if contract["outcome"].get("estimated") is not False or not contract["outcome"].get("functional"):
        raise ValueError("Specify the future functional without claiming an estimated outcome")
    if contract["weighting_rule"] not in WEIGHTING or contract["weights_applied"] is not False:
        raise ValueError("Unknown weighting contract or prematurely applied weights")
    groups = contract["comparison_groups"]
    if groups["field"] != "compound" or len(groups["values"]) != 2 or len(set(groups["values"])) != 2:
        raise ValueError("Specify two distinct compound groups")
    if contract["comparison_mode"] not in MODES:
        raise ValueError("Unknown comparison mode")
    population = contract["target_population"]
    if not all(population.get(f) for f in ("population_id", "version", "session_id", "definition", "transport")):
        raise ValueError("Target population must be explicit and versioned")
    support = contract["support_variables"]
    if {"exact", "interval_overlap", "bounded_distance", "stratification", "descriptive_only", "unavailable", "required_unavailable"} - support.keys():
        raise ValueError("Incomplete support-variable roles")
    if not set(support["unavailable"] + support["required_unavailable"]) <= set(UNAVAILABLE):
        raise ValueError("Unavailable roles must name actually unavailable dimensions")
    if not support.get("exact") and not support.get("interval_overlap") and not support.get("bounded_distance"):
        raise ValueError("Presence of two groups alone cannot establish support")
    for role in ("exact", "stratification", "descriptive_only", "unavailable", "required_unavailable"):
        if not set(support.get(role, [])) <= FIELDS:
            raise ValueError("Unsupported or outcome-based support dimension")
    for bound in support.get("bounded_distance", []):
        if bound.get("field") not in FIELDS:
            raise ValueError("Unsupported bounded dimension")
        maximum = bound.get("maximum")
        if maximum is not None and (number(maximum) is None or number(maximum) < 0 or not bound.get("justification") or not bound.get("evidence_ref")):
            raise ValueError("Resolved bounds require a nonnegative value, justification and evidence reference")


def prepared_observations(confirmed, base, recovery):
    """Validate links without reinterpreting old eligibility policies."""
    if not confirmed or len({key(r) for r in confirmed}) != len(confirmed):
        raise ValueError("Empty or duplicate confirmed observations")
    if any(r.get("completion_status") != "confirmed" for r in confirmed):
        raise ValueError("Only Task 2 confirmed observations are admitted")
    source = {key(r): r for r in confirmed}
    base_rows = [r for r in base if r["analysis_profile"] == "green_flag_pace"]
    if len(base_rows) != len(source) or {key(r) for r in base_rows} != set(source):
        raise ValueError("Missing/duplicate base green_flag_pace decisions")
    base_map = {key(r): r for r in base_rows}
    indexed = {}
    for r in recovery:
        ident = (*key(r), r["sensitivity_definition"])
        if ident in indexed or key(r) not in source or r["sensitivity_definition"] not in DEFINITIONS:
            raise ValueError("Duplicate or unmatched recovery decision")
        lap, old = source[key(r)], base_map[key(r)]
        if (r["analysis_profile"] != "green_flag_pace" or r["policy_version"] != BASE_VERSION or old["policy_version"] != BASE_VERSION
                or r["recovery_policy_version"] != RECOVERY_VERSION
                or r["source_snapshot_hash"] != lap["source_snapshot_sha256"]
                or old["source_snapshot_hash"] != lap["source_snapshot_sha256"]
                or r["source_row_index"] != lap["source_row_index"]
                or old["source_row_index"] != lap["source_row_index"]):
            raise ValueError("Eligibility/recovery provenance mismatch")
        if r["eligibility_status"] not in ("eligible", "ineligible", "unknown"):
            raise ValueError("Unknown eligibility category")
        current_criteria = [c for c in r["criteria"] if c["criterion_id"] != "recovery_resolved"]
        old_criteria = [c for c in old["criteria"] if c["criterion_id"] != "recovery_resolved"]
        if digest(current_criteria) != digest(old_criteria):
            raise ValueError("Non-recovery eligibility criteria changed")
        context = r["recovery"]
        episode = context["episode_id"]
        if context["episode_context_result"] == "unknown":
            episode = None
        elif episode is None:
            episode = "no_prior_intervention"
        weather = lap.get("rainfall_observed")
        if lap.get("weather_sample_session_s") is None or "weather_sample_stale" in lap.get("quality_flags", []):
            weather = None
        indexed[ident] = {
            "key": list(key(lap)), "driver_number": lap["driver_number"], "driver_code": lap.get("driver_code"),
            "source_stint": lap.get("stint_number"), "compound": lap.get("compound"),
            "tyre_age": lap.get("tyre_life_laps"), "lap_number": lap["lap_number"],
            "lap_start": lap.get("lap_start_session_s"), "lap_end": lap.get("lap_end_session_s"),
            "preceding_episode": episode, "rainfall_context": weather,
            "recovery_definition": r["sensitivity_definition"], "eligibility_status": r["eligibility_status"],
            "source_row_index": lap["source_row_index"], "source_snapshot_hash": lap["source_snapshot_sha256"],
            "eligibility_reason_codes": r["blocking_reason_codes"], "quality_flags": lap.get("quality_flags", []),
            "source_flags": r["source_flags"],
        }
    if len(indexed) != len(source) * 4:
        raise ValueError("Need all four recovery definitions for every completed observation")
    return indexed


def pair_support(a, b, contract):
    """Check all possible witnesses, not a matching assignment or fitted metric."""
    checks = []
    def add(name, result, evidence):
        checks.append({"criterion": name, "result": result, "evidence": evidence})
    def equal(field):
        x, y = a.get(field), b.get(field)
        return "unknown" if x is None or y is None else "pass" if x == y else "fail"
    mode = contract["comparison_mode"]
    driver = equal("driver_number")
    if mode == "between_driver" and driver != "unknown":
        driver = "fail" if driver == "pass" else "pass"
    add(mode + ".driver", driver, [a.get("driver_number"), b.get("driver_number")])
    if mode == "within_driver_stint":
        add("same_source_stint", equal("source_stint"), [a.get("source_stint"), b.get("source_stint")])
    add("eligibility_known", "pass" if a["eligibility_status"] == b["eligibility_status"] == "eligible" else "unknown", [a["eligibility_status"], b["eligibility_status"]])
    add("group_known", "unknown" if a.get("compound") is None or b.get("compound") is None else "pass", [a.get("compound"), b.get("compound")])
    support = contract["support_variables"]
    for field in support["exact"]:
        add("exact." + field, equal(field), [a.get(field), b.get(field)])
    if support["interval_overlap"]:
        times = [number(r.get(f)) for r in (a, b) for f in ("lap_start", "lap_end")]
        if None in times or times[1] <= times[0] or times[3] <= times[2]:
            result = "unknown"
        else:
            result = "pass" if max(times[0], times[2]) < min(times[1], times[3]) else "fail"
        add("contemporaneous_intervals", result, times)
    for bound in support["bounded_distance"]:
        values = [number(r.get(bound["field"])) for r in (a, b)]
        limit = number(bound.get("maximum"))
        result = "unknown" if limit is None or None in values else "pass" if abs(values[0] - values[1]) <= limit else "fail"
        add("bounded." + bound["field"], result, {"values": values, "maximum": limit,
                                                   "justification": bound.get("justification"), "evidence_ref": bound.get("evidence_ref")})
    for field in support["required_unavailable"]:
        add("unavailable." + field, "unknown", None)
    results = [c["result"] for c in checks]
    status = "UNSUPPORTED" if "fail" in results else "UNKNOWN" if "unknown" in results else "SUPPORTED"
    return status, checks


def distribution(observations, field):
    return dict(sorted(Counter(json.dumps(r.get(field), sort_keys=True) for r in observations).items()))


def ranges(observations, field):
    values = [number(r.get(field)) for r in observations]
    known = [v for v in values if v is not None]
    return {"min": min(known) if known else None, "max": max(known) if known else None,
            "known_count": len(known), "missing_count": len(values) - len(known)}


def group_diagnostics(observations):
    drivers = sorted({r["driver_number"] for r in observations})
    stints = sorted({(r["key"][0], r["driver_number"], r["source_stint"]) for r in observations if r["source_stint"] is not None})
    episodes = sorted({r["preceding_episode"] for r in observations if r["preceding_episode"] is not None})
    return {"observation_count": len(observations), "driver_count": len(drivers), "driver_ids": drivers,
            "driver_source_stint_count": len(stints), "driver_source_stint_ids": [list(s) for s in stints],
            "preceding_episode_count": len(episodes), "preceding_episode_ids": episodes,
            "session_count": len({r["key"][0] for r in observations}),
            "temporal_sequences": {d: [r["key"] for r in sorted(observations, key=lambda r: r["lap_number"]) if r["driver_number"] == d] for d in drivers},
            "ranges": {f: ranges(observations, f) for f in ("lap_number", "tyre_age", "lap_start", "lap_end")},
            "distributions": {f: distribution(observations, f) for f in ("compound", "source_stint", "preceding_episode", "rainfall_context", "recovery_definition", "lap_number")},
            "missingness": {f: sum(r.get(f) is None for r in observations) for f in ("tyre_age", "source_stint", "preceding_episode", "rainfall_context", "lap_start", "lap_end")},
            "independence_assumed": False, "effective_sample_size": None,
            "physical_tyre_set_identity": "unavailable"}


def evaluate_comparison(observations, contract):
    validate_contract(contract)
    observations = sorted(observations, key=lambda r: tuple(r["key"]))
    if len({tuple(r["key"]) for r in observations}) != len(observations):
        raise ValueError("Duplicate observation in comparison input")
    if any(r["key"][0] != contract["target_population"]["session_id"] or r["recovery_definition"] != contract["recovery_definition"] for r in observations):
        raise ValueError("Wrong target session or recovery population")
    groups = contract["comparison_groups"]["values"]
    pools = {g: [r for r in observations if r["eligibility_status"] != "ineligible" and r["compound"] in (g, None)] for g in groups}
    eligible = {g: [r for r in pools[g] if r["compound"] == g and r["eligibility_status"] == "eligible"] for g in groups}
    links = defaultdict(list)
    failures = defaultdict(Counter)
    unknown_criteria = defaultdict(Counter)
    pair_counts = Counter()
    seen_pairs = set()
    # This is an incidence audit of every feasible counterpart, not pair selection.
    for a in pools[groups[0]]:
        for b in pools[groups[1]]:
            if a["key"] == b["key"]:
                continue
            pair_id = tuple(sorted((tuple(a["key"]), tuple(b["key"]))))
            if pair_id in seen_pairs:
                continue
            seen_pairs.add(pair_id)
            result, checks = pair_support(a, b, contract)
            pair_counts[result] += 1
            for left, right in ((a, b), (b, a)):
                ident = tuple(left["key"])
                unknown_criteria[ident].update(c["criterion"] for c in checks if c["result"] == "unknown")
                if result != "UNSUPPORTED":
                    links[ident].append({"partner_key": right["key"], "support_status": result,
                                         "unknown_criteria": [c["criterion"] for c in checks if c["result"] == "unknown"]})
                else:
                    failures[ident].update(c["criterion"] for c in checks if c["result"] == "fail")
    decisions = []
    for r in observations:
        identity = tuple(r["key"])
        witnesses = sorted(links[identity], key=lambda w: (tuple(w["partner_key"]), w["support_status"]))
        support = None
        if r["compound"] is not None and r["compound"] not in groups:
            population, reason = "EXCLUDED", "population.outside_exposure_groups"
        elif r["eligibility_status"] == "ineligible":
            population, reason = "EXCLUDED", "population.ineligible"
        elif r["compound"] is None or r["eligibility_status"] == "unknown":
            population, support, reason = "UNKNOWN", "UNKNOWN", "population.membership_unknown"
        elif any(w["support_status"] == "SUPPORTED" for w in witnesses):
            population, support, reason = "INCLUDED", "SUPPORTED", "support.observed_counterpart"
        elif witnesses:
            population, support, reason = "UNKNOWN", "UNKNOWN", "support.possible_counterpart"
        else:
            population, support, reason = "EXCLUDED", "UNSUPPORTED", "support.no_compatible_counterpart"
        decisions.append({"observation_key": r["key"], "estimand_id": contract["estimand_id"],
            "estimand_version": contract["estimand_version"], "policy_version": POLICY_VERSION,
            "estimand_hash": digest(contract), "policy_hash": digest(POLICY),
            "eligibility_policy_version": BASE_VERSION, "recovery_policy_version": RECOVERY_VERSION,
            "information_scope": "retrospective_snapshot",
            "recovery_definition": contract["recovery_definition"], "group": r["compound"],
            "eligibility_status": r["eligibility_status"], "population_status": population,
            "support_status": support, "reason_code": reason, "witnesses": witnesses,
            "failed_pair_criteria_counts": dict(sorted(failures[identity].items())),
            "unknown_pair_criteria_counts": dict(sorted(unknown_criteria[identity].items())),
            "support_values": {f: r.get(f) for f in sorted(FIELDS)},
            "source_row_index": r["source_row_index"], "source_snapshot_hash": r["source_snapshot_hash"],
            "eligibility_reason_codes": r["eligibility_reason_codes"], "quality_flags": r["quality_flags"],
            "source_flags": r["source_flags"], "weight": None,
            "weighting_rule": contract["weighting_rule"], "weights_applied": False})
    if any(not pools[g] for g in groups):
        overall, reason = "UNSUPPORTED", "support.group_absent"
    elif pair_counts["SUPPORTED"]:
        overall, reason = "SUPPORTED", "support.restricted_observed_population_exists"
    elif pair_counts["UNKNOWN"] or any(r["population_status"] == "UNKNOWN" for r in decisions):
        overall, reason = "UNKNOWN", "support.required_evidence_unresolved"
    else:
        overall, reason = "UNSUPPORTED", "support.no_joint_context_overlap"
    diag = {g: group_diagnostics(eligible[g]) for g in groups}
    common_drivers = sorted(set(diag[groups[0]]["driver_ids"]) & set(diag[groups[1]]["driver_ids"]))
    common_stints = sorted(set(map(tuple, diag[groups[0]]["driver_source_stint_ids"])) & set(map(tuple, diag[groups[1]]["driver_source_stint_ids"])))
    overlap = {}
    for field in ("tyre_age", "lap_number", "lap_start"):
        a, b = (diag[g]["ranges"][field] for g in groups)
        lo = max(a["min"], b["min"]) if a["min"] is not None and b["min"] is not None else None
        hi = min(a["max"], b["max"]) if a["max"] is not None and b["max"] is not None else None
        overlap[field] = {"intersection": [lo, hi] if lo is not None and lo <= hi else None,
                          "missingness_present": bool(a["missing_count"] or b["missing_count"]),
                          "interpretation": "marginal diagnostic only; not sufficient for joint support"}
    strata = defaultdict(lambda: {g: [] for g in groups})
    for g in groups:
        for r in eligible[g]:
            values = {f: r.get(f) for f in contract["support_variables"]["exact"]}
            strata[json.dumps(values, sort_keys=True)][g].append(r["key"])
    cells = [{"values": json.loads(label), "members": members,
              "presence": "both_groups" if all(members[g] for g in groups) else "one_group",
              "context_complete": all(v is not None for v in json.loads(label).values())}
             for label, members in sorted(strata.items())]
    supported_keys = {tuple(r["observation_key"]) for r in decisions if r["population_status"] == "INCLUDED"}
    supported_diag = {g: group_diagnostics([r for r in eligible[g] if tuple(r["key"]) in supported_keys]) for g in groups}
    decision_map = {tuple(r["observation_key"]): r for r in decisions}
    stratified = defaultdict(lambda: {g: Counter() for g in groups})
    for g in groups:
        for r in eligible[g]:
            label = json.dumps({f: r.get(f) for f in contract["support_variables"]["stratification"]}, sort_keys=True)
            stratified[label][g][decision_map[tuple(r["key"])]["support_status"]] += 1
    strata_diagnostics = [{"values": json.loads(label),
        "groups": {g: {s: counts[g].get(s, 0) for s in ("SUPPORTED", "UNSUPPORTED", "UNKNOWN")} for g in groups}}
        for label, counts in sorted(stratified.items())]
    warnings = ["precision_adequacy_not_established", "no_causal_identification", "observations_not_iid"]
    if any(supported_diag[g]["observation_count"] == 1 for g in groups):
        warnings.append("singleton_supported_group")
    if any(supported_diag[g]["driver_count"] == 1 for g in groups):
        warnings.append("single_driver_supported_group")
    if not common_drivers:
        warnings.append("no_within_driver_group_overlap")
    if len(set(e for g in groups for e in supported_diag[g]["preceding_episode_ids"])) <= 1:
        warnings.append("at_most_one_supported_event_context")
    unknown = sum(r["population_status"] == "UNKNOWN" for r in decisions)
    outside = sum(r["support_status"] == "UNSUPPORTED" for r in decisions)
    report = {"estimand_id": contract["estimand_id"], "estimand_version": contract["estimand_version"],
        "estimand_hash": digest(contract), "policy_version": POLICY_VERSION, "policy_hash": digest(POLICY),
        "eligibility_policy_version": BASE_VERSION, "recovery_policy_version": RECOVERY_VERSION,
        "recovery_definition": contract["recovery_definition"], "comparison_mode": contract["comparison_mode"],
        "groups": groups, "support_status": overall, "reason_code": reason,
        "eligible_source_population": sum(r["eligibility_status"] == "eligible" for r in observations),
        "eligible_pair_population": sum(len(v) for v in eligible.values()),
        "population_counts": dict(Counter(r["population_status"] for r in decisions)),
        "supported_observations": len(supported_keys), "unsupported_observations": outside,
        "unknown_observations": unknown, "target_coverage": "EMPTY_COMPARISON_GROUP" if any(not pools[g] for g in groups) else "UNKNOWN" if unknown else "PARTIAL" if outside else "COMPLETE_FOR_OBSERVED_ELIGIBLE_GROUPS",
        "group_diagnostics": diag, "supported_group_diagnostics": supported_diag,
        "common_driver_ids": common_drivers, "common_driver_source_stints": [list(x) for x in common_stints],
        "marginal_overlap_ranges": overlap, "exact_cells": cells, "strata_diagnostics": strata_diagnostics,
        "pair_status_counts": {s: pair_counts[s] for s in ("SUPPORTED", "UNSUPPORTED", "UNKNOWN")},
        "warnings": warnings, "precision_adequacy": "UNKNOWN", "effective_sample_size": None,
        "weighting_rule": contract["weighting_rule"], "weights_applied": False,
        "causal_interpretation_permitted": False,
        "snapshot_hashes": sorted({r["source_snapshot_hash"] for r in observations})}
    return decisions, report


def build_comparisons(confirmed, base, recovery, contracts=None):
    indexed = prepared_observations(confirmed, base, recovery)
    sessions = {r["session_id"] for r in confirmed}
    if len(sessions) != 1:
        raise ValueError("This version requires one session")
    contracts = estimands(next(iter(sessions))) if contracts is None else contracts
    if not contracts or len({(c["estimand_id"], c["estimand_version"]) for c in contracts}) != len(contracts):
        raise ValueError("Empty or duplicate estimand contracts")
    decisions, reports = [], []
    for contract in sorted(contracts, key=lambda c: c["estimand_id"]):
        subset = [r for r in indexed.values() if r["recovery_definition"] == contract["recovery_definition"]]
        local, report = evaluate_comparison(subset, contract)
        decisions.extend(local)
        reports.append(report)
    return decisions, reports, sorted(contracts, key=lambda c: c["estimand_id"])


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_verified(directory, manifest_name="manifest.json"):
    directory = Path(directory)
    manifest = json.loads((directory / manifest_name).read_bytes())
    for name, expected in manifest["output_file_sha256"].items():
        if Path(name).name != name or hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Historical artifact checksum mismatch")
    return manifest


def write_artifacts(output, source, base_directory, recovery_directory):
    output, source, base_directory, recovery_directory = map(Path, (output, source, base_directory, recovery_directory))
    if output.exists():
        raise ValueError("Output directory exists; choose a new directory")
    raw = {"completed": (source / "completed_laps.json").read_bytes(), "snapshot": (source / "source_snapshot.json").read_bytes()}
    hashes = {n: hashlib.sha256(v).hexdigest() for n, v in raw.items()}
    base_manifest, recovery_manifest = read_verified(base_directory), read_verified(recovery_directory)
    if base_manifest["input_file_sha256"] != hashes or recovery_manifest["input_file_sha256"] != hashes:
        raise ValueError("Historical artifacts refer to different Task 2 inputs")
    confirmed, snapshot = json.loads(raw["completed"]), json.loads(raw["snapshot"])
    if digest(confirmed) != digest(build_dataset(snapshot)[0]):
        raise ValueError("Completed input differs from frozen Task 2 reconstruction")
    base = json.loads((base_directory / "eligibility.json").read_bytes())
    recovery = json.loads((recovery_directory / "recovery.json").read_bytes())
    decisions, reports, contracts = build_comparisons(confirmed, base, recovery)
    validation = {"policy_version": POLICY_VERSION, "confirmed_count": len(confirmed),
                  "comparison_count": len(reports), "decision_count": len(decisions),
                  "checks": {"unique_decisions": len({(tuple(r["observation_key"]), r["estimand_id"]) for r in decisions}) == len(decisions),
                             "row_accounting": len(decisions) == len(confirmed) * len(contracts),
                             "no_weights_applied": all(r["weight"] is None for r in decisions),
                             "no_causal_claim": all(r["causal_interpretation_permitted"] is False for r in reports)}}
    if not all(validation["checks"].values()):
        raise ValueError("Structural comparison validation failed")
    payloads = {"estimands.json": contracts, "populations.json": decisions, "support.json": reports,
                "policy.json": POLICY, "validation.json": validation}
    data = {n: encoded(v) for n, v in payloads.items()}
    manifest = {"policy_version": POLICY_VERSION, "policy_hash": digest(POLICY),
        "input_file_sha256": hashes,
        "historical_manifest_sha256": {"eligibility": hashlib.sha256((base_directory / "manifest.json").read_bytes()).hexdigest(),
                                       "recovery": hashlib.sha256((recovery_directory / "manifest.json").read_bytes()).hexdigest()},
        "code_sha256": {n: hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                        for n in ("comparison_support.py", "completed_laps.py", "eligibility.py", "recovery.py")},
        "output_file_sha256": {n: hashlib.sha256(v).hexdigest() for n, v in data.items()}}
    data["manifest.json"] = encoded(manifest)
    output.mkdir(parents=True, exist_ok=False)
    for name, content in data.items():
        (output / name).write_bytes(content)
    return validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "eligibility", "recovery", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--compound-case-study", action="store_true", required=True)
    args = parser.parse_args()
    print(json.dumps(write_artifacts(args.output, args.source, args.eligibility, args.recovery), indent=2))


if __name__ == "__main__":
    main()
