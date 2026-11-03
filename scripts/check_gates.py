"""Evaluate numeric experiment gates from aggregate paired reports; never promote automatically."""

import argparse
import json
import math
from pathlib import Path

from lifemate.run_io import atomic_json


def paired_runs(report, partition, mode):
    if (
        report.get("partition") != partition
        or len(report.get("runs", [])) != 2
        or "paired" not in report
    ):
        raise ValueError("Gate requires a paired report on the expected partition")
    control, candidate = report["runs"]
    if control.get("mode") != mode or candidate.get("mode") != mode:
        raise ValueError("Cannot compare different or unknown input modes at this gate")
    if (
        control["samples"] != candidate["samples"]
        or candidate["samples"] != report["paired"]["samples"]
    ):
        raise ValueError("Gate sample counts differ")
    if candidate["samples"] != {"dev-A": 152, "dev-B": 80}[partition]:
        raise ValueError(
            "Smoke/historical subsets cannot satisfy a full-partition gate"
        )
    return control, candidate, report["paired"]


def group(run, name):
    return run.get("groups", {}).get(
        name, {"samples": 0, "score": 0, "full_score_samples": 0}
    )


def legacy_latency_ok(run):
    return (
        run["samples"] > 0
        and run["timeouts"] / run["samples"] <= 0.02
        and run.get("p95_seconds") is not None
        and run["p95_seconds"] <= 25
    )


def legacy_assess(report, gate, noop_score=None, gold_score=None, confirmation=None):
    mode = "live-audio" if gate == "G2" else "gold-transcript-train-diagnostic"
    old, new, pair = paired_runs(report, "dev-A", mode)
    delta = pair["delta_points"]
    lower = pair["ci95"][0]
    if gate == "iteration":
        # Interpret the empty/timeout/latency guards as applying to BOTH arms of
        # (positive significant gain OR >=2 point gain), not only the latter.
        checks = {
            "gain": (delta > 0 and lower > 0) or delta >= 2,
            "empty_regression_at_most_two": group(old, "empty")["full_score_samples"]
            - group(new, "empty")["full_score_samples"]
            <= 2,
            "timeouts_not_increased": new["timeouts"] <= old["timeouts"],
            "p95_at_most_25_seconds": new.get("p95_seconds") is not None
            and new["p95_seconds"] <= 25,
        }
    elif gate in {"G1-pre", "G1"}:
        if noop_score is None or noop_score < 0:
            raise ValueError("G1 needs a measured do-nothing score")
        checks = {
            "gain_at_least_ten": delta >= 10,
            "paired_ci_lower_positive": lower > 0,
            "has_write_improved": group(new, "has_write")["score"]
            > group(old, "has_write")["score"],
            "at_least_twice_noop": new["score"] >= 2 * noop_score,
            "dev_a_latency": legacy_latency_ok(new),
        }
        if gate == "G1":
            if confirmation is None:
                checks["dev_b_confirmation"] = False
            else:
                _, b, bp = paired_runs(confirmation, "dev-B", mode)
                checks["dev_b_confirmation"] = bp["delta_points"] >= 5
                checks["dev_b_latency"] = legacy_latency_ok(b)
    elif gate == "G2":
        if gold_score is None or gold_score <= 0:
            raise ValueError(
                "G2 needs a positive measured gold score for the same candidate"
            )
        checks = {
            "audio_gain": delta > 0,
            "paired_ci_lower_positive": lower > 0,
            "audio_retains_at_least_sixty_percent_gold": new["score"]
            >= 0.6 * gold_score,
            "audio_latency": legacy_latency_ok(new),
        }
    else:
        raise ValueError("Unsupported gate")
    return {
        "gate": gate,
        "passed": all(checks.values()),
        "checks": checks,
        "delta_points": delta,
        "ci95": pair["ci95"],
        "candidate_score": new["score"],
        "note": "Numeric evidence only; does not mutate state or spend held-out budget. G1-pre is eligibility to request a dev-B confirmation, not a G1 pass.",
    }


def latency_ok(control, candidate):
    """v3 relative guard; M3 absolute latency is reported, not a veto."""
    p95s = [run.get("p95_seconds") for run in (control, candidate)]
    return (
        control["samples"] == candidate["samples"] > 0
        and 0 <= candidate["timeouts"] <= control["timeouts"] <= control["samples"]
        and all(
            isinstance(p, (float, int)) and math.isfinite(p) and p >= 0 for p in p95s
        )
        and p95s[1] <= p95s[0] + 1.0
    )


