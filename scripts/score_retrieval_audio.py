"""Verify frozen Kaggle retrieval arms and score locally against their shared control."""

import argparse
import hashlib
import json
from pathlib import Path

from cuda_gate_report import verify_evidence
from cuda_latency import digest
from diagnose_runs import effective, paired_bootstrap
from paired_main_audio import check_summary
from paired_retrieval_audio import CONTROL, POLICIES, validate_arms
from prepare_cuda_release import runtime_constraints
from prepare_retrieval_audio import qualify

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json


def retention_v11(control, candidate, pair, control_empty, candidate_empty):
    """Use the current v11 P1 rule for P3, not v7's timeout allowance."""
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


def expected_pin(package, arm):
    """Derive the worker's policy identity from the sealed uploaded bytes."""
    if arm != CONTROL and arm not in POLICIES:
        raise ValueError("Unknown retrieval arm")
    pin = dict(package["fewshot"]["runtime_pin"])
    if arm == CONTROL:
        return pin
    files = package["files_sha256"]
    pin.update(
        retrieval="bm25_request_history_v1",
        retrieval_source_sha256=files["scripts/l10_dynamic_fewshot.py"],
        bm25_k1=1.2,
        bm25_b=0.75,
        request_weight=2,
        history_user_turns=2,
    )
    if arm in {"main-quota", "main-anchor"}:
        pin.update(
            v11_policy=POLICIES[arm],
            policy_source_sha256=files["scripts/p11_fewshot_policy.py"],
        )
    if arm == "main-quota":
        pin["calibration_sha256"] = files["configs/retrieval-policy.json"]
    if arm == "main-mmr-quota":
        pin.update(
            v11_policy="mmr_quota",
            mmr_lambda=0.7,
            quota_max_empty=1,
            policy_source_sha256=files["scripts/p11_mmr_quota.py"],
        )
    if arm == "main-bm25-reverse":
        pin.update(
            v11_policy="bm25_reverse",
            render_order="reverse_after_original_priority_truncation",
            policy_source_sha256=files["scripts/p11_reverse_fewshot.py"],
        )
    return pin


def verify_arm(predictions, traces, summary, run, package, best, ids, bank, arm):
    pin = expected_pin(package, arm)
    for trace in traces:
        tagged = "retrieval_arm" in trace or "retrieval_pin" in trace
        interrupted = trace.get("timed_out") or trace.get("execution_error")
        if (tagged or not interrupted) and (
            trace.get("retrieval_arm") != arm or trace.get("retrieval_pin") != pin
        ):
            raise ValueError("Worker retrieval arm or policy differs from upload")
        if arm == "main-bm25-reverse":
            recorded = trace.get("fewshot")
            if not recorded and not interrupted:
                raise ValueError("Reverse trace lacks fewshot evidence")
            for turn in (recorded or {}).get("turns", []):
                if (
                    not {
                        "source_ids",
                        "prompt_tokens",
                        "rendered_source_ids",
                        "rendered_prompt_tokens",
                    }
                    <= turn.keys()
                    or turn.get("rendered_source_ids")
                    != turn.get("source_ids", [])[::-1]
                    or turn.get("rendered_prompt_tokens") != turn.get("prompt_tokens")
                ):
                    raise ValueError("Reverse trace lacks matching rendered evidence")
    return verify_evidence(predictions, traces, summary, run, package, best, ids, bank)


def verify_progress(record, progress):
    stages = record["stages"]
    if len(stages) != 1 or not stages[0].get("arms"):
        raise ValueError("Upload must declare exactly one complete comparison")
    arms = validate_arms(stages[0]["arms"][1:])
    qualify(arms[1:], record["mac_qualification"])
    if record["stages"] != [{"phase": "audio152", "samples": 152, "arms": arms}]:
        raise ValueError("Upload stages differ from qualified arms")
    if (
        progress.get("arms") != arms
        or progress.get("smoke_only") is not False
        or progress.get("shared_model_worker") is not True
        or [(s["arm"], s["samples"]) for s in progress["stages"]]
        != [(arm, 152) for arm in arms]
        or progress.get("runtime") != record["runtime_reference"]
    ):
        raise ValueError("Require complete ordered shared-worker152 stages")
    return arms


