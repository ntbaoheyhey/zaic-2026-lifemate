"""Collect two complete public shards from the exact retained retrieval arm."""

import argparse
import hashlib
import json
from pathlib import Path

from cuda_latency import digest
from kaggle_public_shards import merge_actual_shards, shard_ids
from make_submission import make_submission
from retrieval_public_gate import (
    load_retrieval_reference,
    require_retrieval_backend,
    select_retrieval_snapshot,
)
from submission_format import public_inputs, read_rows
from validate_submission import validate

from lifemate.run_io import atomic_json


def read(path):
    return json.loads(Path(path).read_text())


def collect(root, jobs, gate_job, score, arm, best, output):
    """Validate every input before writing; never replay calls or fill missing IDs."""
    root, gate_job, output = Path(root), Path(gate_job), Path(output)
    jobs = [Path(job) for job in jobs]
    if output.exists():
        raise ValueError("Preserve the existing output directory")
    ids, _, _ = public_inputs(root)
    if len(ids) != 634 or len(jobs) != 2 or jobs[0].resolve() == jobs[1].resolve():
        raise ValueError("Require 634 public inputs and two distinct completed shards")
    gate_run, report = load_retrieval_reference(gate_job, score, arm)
    selected = select_retrieval_snapshot(
        read(gate_job / "run.json"), read(best), report
    )
    source = root / "public_test/public_test.jsonl"
    original = read_rows(source)
    original_sha = digest(source)
    shards, records = [], []
    for index, job in enumerate(jobs):
        deployment = read(job / "run.json")
        receipt_path = deployment.get("last_status_receipt")
        if deployment.get("status") != "COMPLETE" or not receipt_path:
            raise ValueError("Require a successful terminal Kaggle status receipt")
        receipt = read(receipt_path)
        if (
            receipt.get("status") != "COMPLETE"
            or receipt.get("exit") != 0
            or receipt.get("account") != deployment.get("account")
            or not deployment.get("account")
            or not deployment.get("kernel_slug")
            or receipt.get("kernel_slug") != deployment["kernel_slug"]
        ):
            raise ValueError(
                "Terminal Kaggle receipt differs from this account or kernel"
            )
        returned = job / "results"
        plan = read(returned / "public-plan.json")
        selection = deployment["selection"]
        require_retrieval_backend(deployment["backend"], report)
        if (
            deployment.get("gate_id") != report["id"]
            or deployment.get("gate_run_fingerprint") != report["gate_run_fingerprint"]
            or deployment.get("candidate_snapshot") != selected
            or deployment.get("quality_gate_passed") is not True
            or deployment.get("smoke_only") is not False
            or plan != read(job / "payload/public-plan.json")
            or plan.get("job_id") != deployment["id"]
            or plan.get("candidate_snapshot") != selected
            or plan.get("backend") != deployment["backend"]
            or plan.get("selection") != selection
            or plan.get("smoke_only") is not False
            or plan.get("trial_authorization") is not None
            or plan.get("quality_gate_passed") is not True
        ):
            raise ValueError("Public shard differs from the promoted retrieval plan")
        selected_ids = set(shard_ids(ids, index))
        payload = "".join(
            json.dumps(row, ensure_ascii=False) + "\n"
            for row in original
            if row["id"] in selected_ids
        ).encode()
        if (
            selection.get("original_dataset_sha256") != original_sha
            or selection.get("dataset_sha256") != hashlib.sha256(payload).hexdigest()
            or digest(returned / "package.json") != report["package_sha256"]
        ):
            raise ValueError("Original public input, shard content or package changed")
        summary = read(returned / "predictions.summary.json")
        if (
            summary.get("samples") != 317
            or summary.get("execution_errors") != 0
            or summary.get("uncertain_tool_calls") != 0
            or summary.get("validation", {}).get("unknown_state_hashes") != 0
        ):
            raise ValueError("Public shard has incomplete or unresolved outcomes")
        shards.append(
            {
                "selection": selection,
                "run": read(returned / "predictions.run.json"),
                "predictions": read_rows(returned / "predictions.jsonl"),
                "traces": read_rows(returned / "predictions.traces.jsonl"),
            }
        )
        artifacts = [
            job / "run.json",
            Path(receipt_path),
            job / "payload/public-plan.json",
            *[
                returned / name
                for name in (
                    "public-plan.json",
                    "package.json",
                    "predictions.jsonl",
                    "predictions.traces.jsonl",
                    "predictions.run.json",
                    "predictions.summary.json",
                )
            ],
        ]
        records.append(
            {
                "id": deployment["id"],
                "account": deployment["account"],
                "artifacts_sha256": {str(path): digest(path) for path in artifacts},
            }
        )
    predictions, traces = merge_actual_shards(shards, ids, gate_run, report)
    output.mkdir(parents=True, exist_ok=False)
    prediction_path, trace_path = (
        output / "predictions.jsonl",
        output / "predictions.traces.jsonl",
    )
    for path, rows in ((prediction_path, predictions), (trace_path, traces)):
        with path.open("x") as handle:
            for row in rows:
                handle.write(
                    json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                )
    submission = output / "submission.jsonl"
    made = make_submission(prediction_path, submission, root)
    checked = validate(submission, root, traces=trace_path)
    if (
        made["status"] != "PASS"
        or checked["status"] != "PASS"
        or made["do_nothing_fills"] != 0
    ):
        raise ValueError("Complete retrieval submission failed validation")
    result = {
        "samples": 634,
        "arm": arm,
        "best_id": selected["id"],
        "gate_report_sha256": digest(score),
        "gate_run_fingerprint": report["gate_run_fingerprint"],
        "original_dataset_sha256": original_sha,
        "runs": records,
        "make_submission": made,
        "validate_submission": checked,
        "submission_sha256": digest(submission),
        "predictions_sha256": digest(prediction_path),
        "traces_sha256": digest(trace_path),
        "portal_submitted": False,
    }
    atomic_json(output / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--job", type=Path, action="append", required=True)
    parser.add_argument("--gate-job", type=Path, required=True)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--best", type=Path, default=Path("outputs/BEST.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = collect(
        args.root, args.job, args.gate_job, args.score, args.arm, args.best, args.output
    )
    print(
        json.dumps(
            {key: result[key] for key in ("samples", "arm", "submission_sha256")}
        )
    )


if __name__ == "__main__":
    main()
