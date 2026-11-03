"""Partition public input and merge actual CUDA results without model inference."""

import hashlib
import json
import shutil
from pathlib import Path

from submission_entrypoint import validate_predictions

from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl


def shard_ids(ids, index, count=2):
    if (
        type(index) is not int
        or type(count) is not int
        or count != 2
        or not 0 <= index < count
        or len(ids) < count
        or len(ids) != len(set(ids))
    ):
        raise ValueError("Use two nonempty disjoint shards of unique public IDs")
    start, end = len(ids) * index // count, len(ids) * (index + 1) // count
    return ids[start:end]


def prepare_shard(root, output, index):
    """Only input/audio/catalog/runtime and opaque initial environments are copied."""
    root, output = Path(root), Path(output)
    if output.exists():
        raise ValueError("Preserve existing public shard")
    source = root / "public_test"
    rows = read_jsonl(source / "public_test.jsonl")
    ids = shard_ids([row["id"] for row in rows], index)
    membership = set(ids)
    selected = [row for row in rows if row["id"] in membership]
    if any({"label", "final_state", "audio_text"} & row.keys() for row in selected):
        raise ValueError("Public input contains supervision")
    for row in selected:
        for turn in row.get("history", []):
            if (
                "label" in turn
                or "final_state" in turn
                or (
                    turn.get("role") == "user"
                    and ("text" in turn or "audio_text" in turn)
                )
            ):
                raise ValueError("Public history contains supervision or gold text")
    references = sorted({ref for row in selected for ref in audio_references(row)})
    audio = {ref: audio_path(root, "public_test", ref) for ref in references}
    environments = {}
    for sid in ids:
        directory = (source / "public_test_environment" / sid).resolve()
        if (
            not directory.is_relative_to((source / "public_test_environment").resolve())
            or not directory.is_dir()
        ):
            raise ValueError("Missing or unsafe public environment directory")
        environments[sid] = directory
    target = output / "public_test"
    target.mkdir(parents=True)
    payload = "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in selected
    ).encode()
    (target / "public_test.jsonl").write_bytes(payload)
    for name in ("public_test_tools_catalog.json", "sample_submission.jsonl"):
        shutil.copy2(source / name, target / name)
    shutil.copytree(
        source / "zaic_tools",
        target / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for ref, path in audio.items():
        destination = target / ref
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    for sid, directory in environments.items():
        shutil.copytree(directory, target / "public_test_environment" / sid)
    return {
        "index": index,
        "count": 2,
        "samples": len(ids),
        "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "dataset_sha256": hashlib.sha256(payload).hexdigest(),
        "original_dataset_sha256": hashlib.sha256(
            (source / "public_test.jsonl").read_bytes()
        ).hexdigest(),
    }


def require_passed_gate(gate_run, gate_report):
    """A completed measurement alone does not authorize public inference."""
    fingerprint = hashlib.sha256(
        json.dumps(gate_run, sort_keys=True).encode()
    ).hexdigest()
    if (
        gate_report.get("provenance_verified") is not True
        or gate_report.get("samples") != 152
        or gate_report.get("gate", {}).get("passed") is not True
        or gate_report["gate"].get("reasons") != []
        or gate_report.get("gate_run_fingerprint") != fingerprint
        or gate_report.get("package_sha256") != gate_run["config"].get("package_sha256")
        or gate_report.get("configuration") != gate_run["config"].get("controller")
        or gate_report.get("runtime") != gate_run["config"].get("device")
    ):
        raise ValueError("Public inference requires this exact passed CUDA gate")


def merge_actual_shards(shards, ids, gate_run, gate_report):
    """Require both exact shards and the gated runtime; retain every executed call."""
    if len(shards) != 2:
        raise ValueError("Both public shards are required; no filling or retry")
    require_passed_gate(gate_run, gate_report)
    if (
        gate_run.get("mode") != "live-audio"
        or gate_run.get("samples") != 152
        or gate_run.get("status") != "complete"
    ):
        raise ValueError("Reference must be a complete 152-audio CUDA run")
    predictions, traces = [], []
    for index, shard in enumerate(shards):
        expected = shard_ids(ids, index)
        run, selection = shard["run"], shard["selection"]
        prediction_rows, trace_rows = shard["predictions"], shard["traces"]
        if (
            selection.get("index") != index
            or selection.get("count") != 2
            or selection.get("samples") != len(expected)
            or run.get("status") != "complete"
            or run.get("mode") != "live-audio-test"
            or run.get("samples") != len(expected)
            or run["config"].get("split") != "public_test"
            or run.get("transcripts_sha256") is not None
            or run.get("dataset_sha256") != selection["dataset_sha256"]
            or run.get("selection_sha256") != selection["selection_sha256"]
            or selection["selection_sha256"]
            != hashlib.sha256("\n".join(expected).encode()).hexdigest()
        ):
            raise ValueError("Incomplete, reordered or mismatched shard provenance")
        for key in ("source_sha256", "models"):
            if run.get(key) != gate_run.get(key):
                raise ValueError("Public shard differs from the gated source/model")
        for key in ("controller", "device", "package_sha256"):
            if run["config"].get(key) != gate_run["config"].get(key):
                raise ValueError("Public shard differs from the gated runtime")
        validation = validate_predictions(prediction_rows, trace_rows, expected)
        if validation["unknown_state_hashes"] or any(
            t.get("execution_error")
            or t.get("pending_tool_call") is not None
            or t.get("watchdog_seconds") != 30
            or t.get("watchdog_kind") != "spawn-process-sigkill"
            for t in trace_rows
        ):
            raise ValueError(
                "Unresolved actual calls, execution error or missing watchdog"
            )
        predictions.extend(prediction_rows)
        traces.extend(trace_rows)
    if (
        shards[0]["selection"]["original_dataset_sha256"]
        != shards[1]["selection"]["original_dataset_sha256"]
    ):
        raise ValueError("Shards came from different original public inputs")
    validate_predictions(predictions, traces, ids)
    return predictions, traces
