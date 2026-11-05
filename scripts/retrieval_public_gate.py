"""Bind public inference to one retained, complete v11 Kaggle retrieval arm."""

import hashlib
import json
import math
from pathlib import Path

POLICY = "kaggle-retrieval-v11"
ARMS = {
    "main-bm25",
    "main-quota",
    "main-anchor",
    "main-mmr-quota",
    "main-bm25-reverse",
}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def retention_v11(control, candidate, pair, control_empty, candidate_empty):
    checks = {
        "gain_at_least_two": pair["delta_points"] >= 2,
        "empty_regression_at_most_two": control_empty - candidate_empty <= 2,
        "timeouts_do_not_increase": candidate["timeouts"] <= control["timeouts"],
        "no_execution_errors": candidate["execution_errors"] == 0,
    }
    return {
        "policy": "codex-v11-P.md:P1/P3",
        "checks": checks,
        "passed": all(checks.values()),
        "best_updated": False,
    }


def require_retrieval_reference(run, report):
    """Recompute retention and reject substituted, partial or unmeasured runs."""
    proof = report.get("retrieval", {})
    gate = report.get("gate", {})
    control, candidate = proof.get("control", {}), proof.get("candidate", {})
    pair = proof.get("paired", {})
    for stage in (control, candidate):
        score = stage.get("score")
        if (
            stage.get("samples") != 152
            or stage.get("provenance_verified") is not True
            or type(score) not in (int, float)
            or not math.isfinite(score)
            or not 0 <= score <= 100
            or any(
                type(stage.get(key)) is not int or not 0 <= stage[key] <= 152
                for key in ("timeouts", "execution_errors", "empty_full_score")
            )
            or stage["execution_errors"] != 0
        ):
            raise ValueError("Retrieval reference needs two complete verified stages")
    delta = pair.get("delta_points")
    if (
        pair.get("samples") != 152
        or type(delta) not in (int, float)
        or not math.isfinite(delta)
        or abs(candidate["score"] - control["score"] - delta) > 1e-8
    ):
        raise ValueError("Retrieval paired gain differs from measured stages")
    retained = retention_v11(
        control,
        candidate,
        pair,
        control["empty_full_score"],
        candidate["empty_full_score"],
    )
    if (
        not retained["passed"]
        or proof.get("retention") != retained
        or proof.get("arm") not in ARMS
        or not proof.get("pin")
        or report.get("provenance_verified") is not True
        or report.get("samples") != 152
        or report.get("watchdog_seconds") != 30
        or report.get("execution_errors") != 0
        or gate.get("policy") != POLICY
        or gate.get("passed") is not True
        or gate.get("reasons") != []
        or gate.get("reference_platform") != "kaggle"
        or gate.get("reference_run_fingerprint") != proof.get("control_run_fingerprint")
        or not proof.get("control_run_fingerprint")
        or report.get("gate_run_fingerprint") != fingerprint(run)
        or run.get("status") != "complete"
        or run.get("samples") != 152
        or run.get("mode") != "live-audio"
        or run.get("transcripts_sha256") is not None
        or run.get("config", {}).get("split") != "train"
        or report.get("package_sha256") != run["config"].get("package_sha256")
        or report.get("configuration") != run["config"].get("controller")
        or report.get("runtime") != run["config"].get("device")
    ):
        raise ValueError("Public inference requires this exact retained retrieval arm")


def public_reference(record, package, arm, run, control_run, stages, pair, pin):
    """Called only after score_retrieval_audio verifies all returned evidence."""
    control, candidate = stages["main-e5"], stages[arm]
    retained = retention_v11(
        control,
        candidate,
        pair,
        control["empty_full_score"],
        candidate["empty_full_score"],
    )
    report = {
        "id": record["id"],
        "samples": 152,
        "provenance_verified": True,
        "watchdog_seconds": 30,
        "execution_errors": candidate["execution_errors"],
        "package_sha256": run["config"]["package_sha256"],
        "template_sha256": package["template_sha256"],
        "configuration": run["config"]["controller"],
        "runtime": run["config"]["device"],
        "gate_run_fingerprint": fingerprint(run),
        "gate": {
            "policy": POLICY,
            "passed": retained["passed"],
            "reasons": [k for k, passed in retained["checks"].items() if not passed],
            "reference_platform": "kaggle",
            "reference_run_fingerprint": fingerprint(control_run),
        },
        "retrieval": {
            "arm": arm,
            "pin": pin,
            "control": control,
            "candidate": candidate,
            "paired": pair,
            "retention": retained,
            "control_run_fingerprint": fingerprint(control_run),
        },
        "limitation": "Kaggle T4 comparison only; does not establish A30 latency.",
    }
    require_retrieval_reference(run, report)
    return report


