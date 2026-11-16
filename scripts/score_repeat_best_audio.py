"""Verify and score the two approved E1 repeats locally, without model loading."""

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from cuda_latency import digest
from diagnose_runs import effective, paired_bootstrap
from diagnose_v10 import classify
from paired_main_audio import check_summary
from prepare_cuda_release import runtime_constraints
from retrieval_public_gate import load_retrieval_reference, retention_v11
from score_retrieval_audio import verify_arm

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json

ARM = "main-mmr-quota"


def repeat_decision(pair, reports, fixed_gates):
    """Two repeats can expose instability, but cannot establish precise variance."""
    if len(reports) != 2 or len(fixed_gates) != 2:
        raise ValueError("Exactly two independent repeats are required")
    reasons = []
    if abs(pair["delta_points"]) >= 2:
        reasons.append("absolute_repeat_delta_at_least_two")
    if fixed_gates[0]["checks"] != fixed_gates[1]["checks"]:
        reasons.append("fixed_historical_comparison_changes_gate_conclusion")
    if any(r["execution_errors"] for r in reports):
        reasons.append("execution_error")
    return {
        "decision": "investigate_measurement" if reasons else "no_e1_stop_trigger",
        "reasons": reasons,
        "repeat_score_sd_points": statistics.stdev(r["score"] for r in reports),
        "repeat_score_variance_points_squared": statistics.variance(
            r["score"] for r in reports
        ),
        "independent_runs": 2,
        "limitation": "Two repeats give a very imprecise run-variance estimate; "
        "a zero observed difference is not proof of deterministic inference.",
        "best_updated": False,
        "later_experiments_started": False,
    }


def agreement(predictions, traces, metrics):
    ids = [p["id"] for p in predictions[0]]
    if len(ids) != len(set(ids)) or any(
        [r["id"] for r in rows] != ids for rows in predictions + traces
    ):
        raise ValueError("Repeat sample order or unique IDs differ")
    details = [{r["id"]: r for r in m["details"]} for m in metrics]
    if any(set(d) != set(ids) for d in details):
        raise ValueError("Metrics do not cover the identical repeat IDs")
    different = Counter()
    affected = []
    for index, sample_id in enumerate(ids):
        a, b = (rows[index] for rows in predictions)
        ta, tb = (rows[index] for rows in traces)
        checks = {
            "ordered_actual_calls": a["tool_calls"] == b["tool_calls"],
            "final_state_hash": a["state_hash"] == b["state_hash"],
            "effective_score": effective(details[0][sample_id])
            == effective(details[1][sample_id]),
            "timeout": ta.get("timed_out") == tb.get("timed_out"),
            "fewshot_selection_and_prompt_counts": ta.get("fewshot")
            == tb.get("fewshot"),
            "recorded_asr_segments": ta.get("asr_segments") == tb.get("asr_segments"),
        }
        differences = [k for k, same in checks.items() if not same]
        different.update(differences)
        if differences:
            affected.append({"id": sample_id, "different": differences})
    return {
        "samples": len(ids),
        "different_counts": dict(different),
        "affected": affected,
        "note": "Segment metadata equality is not a transcript-only comparison. "
        "Prompt counts/selections can change downstream of different actions.",
    }


