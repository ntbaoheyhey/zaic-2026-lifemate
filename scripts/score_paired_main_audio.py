"""Verify and score the two preregistered main audio arms against Kaggle control."""

import argparse
import copy
import hashlib
import json
from pathlib import Path

from cuda_gate_report import measured_report, verify_evidence
from cuda_latency import digest
from diagnose_runs import effective, paired_bootstrap
from paired_main_audio import ARMS, check_summary
from prepare_cuda_release import runtime_constraints

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json


def verify_arm(predictions, traces, summary, run, package, best, ids, bank, arm):
    """Validate the declared ablation, then reuse the sealed-control verifier."""
    budget = ARMS[arm]
    expected = {**package["config"], "fewshot_token_budget": budget}
    if run["config"]["controller"] != expected:
        raise ValueError("Only the preregistered few-shot budget may differ")
    for trace in traces:
        # A hard kill preserves partial actual calls before __call__ returns.
        if (
            not trace.get("timed_out")
            and not trace.get("execution_error")
            and trace.get("pair_fewshot_token_budget") != budget
        ):
            raise ValueError("Worker trace disagrees with the declared arm")
    sealed = copy.deepcopy(run)
    sealed["config"]["controller"] = copy.deepcopy(package["config"])
    return verify_evidence(
        predictions, traces, summary, sealed, package, best, ids, bank
    )


def retention(control, candidate, pair, control_empty, candidate_empty):
    checks = {
        "gain": (pair["delta_points"] > 0 and pair["ci95"][0] > 0)
        or pair["delta_points"] >= 2,
        "empty_regression_at_most_two": control_empty - candidate_empty <= 2,
        "timeouts_increase_at_most_three": candidate["timeouts"]
        <= control["timeouts"] + 3,
        "no_execution_errors": candidate["execution_errors"] == 0,
    }
    return {"checks": checks, "passed": all(checks.values()), "best_updated": False}


def score(results, job, root, manifest, control_job):
    record = json.loads((job / "run.json").read_text())
    package_path = results / "package.json"
    package = json.loads(package_path.read_text())
    if (
        record["platform"] != "kaggle"
        or record["samples"] != 152
        or package.get("template_sha256") != record["frozen_package_sha256"]
        or digest(job / "expected-package.json") != record["frozen_package_sha256"]
    ):
        raise ValueError("Returned package differs from the sealed Kaggle job")
    progress = json.loads((results / "paired-main/progress.json").read_text())
    stages = [
        (phase, count, arm)
        for phase, count in [("smoke20", 20), ("audio152", 152)]
        for arm in ARMS
    ]
    if [(s["phase"], s["samples"], s["arm"]) for s in progress["stages"]] != stages:
        raise ValueError("Both smoke stages must precede both complete152 stages")
    if progress["runtime"] != record["runtime_reference"]:
        raise ValueError("Paired runtime differs from the preregistered control")
    best = record["best_snapshot"]
    bank = FewShotBank(best["fewshot_bank"], "outputs/splits.json").pin
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    reports, scores = {}, {}
    for phase, count, arm in stages:
        name = phase + "-" + arm
        path = results / "paired-main" / (name + ".jsonl")
        predictions = read_jsonl(path)
        traces = read_jsonl(path.with_suffix(".traces.jsonl"))
        run = json.loads(path.with_suffix(".run.json").read_text())
        summary = json.loads(path.with_suffix(".summary.json").read_text())
        if (
            run["config"]["package_sha256"] != digest(package_path)
            or run["dataset_sha256"] != record["input_sha256"]
            or run["manifest_sha256"] != record["bundle_sha256"]
            or any(
                run["source_sha256"].get(k) != v
                for k, v in record["frozen_source_sha256"].items()
            )
        ):
            raise ValueError("Stage source, input or package differs from the upload")
        check_summary(summary, count, record["runtime_reference"])
        rows = select_rows(root, "train", manifest, "dev-A", count)
        ids = [r["id"] for r in rows]
        measured = verify_arm(
            predictions, traces, summary, run, package, best, ids, bank, arm
        )
        if (
            measured["uncertain_tool_calls"]
            or measured["validation"]["unknown_state_hashes"]
        ):
            raise ValueError("Missing actual-call or final-state evidence")
        metrics = evaluate_train(
            rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
        )
        scores[name] = metrics
        reports[name] = {
            "samples": count,
            "fewshot_token_budget": ARMS[arm],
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
    control, measured = measured_report(
        control_job / "results", "b1-fla", root, manifest, control_job / "run.json"
    )
    constraints = runtime_constraints(
        (results / "paired-main-requirements.txt").read_text(), run["config"]["device"]
    )
    if (
        hashlib.sha256(constraints.encode()).hexdigest()
        != control["requirements_sha256"]
    ):
        raise ValueError("Paired pip constraints differ from the Kaggle control")
    if control["runtime"] != run["config"]["device"]:
        raise ValueError("Paired device runtime differs from the Kaggle control")
    control_empty = sum(
        d["gold_calls"] == 0 and effective(d) == 1
        for d in measured["metrics"]["details"]
    )
    comparisons = {}
    for arm in ARMS:
        name = "audio152-" + arm
        pair = paired_bootstrap(measured["metrics"], scores[name])
        comparisons[arm] = {
            "paired": pair,
            "retention": retention(
                control,
                reports[name],
                pair,
                control_empty,
                reports[name]["empty_full_score"],
            ),
        }
    return {
        "id": record["id"],
        "platform": "kaggle",
        "control_id": control["id"],
        "control_score": control["cuda_score_with_recorded_timeouts"],
        "stages": reports,
        "versus_control": comparisons,
        "fs0_versus_e5": paired_bootstrap(
            scores["audio152-main-e5"], scores["audio152-main-fs0"]
        ),
        "best_updated": False,
        "runtime_verified": True,
        "job_sha256": digest(job / "run.json"),
        "package_sha256": digest(package_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "job", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("outputs/dev-ab.json"))
    parser.add_argument(
        "--control-job", type=Path, default=Path("outputs/kaggle/v7-c-asr2-a152-01")
    )
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior evaluation reports")
    report = score(args.results, args.job, args.root, args.manifest, args.control_job)
    atomic_json(args.output, report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in ("id", "control_score", "versus_control", "fs0_versus_e5")
            }
        )
    )


if __name__ == "__main__":
    main()