def cuda_latency_ok(run):
    """Absolute G5 latency requires measured CUDA evidence, never M3 inference."""
    return (
        run.get("backend") == "transformers"
        and run.get("device") == "cuda"
        and bool(run.get("gpu_name"))
        and run.get("watchdog_seconds") == 30
        and legacy_latency_ok(run)
    )


def assess(report, gate, noop_score=None, gold_score=None, confirmation=None):
    mode = "live-audio" if gate == "G2" else "gold-transcript-train-diagnostic"
    old, new, pair = paired_runs(report, "dev-A", mode)
    result = legacy_assess(
        report,
        "iteration" if gate == "latency" else gate,
        noop_score,
        gold_score,
        confirmation,
    )
    checks = result["checks"]
    if gate in {"iteration", "latency"}:
        del checks["p95_at_most_25_seconds"]
        checks["relative_latency"] = latency_ok(old, new)
        if gate == "latency":
            checks["gain"] = checks["gain"] or (
                pair["ci95"][0] > -1.0
                and (
                    old["timeouts"] - new["timeouts"] >= 3
                    or (
                        old.get("p95_seconds") is not None
                        and new.get("p95_seconds") is not None
                        and old["p95_seconds"] - new["p95_seconds"] >= 2
                    )
                )
            )
    elif gate in {"G1-pre", "G1"}:
        checks["dev_a_latency"] = latency_ok(old, new)
        if gate == "G1" and confirmation is not None:
            a, b, _ = paired_runs(confirmation, "dev-B", mode)
            checks["dev_b_latency"] = latency_ok(a, b)
    elif gate == "G2":
        checks["audio_latency"] = latency_ok(old, new)
    result.update(
        gate=gate,
        passed=all(checks.values()),
        rule_version="v3",
        groups={
            name: {"control": group(old, name), "candidate": group(new, name)}
            for name in ("empty", "has_write", "ask_plus_action", "dev-A-rare")
        },
        absolute_latency_observation={
            "control": legacy_latency_ok(old),
            "candidate": legacy_latency_ok(new),
            "cuda_g5_verified": False,
        },
        note="Numeric evidence only; no state mutation or held-out use. G1-pre is eligibility for dev-B, not a G1 pass. Absolute CUDA latency remains mandatory at G5.",
    )
    return result


v3_assess = assess
v3_latency_ok = latency_ok


def v4_score_checks(control, candidate, pair):
    """Score-first development rule; M3 P95 is an observation, not a veto."""
    return {
        "gain": (pair["delta_points"] > 0 and pair["ci95"][0] > 0)
        or pair["delta_points"] >= 2,
        "empty_regression_at_most_two": group(control, "empty")["full_score_samples"]
        - group(candidate, "empty")["full_score_samples"]
        <= 2,
        "timeouts_increase_at_most_three": 0
        <= candidate["timeouts"]
        <= min(control["timeouts"] + 3, candidate["samples"])
        and 0 <= control["timeouts"] <= control["samples"],
    }


def v4_assess(report, gate, noop_score=None, gold_score=None, confirmation=None):
    mode = "live-audio" if gate == "G2" else "gold-transcript-train-diagnostic"
    control, candidate, pair = paired_runs(report, "dev-A", mode)
    checks = v4_score_checks(control, candidate, pair)
    if gate == "latency":
        p95 = [run.get("p95_seconds") for run in (control, candidate)]
        measured_p95 = all(
            isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
            for value in p95
        )
        checks["gain"] = pair["ci95"][0] > -1.0 and (
            control["timeouts"] - candidate["timeouts"] >= 3
            or (measured_p95 and p95[0] - p95[1] >= 2.0)
        )
    elif gate in {"G1-pre", "G1"}:
        old_checks = legacy_assess(report, "G1-pre", noop_score)["checks"]
        checks.update({k: v for k, v in old_checks.items() if k != "dev_a_latency"})
        if gate == "G1":
            checks["dev_b_confirmation"] = False
            if confirmation is not None:
                a, b, bp = paired_runs(confirmation, "dev-B", mode)
                checks["dev_b_confirmation"] = bp["delta_points"] >= 5
                checks["dev_b_timeouts_increase_at_most_three"] = (
                    0 <= b["timeouts"] <= min(a["timeouts"] + 3, b["samples"])
                    and 0 <= a["timeouts"] <= a["samples"]
                )
    elif gate == "G2":
        if gold_score is None or not math.isfinite(gold_score) or gold_score <= 0:
            raise ValueError(
                "G2 needs a positive measured gold score for this candidate"
            )
    elif gate != "iteration":
        raise ValueError("Unsupported gate")
    result = {
        "gate": gate,
        "rule_version": "v4",
        "passed": all(checks.values()),
        "checks": checks,
        "delta_points": pair["delta_points"],
        "ci95": pair["ci95"],
        "candidate_score": candidate["score"],
        "m3_timing_observation": {
            role: {key: run.get(key) for key in ("timeouts", "p95_seconds")}
            for role, run in (("control", control), ("candidate", candidate))
        },
        "groups": {
            name: {"control": group(control, name), "candidate": group(candidate, name)}
            for name in ("empty", "has_write", "ask_plus_action", "dev-A-rare")
        },
        "cuda_verified": False,
        "note": "Existing numeric evidence only; no model run or held-out charge. CUDA thresholds still require measurement at T9.",
    }
    if gate == "G2":
        result["audio_gold_ratio"] = candidate["score"] / gold_score
        result["asr_bottleneck_warning"] = result["audio_gold_ratio"] < 0.6
    return result


