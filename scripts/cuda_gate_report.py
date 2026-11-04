"""Score returned dev-A CUDA runs locally; never load a model or inspect public data."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from cuda_asr_handoff import verify_asr_evidence
from cuda_audio import summarize_audio
from cuda_latency import digest
from diagnose_runs import effective, paired_bootstrap
from prepare_cuda_release import runtime_constraints
from prepare_kaggle_v5_audio import apply_best_snapshot
from submission_entrypoint import runtime_config, validate_predictions

from lifemate.data import (
    load_runtime,
    read_jsonl,
    select_rows,
    tools_from_catalog,
)
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank


def verify_evidence(
    predictions,
    traces,
    summary,
    run,
    package,
    best,
    ids,
    bank_pin,
    cuda_overrides=None,
    *,
    soft_deadline_seconds=None,
):
    """Require recorded CUDA evidence and exact paired IDs, including every timeout."""
    if len(ids) not in {2, 20, 152} or len(set(ids)) != len(ids):
        raise ValueError("Only smoke2, smoke20 or complete152 dev-A can be reported")
    validation = validate_predictions(predictions, traces, ids)
    expected = apply_best_snapshot(package, best, bank_pin, cuda_overrides)
    if soft_deadline_seconds is not None:
        expected["config"] = runtime_config(
            {**expected["config"], "soft_deadline_seconds": soft_deadline_seconds}
        )
    if package.get("cuda_runtime_overrides", {}) != (cuda_overrides or {}):
        raise ValueError("CUDA runtime override differs from the frozen deployment")
    if any(package.get(k) != expected[k] for k in ("best_id", "best_commit", "config")):
        raise ValueError("CUDA configuration differs from the frozen BEST")
    if set(best["llm"]) - {"model_key", "precision", "adapter"} or best["llm"].get(
        "adapter"
    ):
        raise ValueError("Fine-tuned BEST requires an explicit merged-checkpoint audit")
    selection_hash = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    if (
        run.get("mode") != "live-audio"
        or run.get("status") != "complete"
        or run.get("samples") != len(ids)
        or run.get("selection_sha256") != selection_hash
        or run.get("transcripts_sha256") is not None
        or run["config"].get("split") != "train"
        or run["config"].get("controller") != expected["config"]
        or run.get("source_sha256") != package["files_sha256"]
    ):
        raise ValueError("Incomplete or mismatched run provenance")
    device = run["config"]["device"]
    if not device.get("gpu_name") or device.get("dtype") not in {"float16", "bfloat16"}:
        raise ValueError("A measured CUDA GPU and dtype are required")
    for key in ("gpu_name", "dtype", "torch_version", "cuda_version", "packages"):
        if summary.get(key) != device.get(key):
            raise ValueError("Summary differs from recorded CUDA runtime")
    counts = []
    for role, key in (("llm", "model"), ("asr", "asr")):
        model = run["models"][role]
        for pin in ("repo_id", "revision"):
            if model["manifest"][pin] != package[key][pin]:
                raise ValueError("Checkpoint differs from the pinned package")
        counts.append(model["tensor_elements_conservative"])
    verify_asr_evidence(best, package, run["models"]["asr"])
    if (
        any(type(n) is not int or n <= 0 for n in counts)
        or counts[0] >= 5e9
        or sum(counts) >= 6e9
    ):
        raise ValueError("Conservative tensor budget exceeded")
    if summary.get("conservative_tensor_total") != sum(counts):
        raise ValueError("Reported tensor total differs from checkpoint audit")
    measured = summarize_audio(predictions, traces, ids)
    for key in (
        "samples",
        "timeouts",
        "execution_errors",
        "p50_seconds",
        "p95_seconds",
        "watchdog_seconds",
        "uncertain_tool_calls",
        "cuda_peak_observed_gib",
    ):
        if summary.get(key) != measured[key]:
            raise ValueError("Summary differs from per-sample CUDA measurements")
    pairs = measured["observed_parameter_pairs"]
    if (
        measured["watchdog_seconds"] != 30
        or not pairs
        or any(a <= 0 or b <= 0 or a >= 5e9 or a + b >= 6e9 for a, b in pairs)
        or measured["cuda_peak_observed_gib"] is None
        or not math.isfinite(measured["cuda_peak_observed_gib"])
        or measured["cuda_peak_observed_gib"] <= 0
    ):
        raise ValueError(
            "Missing hard watchdog, real tensor count or CUDA memory evidence"
        )
    measured.update(
        gpu=device["gpu_name"],
        dtype=device["dtype"],
        validation=validation,
        zero_call_samples=sum(not p["tool_calls"] for p in predictions),
        conservative_tensor_total=sum(counts),
    )
    return measured


def decide_gate(measured, cuda_score, reference=None):
    """Only verified, matching Kaggle evidence can authorize a deployment."""
    scores = [cuda_score]
    if reference is not None:
        if (
            not isinstance(reference, dict)
            or reference.get("platform") != "kaggle"
            or reference.get("provenance_verified") is not True
            or reference.get("samples") != 152
        ):
            raise ValueError("Require a verified full152 Kaggle reference")
        scores.append(reference["cuda_score_with_recorded_timeouts"])
    if any(not math.isfinite(x) or not 0 <= x <= 100 for x in scores):
        raise ValueError("Scores must be finite percentages")
    reasons = []
    if measured["samples"] != 152:
        reasons.append("requires-152-dev-A-audio")
    if measured["timeouts"] > 3:
        reasons.append("timeouts-over-3")
    if reference is None:
        reasons.append("requires-matching-Kaggle152-reference")
    elif cuda_score < scores[1] - 1:
        reasons.append("audio-score-below-kaggle-minus-1")
    if measured["execution_errors"]:
        reasons.append("execution-errors")
    if (
        measured["uncertain_tool_calls"]
        or measured["validation"]["unknown_state_hashes"]
    ):
        reasons.append("unresolved-actual-calls-or-state")
    return {
        "passed": not reasons,
        "reasons": reasons,
        "cuda_proxy_score": cuda_score,
        "policy": "kaggle-only-v7",
        "reference_platform": "kaggle" if reference is not None else None,
        "reference_id": reference["id"] if reference is not None else None,
        "reference_run_fingerprint": (
            reference["gate_run_fingerprint"] if reference is not None else None
        ),
        "paired_kaggle_proxy_score": scores[1] if reference is not None else None,
        "delta_points": cuda_score - scores[1] if reference is not None else None,
        "official_score_claim": False,
    }


def verify_reference(candidate, reference):
    """Pair independently verified candidates with A's same-environment control."""
    for evidence in (candidate, reference):
        if (
            evidence.get("platform") != "kaggle"
            or evidence.get("samples") != 152
            or evidence.get("provenance_verified") is not True
        ):
            raise ValueError("Comparison requires verified complete Kaggle152 runs")
        for key in ("best_sha256", "configuration", "package_sha256"):
            if not evidence.get(key):
                raise ValueError(f"Kaggle evidence lacks frozen provenance: {key}")
        runtime = evidence.get("runtime", {})
        if (
            runtime.get("gpu_name") != "Tesla T4"
            or runtime.get("dtype") not in {"float16", "bfloat16"}
            or not all(
                runtime.get(key)
                for key in ("torch_version", "cuda_version", "packages")
            )
        ):
            raise ValueError("Require a measured Tesla T4, dtype and runtime versions")
    for key in ("selection_sha256", "input_sha256", "runtime", "requirements_sha256"):
        if not candidate.get(key) or candidate[key] != reference.get(key):
            raise ValueError(f"Kaggle reference differs or lacks evidence: {key}")
    # Model, controller and package changes are the subject of the quality gate.
    # Each run has already been checked against its own frozen BEST and source.
    return {
        "policy": "kaggle-control-v7.1",
        "changed_fields": [
            key
            for key in (
                "best_sha256",
                "configuration",
                "cuda_runtime_overrides",
                "package_sha256",
            )
            if candidate.get(key) != reference.get(key)
        ],
        "identical_candidate_claim": False,
    }