def load_retrieval_reference(job, score_path, arm):
    """Bind a retained report to terminal job and both immutable result sets."""
    job = Path(job)
    record = json.loads((job / "run.json").read_text())
    scored = json.loads(Path(score_path).read_text())
    report = scored.get("public_references", {}).get(arm)
    if (
        arm not in ARMS
        or record.get("status") != "COMPLETE"
        or not report
        or scored.get("id") != record["id"]
        or report.get("id") != record["id"]
        or scored.get("platform") != "kaggle"
        or scored.get("runtime_verified") is not True
        or scored.get("job_sha256")
        != hashlib.sha256((job / "run.json").read_bytes()).hexdigest()
        or report.get("retrieval", {}).get("arm") != arm
        or scored.get("package_sha256") != report.get("package_sha256")
    ):
        raise ValueError("Selected retrieval arm has no verified terminal reference")
    directory = job / "results/paired-retrieval"
    runs = {}
    for selected, stage in (
        ("main-e5", report["retrieval"]["control"]),
        (arm, report["retrieval"]["candidate"]),
    ):
        expected = {
            f"audio152-{selected}{suffix}"
            for suffix in (".jsonl", ".traces.jsonl", ".run.json", ".summary.json")
        }
        hashes = stage.get("artifacts_sha256", {})
        if set(hashes) != expected or any(
            hashlib.sha256((directory / name).read_bytes()).hexdigest() != value
            for name, value in hashes.items()
        ):
            raise ValueError("Measured retrieval artifacts changed after scoring")
        runs[selected] = json.loads(
            (directory / f"audio152-{selected}.run.json").read_text()
        )
    if fingerprint(runs["main-e5"]) != report["retrieval"]["control_run_fingerprint"]:
        raise ValueError("Retrieval reference control differs from measured run")
    require_retrieval_reference(runs[arm], report)
    return runs[arm], report


def select_retrieval_snapshot(deployment, current_best, report):
    """Require an explicit BEST promotion of the measured arm and unchanged core."""
    selected = current_best.get("retrieval", {})
    if (
        selected.get("arm") != report["retrieval"]["arm"]
        or selected.get("reference_job") != deployment["id"]
        or selected.get("gate_run_fingerprint") != report["gate_run_fingerprint"]
        or any(
            current_best.get(key) != deployment["best_snapshot"].get(key)
            for key in (
                "controller",
                "flags",
                "llm",
                "asr",
                "inference",
                "fewshot_bank",
            )
        )
    ):
        raise ValueError(
            "BEST must retain this exact retrieval arm on the measured core"
        )
    return current_best


def require_retrieval_backend(backend, report):
    if (
        backend.get("entrypoint") != "scripts/retrieval_submission_entrypoint.py"
        or backend.get("retrieval_arm") != report["retrieval"]["arm"]
        or backend.get("gate_run_fingerprint") != report["gate_run_fingerprint"]
    ):
        raise ValueError("Public backend must run the retained retrieval arm")


def require_retrieval_traces(traces, report, expected_samples):
    proof = report["retrieval"]
    if (
        len(traces) != expected_samples
        or len({t["id"] for t in traces}) != expected_samples
    ):
        raise ValueError("Incomplete retrieval traces")
    for trace in traces:
        tagged = "retrieval_arm" in trace or "retrieval_pin" in trace
        interrupted = trace.get("timed_out") or trace.get("execution_error")
        if (tagged or not interrupted) and (
            trace.get("retrieval_arm") != proof["arm"]
            or trace.get("retrieval_pin") != proof["pin"]
        ):
            raise ValueError("Public trace differs from the retained retrieval policy")