def v5_assess(
    report, gate, noop_score=None, gold_score=None, confirmation=None, gold_report=None
):
    """Audio-first Mac selection against the current best, never the baseline.

    A controller's gold filter is eligibility only. Its relaxed audio threshold
    requires a v4 gold pass with a strictly positive paired lower bound.
    """
    if gate not in {"iteration", "latency", "G2", "controller"}:
        raise ValueError("Unsupported v5 gate")
    control, candidate, pair = paired_runs(report, "dev-A", "live-audio")
    checks = v4_score_checks(control, candidate, pair)
    gold_result = None
    if gate == "controller":
        if gold_report is None:
            raise ValueError("Controller confirmation requires its paired gold filter")
        gold_result = v4_assess(gold_report, "iteration")
        checks["gold_filter_passed"] = gold_result["passed"]
        checks["gain"] = checks["gain"] or (
            gold_result["passed"]
            and gold_result["ci95"][0] > 0
            and pair["delta_points"] >= -1.0
        )
    if gate == "latency":
        p95 = [run.get("p95_seconds") for run in (control, candidate)]
        measured = all(
            isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
            for value in p95
        )
        checks["gain"] = pair["ci95"][0] > -1.0 and (
            control["timeouts"] - candidate["timeouts"] >= 3
            or (measured and p95[0] - p95[1] >= 2.0)
        )
    return {
        "gate": gate,
        "rule_version": "v5",
        "passed": all(checks.values()),
        "checks": checks,
        "delta_points": pair["delta_points"],
        "ci95": pair["ci95"],
        "candidate_score": candidate["score"],
        "gold_filter": gold_result,
        "m3_timing_observation": {
            role: {key: run.get(key) for key in ("timeouts", "p95_seconds")}
            for role, run in (("control", control), ("candidate", candidate))
        },
        "cuda_verified": False,
        "note": "Control must be the current audio best on identical IDs. Gold filtering is not audio quality evidence. CUDA selection belongs to session 1.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", required=True)
    p.add_argument(
        "--gate",
        choices=["iteration", "latency", "G1-pre", "G1", "G2", "controller"],
        required=True,
    )
    p.add_argument("--legacy", action="store_true", help="Reproduce v2.1 decisions")
    p.add_argument("--rule-version", choices=["v3", "v4", "v5"], default="v5")
    p.add_argument("--noop-score", type=float)
    p.add_argument("--gold-score", type=float)
    p.add_argument("--confirmation")
    p.add_argument("--gold-report", help="Paired gold filter for a v5 controller")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if Path(args.output).exists():
        raise ValueError("Gate report exists; choose a new filename")
    assess_gate = (
        legacy_assess
        if args.legacy
        else {"v3": v3_assess, "v4": v4_assess, "v5": v5_assess}[args.rule_version]
    )
    extra = {}
    if args.gold_report:
        if args.legacy or args.rule_version != "v5":
            p.error("--gold-report is only available under v5")
        extra["gold_report"] = json.loads(Path(args.gold_report).read_text())
    result = assess_gate(
        json.loads(Path(args.report).read_text()),
        args.gate,
        args.noop_score,
        args.gold_score,
        json.loads(Path(args.confirmation).read_text()) if args.confirmation else None,
        **extra,
    )
    atomic_json(args.output, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
