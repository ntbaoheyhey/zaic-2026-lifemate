"""Merge three completed S public shards, preserving every actual call."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from cuda_latency import digest
from make_submission import make_submission
from submission_entrypoint import validate_predictions
from submission_format import public_inputs, read_rows
from validate_submission import validate

from lifemate.run_io import atomic_json


def collect(root, jobs, output):
    ids, _, _ = public_inputs(root)
    if len(ids) != 634 or len(jobs) != 3:
        raise ValueError("Require all 634 inputs and exactly three completed shards")
    predictions, traces, records = [], [], []
    claims = json.loads(Path("outputs/handoff/kaggle-claims.json").read_text())[
        "claims"
    ]
    frozen = None
    for index, job in enumerate(jobs):
        deployment = json.loads((job / "run.json").read_text())
        returned = job / "results"
        run = json.loads((returned / "predictions.run.json").read_text())
        summary = json.loads((returned / "predictions.summary.json").read_text())
        receipt = json.loads((returned / "sub-main-e5-summary.json").read_text())
        package = json.loads((returned / "package.json").read_text())
        rows = read_rows(returned / "predictions.jsonl")
        trace = read_rows(returned / "predictions.traces.jsonl")
        selection = deployment["selection"]
        expected_ids = ids[len(ids) * index // 3 : len(ids) * (index + 1) // 3]
        if (
            selection["index"] != index
            or selection["count"] != 3
            or selection["samples"] != len(expected_ids)
            or run["samples"] != len(expected_ids)
            or run["status"] != "complete"
            or run["mode"] != "live-audio-test"
            or run["transcripts_sha256"] is not None
            or run["config"]["split"] != "public_test"
            or run["dataset_sha256"] != selection["dataset_sha256"]
            or run["selection_sha256"]
            != hashlib.sha256("\n".join(expected_ids).encode()).hexdigest()
            or run["selection_sha256"] != selection["selection_sha256"]
        ):
            raise ValueError("Incomplete or mismatched shard selection")
        pins = deployment["pins"]
        if (
            digest(returned / "package.json") != pins["package_sha256"]
            or package != json.loads((job / "expected-package.json").read_text())
            or run["source_sha256"] != package["files_sha256"]
            or run["config"]["package_sha256"] != pins["package_sha256"]
            or run["config"]["device"] != pins["runtime"]
            or run["config"]["controller"] != package["config"]
            or receipt["pins"] != pins
            or summary["samples"] != len(expected_ids)
            or receipt["make_submission"]["do_nothing_fills"] != 0
            or receipt["validate_submission"]["status"] != "PASS"
            or receipt["gate_passed"] is not False
        ):
            raise ValueError(
                "Returned source, runtime or package differs from frozen S configuration"
            )
        identity = {key: run[key] for key in ("source_sha256", "models")}
        identity["controller"] = run["config"]["controller"]
        identity["device"] = run["config"]["device"]
        identity["package_sha256"] = pins["package_sha256"]
        if frozen is not None and identity != frozen:
            raise ValueError("Shard source/model/runtime changed")
        frozen = identity
        if run["models"]["llm"]["tensor_elements_conservative"] != 4539265536:
            raise ValueError("Unexpected main tensor count")
        if (
            sum(m["tensor_elements_conservative"] for m in run["models"].values())
            >= 6000000000
        ):
            raise ValueError("Combined tensor budget exceeded")
        validation = validate_predictions(rows, trace, expected_ids)
        if (
            validation["unknown_state_hashes"]
            or summary["execution_errors"]
            or summary["uncertain_tool_calls"]
            or any(
                t.get("execution_error")
                or t.get("pending_tool_call") is not None
                or t.get("watchdog_seconds") != 30
                or t.get("watchdog_kind") != "spawn-process-sigkill"
                for t in trace
            )
        ):
            raise ValueError("Unresolved actual calls or execution errors")
        predictions.extend(rows)
        traces.extend(trace)
        records.append(
            {
                "id": deployment["id"],
                "samples": len(rows),
                "timeouts": sum(t["timed_out"] for t in trace),
                "zero_call_samples": sum(not r["tool_calls"] for r in rows),
                "predictions_sha256": digest(returned / "predictions.jsonl"),
                "traces_sha256": digest(returned / "predictions.traces.jsonl"),
            }
        )
    validate_predictions(predictions, traces, ids)
    billed = []
    for record in records:
        matching = [
            c
            for c in claims
            if c.get("session") == "S" and c.get("job") == record["id"]
        ]
        if (
            len(matching) != 1
            or matching[0].get("status") != "done"
            or not isinstance(matching[0].get("gpu_hours_actual"), (int, float))
            or not math.isfinite(matching[0]["gpu_hours_actual"])
            or matching[0]["gpu_hours_actual"] < 0
        ):
            raise ValueError("Completed shard needs its finalized quota accounting")
        record["account"] = matching[0]["account"]
        record["gpu_hours_actual"] = matching[0]["gpu_hours_actual"]
        billed.append(record["gpu_hours_actual"])
    smoke_hours = sum(
        c["gpu_hours_actual"]
        for c in claims
        if c.get("session") == "S"
        and c.get("job", "").startswith("lifemate-sub-main-e5-smoke-")
        and c.get("status") in {"done", "failed"}
    )
    output.mkdir(parents=True, exist_ok=True)
    prediction = output / "predictions.jsonl"
    trace_path = output / "predictions.traces.jsonl"
    for path, rows in ((prediction, predictions), (trace_path, traces)):
        with path.open("x") as handle:
            for row in rows:
                handle.write(
                    json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                )
    made = make_submission(prediction, output / "submission.jsonl", root)
    checked = validate(output / "submission.jsonl", root, traces=trace_path)
    if (
        made["status"] != "PASS"
        or checked["status"] != "PASS"
        or made["do_nothing_fills"]
    ):
        raise ValueError("Full public submission failed validation")
    result = {
        "id": "sub-main-e5-01",
        "samples": 634,
        "gpu_hours_shards": round(sum(billed), 4),
        "gpu_hours_smokes": round(smoke_hours, 4),
        "gpu_hours_total": round(sum(billed) + smoke_hours, 4),
        "gpu_hours_basis": "exclusive account quota before/after; CLI precision 0.01h",
        "make_submission": made,
        "validate_submission": checked,
        "timeouts": checked["timeouts"],
        "zero_call_samples": checked["empty_calls"],
        "pipeline_01_reference": {"timeouts": 59, "zero_call_samples": 58},
        "config": frozen["controller"],
        "runtime": frozen["device"],
        "package_sha256": frozen["package_sha256"],
        "model": json.loads((jobs[0] / "run.json").read_text())["model"],
        "runs": records,
        "dev_a_evaluated_by_S": False,
        "best_promoted": False,
        "portal_submitted": False,
    }
    atomic_json(output / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--job", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = collect(args.root, args.job, args.output)
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "samples",
                    "timeouts",
                    "zero_call_samples",
                    "make_submission",
                    "validate_submission",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