def score(results, job, root, manifest):
    record = json.loads((job / "run.json").read_text())
    frozen = json.loads((job / "expected-package.json").read_text())
    package_path = results / "package.json"
    package = json.loads(package_path.read_text())
    if (
        record["platform"] != "kaggle"
        or record["samples"] != 152
        or digest(job / "expected-package.json") != record["frozen_package_sha256"]
        or package.get("template_sha256") != record["frozen_package_sha256"]
        or package["files_sha256"] != record["frozen_source_sha256"]
        or any(
            package[k] != frozen[k]
            for k in ("config", "fewshot", "best_id", "best_commit")
        )
    ):
        raise ValueError("Returned package differs from the frozen Kaggle upload")
    directory = results / "paired-retrieval"
    progress = json.loads((directory / "progress.json").read_text())
    arms = verify_progress(record, progress)
    constraints = runtime_constraints(
        (results / "paired-retrieval-requirements.txt").read_text(),
        record["runtime_reference"],
    )
    best = record["best_snapshot"]
    bank = FewShotBank(best["fewshot_bank"], "outputs/splits.json").pin
    rows = select_rows(root, "train", manifest, "dev-A", 152)
    ids = [r["id"] for r in rows]
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    reports, scores = {}, {}
    model_reference = None
    for arm, stage in zip(arms, progress["stages"], strict=True):
        path = directory / ("audio152-" + arm + ".jsonl")
        predictions = read_jsonl(path)
        traces = read_jsonl(path.with_suffix(".traces.jsonl"))
        run = json.loads(path.with_suffix(".run.json").read_text())
        summary = json.loads(path.with_suffix(".summary.json").read_text())
        if (
            run["config"]["package_sha256"] != digest(package_path)
            or run["dataset_sha256"] != record["input_sha256"]
            or run["manifest_sha256"] != record["bundle_sha256"]
            or run["source_sha256"] != record["frozen_source_sha256"]
            or any(stage[k] != summary[k] for k in ("timeouts", "execution_errors"))
        ):
            raise ValueError("Stage input/source/package or progress changed")
        if model_reference is None:
            model_reference = run["models"]
        elif model_reference != run["models"]:
            raise ValueError("Shared model identity changed between arms")
        check_summary(summary, 152, record["runtime_reference"])
        measured = verify_arm(
            predictions, traces, summary, run, package, best, ids, bank, arm
        )
        if (
            measured["uncertain_tool_calls"]
            or measured["validation"]["unknown_state_hashes"]
        ):
            raise ValueError("Missing actual calls or final-state evidence")
        metrics = evaluate_train(
            rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
        )
        scores[arm] = metrics
        reports[arm] = {
            "samples": 152,
            "score": metrics["score_with_recorded_timeouts"],
            **{
                k: measured[k]
                for k in (
                    "timeouts",
                    "execution_errors",
                    "zero_call_samples",
                    "p50_seconds",
                    "p95_seconds",
                )
            },
            "empty_full_score": sum(
                d["gold_calls"] == 0 and effective(d) == 1 for d in metrics["details"]
            ),
            "false_empty": sum(
                d["gold_calls"] > 0 and d["predicted_calls"] == 0
                for d in metrics["details"]
            ),
            "artifacts_sha256": {
                p.name: digest(p)
                for p in (
                    path,
                    path.with_suffix(".traces.jsonl"),
                    path.with_suffix(".run.json"),
                    path.with_suffix(".summary.json"),
                )
            },
            "provenance_verified": True,
        }
    comparisons = {}
    for arm in arms[1:]:
        pair = paired_bootstrap(scores[CONTROL], scores[arm], repeats=10000, seed=2026)
        comparisons[arm] = {
            "paired": pair,
            "retention": retention_v11(
                reports[CONTROL],
                reports[arm],
                pair,
                reports[CONTROL]["empty_full_score"],
                reports[arm]["empty_full_score"],
            ),
        }
    return {
        "id": record["id"],
        "platform": "kaggle",
        "control_id": CONTROL,
        "control_score": reports[CONTROL]["score"],
        "stages": reports,
        "versus_control": comparisons,
        "best_updated": False,
        "runtime_verified": True,
        "job_sha256": digest(job / "run.json"),
        "package_sha256": digest(package_path),
        "requirements_sha256": hashlib.sha256(constraints.encode()).hexdigest(),
        "limitation": "Kaggle T4 only; no A30 latency inference or automatic promotion.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "job", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("outputs/dev-ab.json"))
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior evaluation reports")
    report = score(args.results, args.job, args.root, args.manifest)
    atomic_json(args.output, report)
    print(json.dumps({k: report[k] for k in ("id", "control_score", "versus_control")}))


if __name__ == "__main__":
    main()