def latency_report(candidate, reference, metrics, reference_metrics):
    """Report paired latency evidence; only A may promote an agent configuration."""
    verify_reference(candidate, reference)
    for evidence, scores in ((candidate, metrics), (reference, reference_metrics)):
        details = scores["details"]
        if len(details) != 152 or len({d["id"] for d in details}) != 152:
            raise ValueError("Latency comparison requires exactly 152 unique scores")
        ids_hash = hashlib.sha256(
            "\n".join(d["id"] for d in details).encode()
        ).hexdigest()
        if ids_hash != evidence["selection_sha256"]:
            raise ValueError("Latency scores differ from verified run IDs")
        if not math.isclose(
            100 * sum(effective(d) for d in details) / 152,
            evidence["cuda_score_with_recorded_timeouts"],
            abs_tol=1e-9,
        ):
            raise ValueError("Latency scores differ from the verified aggregate")
    pair = paired_bootstrap(reference_metrics, metrics)
    empty = [
        sum(d["gold_calls"] == 0 and effective(d) == 1 for d in scores["details"])
        for scores in (reference_metrics, metrics)
    ]
    p95 = [e.get("p95_seconds") for e in (reference, candidate)]
    valid_p95 = all(
        isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
        for value in p95
    )
    timeout_gain = reference["timeouts"] - candidate["timeouts"]
    checks = {
        "same_models": bool(candidate.get("models_sha256"))
        and candidate["models_sha256"] == reference.get("models_sha256"),
        "ci95_lower_above_minus_one": pair["ci95"][0] > -1.0,
        "timeout_or_p95_gain": timeout_gain >= 3
        or (valid_p95 and p95[0] - p95[1] >= 2.0),
        "empty_regression_at_most_two": empty[0] - empty[1] <= 2,
        "timeouts_increase_at_most_three": 0
        <= candidate["timeouts"]
        <= min(reference["timeouts"] + 3, 152)
        and 0 <= reference["timeouts"] <= 152,
        "no_execution_errors": candidate["execution_errors"] == 0,
    }
    if candidate.get("configuration", {}).get("soft_deadline_seconds", 0):
        # User's A30 policy: a soft deadline is a safety net. Even a small mean
        # score loss inside the older latency tolerance cannot justify keeping it.
        checks["soft_deadline_no_score_regression"] = pair["delta_points"] >= 0
    return {
        "policy": "kaggle-latency-v7.1",
        "passed": all(checks.values()),
        "checks": checks,
        "paired": pair,
        "timeout_reduction": timeout_gain,
        "p95_reduction_seconds": p95[0] - p95[1] if valid_p95 else None,
        "empty_full_score_samples": {"control": empty[0], "candidate": empty[1]},
        "best_updated": False,
        "note": "Latency proposal only; A decides agent configuration retention. Public still requires the separate CUDA gate.",
    }