def score(results, job, root, manifest):
    record = json.loads((job / "run.json").read_text())
    if record["status"] != "COMPLETE" or record["samples"] != 152:
        raise ValueError("Require terminal COMPLETE E1 with 152 samples per repeat")
    package_path = results / "package.json"
    package = json.loads(package_path.read_text())
    if (
        digest(package_path) != record["materialized_package_sha256"]
        or package["template_sha256"] != record["frozen_package_sha256"]
        or package["files_sha256"] != record["frozen_source_sha256"]
    ):
        raise ValueError("Returned package differs from the frozen BEST package")
    requirements = runtime_constraints(
        (results / "repeat-requirements.txt").read_text(), record["runtime_reference"]
    )
    progress = json.loads((results / "repeat-progress.json").read_text())
    if [p["replicate"] for p in progress] != [1, 2]:
        raise ValueError("Both ordered repeats must have completed")
    rows = select_rows(root, "train", manifest, "dev-A", 152)
    ids = [r["id"] for r in rows]
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    best = record["reference_best_snapshot"]
    bank = FewShotBank(best["fewshot_bank"], "outputs/splits.json").pin
    predictions, traces, metrics, reports, models = [], [], [], [], []
    for stage in progress:
        path = results / f"repeat-{stage['replicate']}" / f"audio152-{ARM}.jsonl"
        pred, trace = read_jsonl(path), read_jsonl(path.with_suffix(".traces.jsonl"))
        run = json.loads(path.with_suffix(".run.json").read_text())
        summary = json.loads(path.with_suffix(".summary.json").read_text())
        if (
            stage["arm"] != ARM
            or stage["samples"] != 152
            or stage["runtime"] != record["runtime_reference"]
            or stage["fresh_worker_per_replicate"] is not True
            or stage["package_sha256"] != digest(package_path)
            or run["config"]["package_sha256"] != digest(package_path)
            or run["dataset_sha256"] != record["input_sha256"]
            or run["manifest_sha256"] != record["bundle_sha256"]
            or any(stage[k] != summary[k] for k in ("timeouts", "execution_errors"))
            or [p["id"] for p in pred] != ids
        ):
            raise ValueError(
                "Repeat stage input, order, process or provenance mismatch"
            )
        check_summary(summary, 152, record["runtime_reference"])
        measured = verify_arm(pred, trace, summary, run, package, best, ids, bank, ARM)
        if (
            measured["uncertain_tool_calls"]
            or measured["validation"]["unknown_state_hashes"]
        ):
            raise ValueError("Missing actual-call or final-state evidence")
        metric = evaluate_train(
            rows, pred, catalog, runtime, root, {t["id"]: t for t in trace}
        )
        detail = {d["id"]: d for d in metric["details"]}
        taxonomy = Counter(
            classify(
                p["tool_calls"], r["label"]["tool_calls"], detail[r["id"]], catalog
            )[0]
            for p, r in zip(pred, rows, strict=True)
        )
        report = {
            "replicate": stage["replicate"],
            "samples": 152,
            "score": metric["score_with_recorded_timeouts"],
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
                d["gold_calls"] == 0 and effective(d) == 1 for d in metric["details"]
            ),
            "false_empty": sum(
                d["gold_calls"] > 0 and d["predicted_calls"] == 0
                for d in metric["details"]
            ),
            "d3": dict(taxonomy),
            "total_sample_seconds": sum(t["elapsed_seconds"] for t in trace),
            "provenance_verified": True,
            "artifacts_sha256": {
                p.name: digest(p)
                for p in (
                    path,
                    path.with_suffix(".traces.jsonl"),
                    path.with_suffix(".run.json"),
                    path.with_suffix(".summary.json"),
                )
            },
        }
        predictions.append(pred)
        traces.append(trace)
        metrics.append(metric)
        reports.append(report)
        models.append(run["models"])
    if models[0] != models[1]:
        raise ValueError("Model identity differs across repeats")
    paired = paired_bootstrap(*metrics, repeats=10000, seed=2026)
    reference_job = job.parent / record["reference_job"]
    load_retrieval_reference(reference_job, reference_job / "score-01.json", ARM)
    historical = json.loads((reference_job / "score-01.json").read_text())
    comparisons, gates = {}, []
    for arm in ("main-e5", ARM):
        path = reference_job / "results/paired-retrieval" / f"audio152-{arm}.jsonl"
        reference = evaluate_train(
            rows,
            read_jsonl(path),
            catalog,
            runtime,
            root,
            {t["id"]: t for t in read_jsonl(path.with_suffix(".traces.jsonl"))},
        )
        comparisons[arm] = [
            paired_bootstrap(reference, m, repeats=10000, seed=2026) for m in metrics
        ]
        if arm == "main-e5":
            control = historical["stages"][arm]
            gates = [
                retention_v11(
                    control, r, pair, control["empty_full_score"], r["empty_full_score"]
                )
                for r, pair in zip(reports, comparisons[arm], strict=True)
            ]
    return {
        "id": record["id"],
        "platform": "kaggle",
        "runtime_verified": True,
        "replicates": reports,
        "paired_repeats": paired,
        "agreement": agreement(predictions, traces, metrics),
        "historical_comparisons": comparisons,
        "fixed_historical_e5_gates": gates,
        "historical_comparison_note": "Contextual only: historical runs are not "
        "independent repetitions in this identical job environment.",
        **repeat_decision(paired, reports, gates),
        "job_sha256": digest(job / "run.json"),
        "package_sha256": digest(package_path),
        "runtime_requirements": requirements,
        "scorer_sha256": digest(__file__),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("results", "job", "root", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("outputs/dev-ab.json"))
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve earlier evaluation reports")
    report = score(args.results, args.job, args.root, args.manifest)
    atomic_json(args.output, report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "id",
                    "decision",
                    "reasons",
                    "paired_repeats",
                    "repeat_score_sd_points",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
