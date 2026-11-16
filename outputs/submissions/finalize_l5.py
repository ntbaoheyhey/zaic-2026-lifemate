"""One-shot local artifact finalization; never rerun inference or replay calls."""

import hashlib
import json
import math
import os
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "scripts"))
from autopilot_state import now
from launch_job import active
from make_submission import make_submission
from submission_format import public_inputs, read_rows
from validate_submission import validate

from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def finalize(run):
    folder = Path("outputs/submissions") / run
    prediction = folder / "predictions.jsonl"
    trace_path = folder / "predictions.traces.jsonl"
    meta_path = folder / "predictions.run.json"
    output = folder / "submission.jsonl"
    summary_path = folder / "summary.json"
    if output.exists() or summary_path.exists():
        raise ValueError("Final artifact exists; verify it, never overwrite it")
    state = json.loads(Path("outputs/autopilot-state.json").read_text())
    if any(j["id"] == run and active(j) for j in state.get("running_jobs", [])):
        raise ValueError("Inference is still active")
    meta = json.loads(meta_path.read_text())
    if meta.get("status") != "complete":
        raise ValueError("Run is not complete; preserve interrupted calls for review")
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    ids, _, _ = public_inputs(root)
    pred, traces = read_rows(prediction), read_rows(trace_path)
    if [p["id"] for p in pred] != ids or [t["id"] for t in traces] != ids:
        raise ValueError(
            "Final predictions and traces must cover all public IDs in order"
        )
    if digest(root / "public_test/public_test.jsonl") != meta["dataset_sha256"]:
        raise ValueError("Public dataset changed")
    pins = json.loads(Path("outputs/submissions/source-02/run.json").read_text())
    if (
        meta["dataset_sha256"] != pins["public_input_sha256"]
        or meta["samples"] != pins["public_samples"]
        or len(ids) != pins["public_samples"]
        or meta["selection_sha256"]
        != hashlib.sha256("\n".join(ids).encode()).hexdigest()
        or meta["mode"] != "live-audio"
        or meta["transcripts_sha256"] is not None
    ):
        raise ValueError("Frozen public input, selection or audio mode differs")
    expected_config = {
        "command": "infer",
        "split": "public_test",
        "backend": "mlx",
        "root": "$LIFEMATE_DATA_ROOT",
        "limit": None,
        "manifest": None,
        "controller": pins["best"]["controller"],
        "transcripts": None,
        "model": "models/" + pins["parameter_audit"]["llm"]["directory"],
        "asr_model": "models/" + pins["parameter_audit"]["asr"]["directory"],
        "asr_backend": "mlx",
        "asr_language": pins["best"]["asr"]["language"],
        "fewshot_bank": pins["snapshot"] + "/fewshot",
        "fewshot_provenance": pins["fewshot_pin"],
        "output": str(prediction),
        "block_repeated_calls": True,
        "fewshot_token_budget": 2048,
        "min_generation_seconds": 3.0,
        "soft_stop_seconds": 0.0,
        "no_prefix_cache": False,
        "ask_continues": False,
        "recheck_empty_done": False,
        "compact_tool_spec": False,
        "normalize_arguments": False,
        "ask_policy_fix": False,
        "asr_aware_prompt": False,
        **pins["best"]["inference"],
    }
    if any(meta["config"].get(key) != value for key, value in expected_config.items()):
        raise ValueError("Inference configuration differs from frozen BEST")
    if (
        digest(root / "public_test/public_test_tools_catalog.json")
        != pins["catalog_sha256"]
    ):
        raise ValueError("Frozen public tool catalog changed")
    for prediction_row, trace in zip(pred, traces, strict=True):
        count = trace.get("executed_call_count")
        if count is not None and count != len(prediction_row["tool_calls"]):
            raise ValueError(
                "Prediction call count differs from the actual execution count"
            )
        elapsed = trace.get("elapsed_seconds")
        if (
            not isinstance(elapsed, (int, float))
            or not math.isfinite(elapsed)
            or elapsed < 0
        ):
            raise ValueError("Invalid per-sample elapsed time")
    pins["source"] = pins["snapshot"]
    pins["public_runtime_metadata_sha256"] = pins["runtime_sha256"]
    pins["submission_sample_sha256"] = pins["sample_sha256"]
    source = Path(pins["source"]) / "lifemate"
    if not (
        {p.name: digest(p) for p in source.glob("*.py")}
        == meta["source_sha256"]
        == pins["source_sha256"]
    ):
        raise ValueError("Frozen inference source changed")
    for name, sha in pins["public_runtime_metadata_sha256"].items():
        if digest(root / name) != sha:
            raise ValueError("Public runtime/catalog metadata changed")
    if (
        digest(root / "public_test/sample_submission.jsonl")
        != pins["submission_sample_sha256"]
    ):
        raise ValueError("Official submission sample changed")
    for name in ("description.txt", "description.vi.txt"):
        description = (folder / name).read_text(encoding="utf-8")
        if not description.endswith("\n") or len(description.rstrip("\n")) > 800:
            raise ValueError(
                "Description exceeds the character limit or lacks final LF"
            )
    for model, provenance in pins["model_artifact_provenance"].items():
        for name, expected in provenance["files_sha256"].items():
            if digest(Path(model) / name) != expected:
                raise ValueError("Frozen model artifact changed")
    from lifemate.fewshot import FewShotBank

    if FewShotBank(Path(pins["snapshot"]) / "fewshot").pin != pins["fewshot_pin"]:
        raise ValueError("Frozen train-only bank changed")
    if digest(Path(pins["snapshot"]) / "runner.py") != pins["wrapper_sha256"]:
        raise ValueError("Frozen metadata wrapper changed")
    converted = make_submission(prediction, output, root)
    validator = validate(output, root, traces=trace_path)
    if read_rows(output) != pred or converted["do_nothing_fills"] != 0:
        raise ValueError(
            "Full submission must preserve every actual call and state hash"
        )
    times = sorted(t["elapsed_seconds"] for t in traces)
    timed = [(p, t) for p, t in zip(pred, traces, strict=True) if t["timed_out"]]
    meta["postrun_artifact_provenance"] = {
        key: pins[key]
        for key in (
            "model_artifact_provenance",
            "public_runtime_metadata_sha256",
            "submission_sample_sha256",
        )
    }
    atomic_json(meta_path, meta)
    summary = {
        "id": run,
        "created_at": now(),
        "status": "validated",
        "configuration": pins["best"]["id"],
        "best_at_start": pins["best"],
        "parameter_audit": pins["parameter_audit"],
        "config": meta["config"],
        "commit": meta["commit"],
        "source_commit": pins["source_commit"],
        "source_snapshot": pins["source"],
        "source_sha256": meta["source_sha256"],
        "working_tree_dirty_at_launch": meta["working_tree_dirty"],
        "model_artifact_provenance": pins["model_artifact_provenance"],
        "declared_total_parameters": meta["models"]["declared_parameters"],
        "samples": len(pred),
        "timeouts": len(timed),
        "empty_calls": validator["empty_calls"],
        "do_nothing_fills": converted["do_nothing_fills"],
        "execution_errors": sum(bool(t.get("execution_error")) for t in traces),
        "timeouts_with_actual_calls": sum(bool(p["tool_calls"]) for p, t in timed),
        "timeouts_without_calls": sum(not p["tool_calls"] for p, t in timed),
        "actual_calls_in_timeout_samples": sum(len(p["tool_calls"]) for p, t in timed),
        "p50_seconds": statistics.median(times),
        "p95_seconds": times[math.ceil(0.95 * len(times)) - 1],
        "max_seconds": max(times),
        "percentile_method": "median P50; nearest-rank P95",
        "wall_seconds": (
            datetime.fromisoformat(meta["completed_at"])
            - datetime.fromisoformat(meta["created_at"])
        ).total_seconds(),
        "timing_scope": "M3 MLX live current/history ASR plus agent; cooperative 30-second budget; model load excluded from per-sample latency",
        "validator": validator,
        "submission_sha256": converted["sha256"],
        "artifact_sha256": {
            name: digest(folder / name)
            for name in (
                "submission.jsonl",
                "predictions.jsonl",
                "predictions.traces.jsonl",
                "predictions.run.json",
                "description.txt",
                "description.vi.txt",
            )
        },
        "run_json": str(meta_path),
        "submission": str(output),
        "public_score": None,
        "note": "No public labels, quality evaluation, per-sample tuning, replay, or external inference APIs. Actual calls and final state hashes are preserved.",
    }
    atomic_json(summary_path, summary)
    print(
        json.dumps(
            {
                k: summary[k]
                for k in (
                    "id",
                    "samples",
                    "timeouts",
                    "empty_calls",
                    "do_nothing_fills",
                    "execution_errors",
                    "p50_seconds",
                    "p95_seconds",
                    "validator",
                    "submission_sha256",
                )
            }
        )
    )


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"pub-l5-01"}:
        raise SystemExit("Choose exactly one registered public submission run")
    finalize(sys.argv[1])