def frozen_soft_deadline(deployment_run, record, package):
    """Authorize the deadline only from the hash pinned before the upload."""
    if "soft_deadline_seconds" not in package["config"]:
        return None
    frozen = Path(deployment_run).parent / "expected-package.json"
    if not frozen.is_file() or digest(frozen) != record["frozen_package_sha256"]:
        raise ValueError("Soft deadline requires the original frozen package")
    config = json.loads(frozen.read_text())["config"]
    if config != package["config"]:
        raise ValueError("Returned configuration differs from the frozen upload")
    return config["soft_deadline_seconds"]


def measured_report(results, arm, root, manifest, deployment_run):
    record = json.loads(Path(deployment_run).read_text())
    if record.get("platform") != "kaggle":
        raise ValueError("New deployment evidence must come from Kaggle")
    best = record["best_snapshot"]
    results = Path(results)
    prediction_path = results / (arm + ".jsonl")
    predictions = read_jsonl(prediction_path)
    traces = read_jsonl(prediction_path.with_suffix(".traces.jsonl"))
    run = json.loads(prediction_path.with_suffix(".run.json").read_text())
    summary = json.loads(prediction_path.with_suffix(".summary.json").read_text())
    package = json.loads((results / "package.json").read_text())
    if digest(results / "package.json") != run["config"]["package_sha256"]:
        raise ValueError("Returned package hash differs from run provenance")
    if (
        len(predictions) != record["samples"]
        or package.get("template_sha256") != record["frozen_package_sha256"]
        or run["dataset_sha256"] != record["input_sha256"]
        or run["manifest_sha256"] != record["bundle_sha256"]
        or any(
            run["source_sha256"].get(k) != v
            for k, v in record["frozen_source_sha256"].items()
        )
    ):
        raise ValueError("Returned source/input differs from the frozen upload")
    rows = select_rows(root, "train", manifest, "dev-A", len(predictions))
    ids = [r["id"] for r in rows]
    bank_pin = FewShotBank(best["fewshot_bank"], "outputs/splits.json").pin
    measured = verify_evidence(
        predictions,
        traces,
        summary,
        run,
        package,
        best,
        ids,
        bank_pin,
        record.get("cuda_runtime_overrides"),
        soft_deadline_seconds=frozen_soft_deadline(deployment_run, record, package),
    )
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    cuda = evaluate_train(
        rows, predictions, catalog, runtime, root, {r["id"]: r for r in traces}
    )
    constraints = runtime_constraints(
        (results / (arm + "-requirements.txt")).read_text(), run["config"]["device"]
    )
    result = {
        "id": record["id"],
        "platform": "kaggle",
        "best_id": best["id"],
        "best_sha256": hashlib.sha256(
            json.dumps(best, sort_keys=True).encode()
        ).hexdigest(),
        "configuration": package["config"],
        "cuda_runtime_overrides": record.get("cuda_runtime_overrides", {}),
        "comparison_scope": "Kaggle only; Mac results remain historical and are not read.",
        "selection_sha256": run["selection_sha256"],
        "input_sha256": run["dataset_sha256"],
        "requirements_sha256": hashlib.sha256(constraints.encode()).hexdigest(),
        "package_sha256": run["config"]["package_sha256"],
        "gate_run_fingerprint": hashlib.sha256(
            json.dumps(run, sort_keys=True).encode()
        ).hexdigest(),
        "template_sha256": package.get("template_sha256"),
        "runtime": run["config"]["device"],
        "source_commit": record["source_commit"],
        "models_sha256": hashlib.sha256(
            json.dumps(run["models"], sort_keys=True).encode()
        ).hexdigest(),
        "results": str(results),
        **{
            k: measured[k]
            for k in (
                "gpu",
                "dtype",
                "samples",
                "timeouts",
                "execution_errors",
                "p50_seconds",
                "p95_seconds",
                "zero_call_samples",
                "cuda_peak_observed_gib",
                "conservative_tensor_total",
                "observed_parameter_pairs",
                "watchdog_seconds",
            )
        },
        "cuda_score_with_recorded_timeouts": cuda["score_with_recorded_timeouts"],
        "operational_smoke_passed": len(ids) in {2, 20}
        and measured["timeouts"] <= (1 if len(ids) == 20 else 0)
        and measured["execution_errors"] == 0
        and measured["zero_call_samples"] < len(ids)
        and not measured["uncertain_tool_calls"]
        and not measured["validation"]["unknown_state_hashes"],
        "provenance_verified": True,
    }
    # Keep per-sample scores in memory for pairing, never in the aggregate report.
    measured["metrics"] = cuda
    return result, measured


def report(
    results,
    arm,
    root,
    manifest,
    deployment_run,
    reference_results=None,
    reference_deployment_run=None,
):
    result, measured = measured_report(results, arm, root, manifest, deployment_run)
    reference = None
    if (reference_results is None) != (reference_deployment_run is None):
        raise ValueError("Supply both reference results and deployment provenance")
    if reference_results is not None:
        reference, reference_measured = measured_report(
            reference_results, arm, root, manifest, reference_deployment_run
        )
        result["reference_comparison"] = verify_reference(result, reference)
        result["latency"] = latency_report(
            result, reference, measured["metrics"], reference_measured["metrics"]
        )
    result["gate"] = decide_gate(
        measured, result["cuda_score_with_recorded_timeouts"], reference
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--deployment-run", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("outputs/dev-ab.json"))
    parser.add_argument("--arm", default="b1-fla")
    parser.add_argument("--reference-results", type=Path)
    parser.add_argument("--reference-deployment-run", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            report(
                args.results,
                args.arm,
                args.root,
                args.manifest,
                args.deployment_run,
                args.reference_results,
                args.reference_deployment_run,
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
