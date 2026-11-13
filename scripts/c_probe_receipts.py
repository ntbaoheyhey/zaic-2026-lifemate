"""Validate collected C-owned probe artifacts before local gold scoring."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from c_asr_common import read_jsonl


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def registered_request(path, request_id):
    entries = json.loads(Path(path).read_text()).get("gpu_requests", [])
    matches = [entry for entry in entries if entry.get("id") == request_id]
    if len(matches) != 1 or matches[0].get("leak_check") != "pass":
        raise ValueError("Require one registered request with a passed leak check")
    return matches[0]


def validate_identity(runtime, request, *, context=False):
    expected_model = request.get("model_sha256")
    if not expected_model or runtime.get("model_sha256") != expected_model:
        raise ValueError("Probe model differs from the registered export")
    gold_key = "gold_labels_loaded" if context else "gold_loaded"
    if runtime.get(gold_key) is not False:
        raise ValueError("Require an explicit no-gold GPU receipt")
    if runtime.get("dtype") != "float16" or runtime.get("device") != "cuda:0":
        raise ValueError("Probe precision/device differs from the registered run")
    wall = runtime.get("wall_seconds")
    if (
        not isinstance(wall, (int, float))
        or not math.isfinite(wall)
        or not 0 < wall <= request["wall_cap_seconds"]
    ):
        raise ValueError("Invalid or over-budget probe wall time")
    if context:
        inputs = request["inputs"]
        expected = {name: entry["sha256"] for name, entry in inputs.items()}
        if runtime.get("input_hashes") != expected:
            raise ValueError("Probe runtime inputs differ from the registered inputs")
        if any(
            file_hash(entry["path"]) != entry["sha256"] for entry in inputs.values()
        ):
            raise ValueError("Registered local inputs have changed")
        for name in ("off", "context_bias"):
            metrics = runtime.get(name, {})
            maximum = metrics.get("sample_seconds_max")
            if (
                not isinstance(maximum, (int, float))
                or not math.isfinite(maximum)
                or not 0 < maximum <= request["sample_watchdog_seconds"]
            ):
                raise ValueError("Require complete paired passes within the watchdog")
    else:
        expected = request["clips_sha256"]
        if (
            runtime.get("clips_sha256") != expected
            or file_hash(request["clip_list"]) != expected
        ):
            raise ValueError("Probe clip panel differs from the registered panel")
    return {"request_id": request["id"], "model_sha256": expected_model}


def validated_transcripts(path, receipt, manifest):
    if file_hash(path) != receipt.get("sha256"):
        raise ValueError("Transcript differs from its GPU receipt")
    rows = read_jsonl(path)
    expected = {r["clip"]: (r["source_id"], r["turn"]) for r in manifest}
    observed = {r["clip"]: (r["source_id"], r["turn"]) for r in rows}
    if (
        len(rows) != len(observed)
        or len(rows) != receipt.get("clips")
        or observed != expected
        or any(not isinstance(r.get("text"), str) for r in rows)
    ):
        raise ValueError("Require exact unique clip, source and turn coverage")
    if sum(not r["text"].strip() for r in rows) != receipt.get("empty"):
        raise ValueError("Empty transcript count differs from its GPU receipt")
    return {r["clip"]: r["text"] for r in rows}
