"""Pinned CUDA dev-A latency/parity runner. Preparation does not execute this.

Uses the submission process watchdog. This gold-only preparation does not
certify CUDA/audio latency or G5, and never accesses dev-B/validation labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_bundle(directory, *, audio=False):
    directory = Path(directory).resolve()
    bundle = json.loads((directory / "bundle.json").read_text())
    if (bundle.get("input_mode", "gold") == "audio") != audio:
        raise ValueError("Bundle input mode does not match the runner")
    for relative, expected in bundle["files_sha256"].items():
        path = (directory / relative).resolve()
        parts = Path(relative).parts
        runtime_state = (
            len(parts) == 5
            and parts[:3] == ("data", "train", "train_environment")
            and parts[4] == "state.json"
        )
        if not path.is_relative_to(directory) or not path.is_file():
            raise ValueError("Bundle file provenance mismatch")
        # Inference must never open environment files outside ToolEnv, even
        # for hashing. The worker checks the initial hash through that API.
        if not runtime_state and digest(path) != expected:
            raise ValueError("Bundle file provenance mismatch")
    actual_files = {
        str(path.relative_to(directory))
        for path in directory.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and not any(part.endswith(".egg-info") for part in path.parts)
        and path.name != "bundle.json"
    }
    if actual_files != set(bundle["files_sha256"]):
        raise ValueError("Unlisted or missing files in bundle")
    manifest = json.loads((directory / "dev-a.json").read_text())
    if (
        set(manifest["partitions"]) != {"dev-A"}
        or len(manifest["partitions"]["dev-A"]) != 152
        or len(set(manifest["partitions"]["dev-A"])) != 152
    ):
        raise ValueError("Only complete dev-A may be measured")
    rows = [
        json.loads(line)
        for line in (directory / "data/train/train.jsonl").read_text().splitlines()
    ]
    if [row["id"] for row in rows] != manifest["partitions"]["dev-A"]:
        raise ValueError("Bundle selection differs from dev-A manifest")
    if digest(directory / "data/train/train.jsonl") != manifest["dataset_sha256"]:
        raise ValueError("Bundle dataset hash mismatch")
    if any(
        set(row) - {"id", "audio", "audio_text", "context", "history"} for row in rows
    ):
        raise ValueError("Unknown top-level sample fields in latency bundle")

    def forbidden(value, path=()):
        if isinstance(value, dict):
            # "label" is also a legitimate application argument/result field.
            # These are observed history, not the row's supervision label.
            observed_payload = path[:5] == (
                "history",
                "[]",
                "tool_calls",
                "[]",
                "arguments",
            ) or path[:4] == ("history", "[]", "tool_results", "[]")
            return (
                "final_state" in value
                or ("label" in value and not observed_payload)
                or any(forbidden(v, (*path, k)) for k, v in value.items())
            )
        if isinstance(value, list):
            return any(forbidden(v, (*path, "[]")) for v in value)
        return False

    if any(forbidden(row) for row in rows):
        raise ValueError("Forbidden nested label/final_state in agent input")
    audio_files = set()
    if audio:
        from lifemate.asr import audio_path, audio_references

        for row in rows:
            if "audio_text" in row or any(
                "audio_text" in turn or "text" in turn
                for turn in row.get("history", [])
                if turn.get("role") == "user"
            ):
                raise ValueError("Live-audio bundle must not contain gold transcripts")
            for relative in audio_references(row):
                audio_path(directory / "data", "train", relative)
                audio_files.add(str(Path("data/train") / relative))
    ids = manifest["partitions"]["dev-A"]
    runtime_states = {
        Path(relative).parts[3]
        for relative in actual_files
        if len(Path(relative).parts) == 5
        and Path(relative).parts[:3] == ("data", "train", "train_environment")
        and Path(relative).parts[4] == "state.json"
    }
    if runtime_states and (
        runtime_states != set(ids)
        or set(bundle.get("initial_state_hashes", {})) != set(ids)
        or not all(
            isinstance(v, str) and v for v in bundle["initial_state_hashes"].values()
        )
    ):
        raise ValueError("Every runtime environment needs an initial hash from ToolEnv")
    for relative in actual_files:
        parts = Path(relative).parts
        if parts[:1] == ("data",):
            safe = relative in {
                "data/train/train.jsonl",
                "data/train/train_tools_catalog.json",
                "data/train/zaic_tools/README.md",
            }
            safe |= parts[:3] == ("data", "train", "zaic_tools") and relative.endswith(
                ".py"
            )
            safe |= (
                len(parts) == 5
                and parts[:3] == ("data", "train", "train_environment")
                and parts[3] in ids
                and parts[4] == "state.json"
            )
            safe |= relative in audio_files
            if not safe:
                raise ValueError("Non-dev-A runtime resource in bundle")
    return bundle, manifest["partitions"]["dev-A"]


def summarize(predictions, traces, reference, ids):
    if [p["id"] for p in predictions] != ids or [t["id"] for t in traces] != ids:
        raise ValueError("Complete paired predictions/traces are required")
    if len(reference) != 10 or [r["id"] for r in reference] != ids[:10]:
        raise ValueError("Parity uses the same first ten dev-A IDs")
    times = sorted(t["elapsed_seconds"] for t in traces)
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError("Invalid sample latency")
    calls_equal = sum(
        a["tool_calls"] == b["tool_calls"]
        for a, b in zip(reference, predictions[:10], strict=True)
    )
    states_equal = sum(
        b["state_hash"] is not None and a["state_hash"] == b["state_hash"]
        for a, b in zip(reference, predictions[:10], strict=True)
    )
    memory = [t.get("memory", {}).get("cuda_peak_allocated_gib") for t in traces]
    return {
        "samples": len(ids),
        "p50_seconds": statistics.median(times),
        "p95_seconds": times[math.ceil(0.95 * len(times)) - 1],
        "max_seconds": max(times),
        "timeouts": sum(bool(t.get("timed_out")) for t in traces),
        "execution_errors": sum(bool(t.get("execution_error")) for t in traces),
        "cuda_peak_allocated_gib": max(memory)
        if all(v is not None for v in memory)
        else None,
        "parity": {
            "samples": 10,
            "ordered_calls_equal": calls_equal,
            "ordered_calls_different": 10 - calls_equal,
            "state_hash_equal": states_equal,
            "note": "Greedy 4-bit MLX vs BF16/FP16 HF; quantization/backend and recorded source changes are possible differences, not proven causes.",
        },
        "backend": "transformers",
        "device": "cuda",
        "input_mode": "gold",
        "deadline_seconds": 30,
        "watchdog_seconds": 30
        if all(
            t.get("watchdog_seconds") == 30
            and t.get("watchdog_kind") == "spawn-process-sigkill"
            for t in traces
        )
        else None,
        "watchdog_firings": sum(bool(t.get("watchdog_fired")) for t in traces),
        "uncertain_tool_calls": sum(
            t.get("pending_tool_call") is not None for t in traces
        ),
        "g5_passed": False,
        "limitations": [
            "Process watchdog configured; inspect observed overruns and uncertain tool calls",
            "Gold only; live ASR cost excluded",
            "No quality scores or held-out evaluation",
            "GPU measured here is not an A30 unless explicitly reported as such",
        ],
    }


def write_new(path, value):
    from lifemate.run_io import atomic_json

    if path.exists():
        raise ValueError("Output already exists; refusing overwrite")
    atomic_json(path, value)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["download", "run"])
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    bundle_dir, model = args.bundle.resolve(), args.model.resolve()
    bundle, ids = verify_bundle(bundle_dir)
    if args.action == "download":
        from huggingface_hub import snapshot_download

        if model.exists() and any(model.iterdir()):
            raise ValueError("Use a fresh model directory; preserve prior checkpoint")
        snapshot_download(
            bundle["model"]["repo_id"],
            revision=bundle["model"]["revision"],
            local_dir=str(model),
            allow_patterns=[
                "*.json",
                "*.safetensors",
                "*.txt",
                "*.jinja",
                "README.md",
                "LICENSE*",
            ],
        )
        write_new(model / "download-manifest.json", bundle["model"])
        print(
            json.dumps(
                {"downloaded": str(model), "model": bundle["model"], "inference": False}
            )
        )
        return
    if args.output is None:
        p.error("run requires --output")
    output = args.output.resolve()
    model_info = json.loads((model / "download-manifest.json").read_text())
    if model_info != bundle["model"]:
        raise ValueError("Checkpoint must match the pinned base model/revision")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Expose exactly one CUDA device (CUDA_VISIBLE_DEVICES=0)")
    device = {
        "gpu_name": torch.cuda.get_device_name(0),
        "gpu_total_gib": torch.cuda.get_device_properties(0).total_memory / 1024**3,
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "dtype": "bfloat16" if torch.cuda.is_bf16_supported() else "float16",
    }
    plan = {
        "bundle_sha256": digest(bundle_dir / "bundle.json"),
        "runner_sha256": digest(Path(__file__)),
        "watchdog_sha256": digest(Path(__file__).with_name("submission_runtime.py")),
        "model_files_sha256": {
            str(f.relative_to(model)): digest(f)
            for f in sorted(model.rglob("*"))
            if f.is_file() and ".cache" not in f.parts
        },
        "model": model_info,
        "device": device,
        "config": bundle["config"],
    }
    plan_path = output.with_suffix(".cuda-plan.json")
    summary_path = output.with_suffix(".cuda-summary.json")
    if summary_path.exists():
        raise ValueError("CUDA run already summarized; do not run again")
    if plan_path.exists():
        if not args.resume or json.loads(plan_path.read_text()) != plan:
            raise ValueError("CUDA resume plan mismatch")
    else:
        write_new(plan_path, plan)
    from submission_runtime import (
        CudaSubmissionSample,
        HardWatchdog,
        run_guarded_samples,
    )

    from lifemate.data import read_jsonl
    from lifemate.run_io import RunStore, timestamp

    cfg = bundle["config"]
    if cfg["timeout"] != 30 or bundle.get("watchdog") != {
        "seconds": 30,
        "kind": "spawn-process-sigkill",
    }:
        raise ValueError("CUDA measurement requires the 30-second process watchdog")
    metadata = {
        "mode": "gold-transcript-train-diagnostic",
        "config": {"split": "train", **plan},
        "source_sha256": bundle["files_sha256"],
        "models": model_info,
        "dataset_sha256": digest(bundle_dir / "data/train/train.jsonl"),
        "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "manifest_sha256": digest(bundle_dir / "dev-a.json"),
        "transcripts_sha256": None,
        "samples": len(ids),
        "resume_note": "Reuse durable watchdog outcomes; unresolved attempts block without sample retry",
    }
    rows = read_jsonl(bundle_dir / "data/train/train.jsonl")
    watchdog = HardWatchdog(
        CudaSubmissionSample,
        {
            "root": str(bundle_dir / "data"),
            "model": str(model),
            "config": cfg,
            "initial_state_hashes": bundle.get("initial_state_hashes"),
        },
    )
    with RunStore(output, metadata, ids, resume=args.resume) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {
                "status": "complete",
                "completed_at": timestamp(),
                "model_load_seconds": store.meta.get("model_load_seconds", [])
                + watchdog.load_seconds,
            }
        )
    predictions = [json.loads(line) for line in output.read_text().splitlines()]
    traces = [
        json.loads(line)
        for line in output.with_suffix(".traces.jsonl").read_text().splitlines()
    ]
    report = summarize(
        predictions,
        traces,
        json.loads((bundle_dir / "mlx-parity10.json").read_text()),
        ids,
    )
    report.update(device)
    report["provenance"] = plan
    write_new(summary_path, report)
    print(
        json.dumps(
            {
                "summary": str(summary_path),
                "p95_seconds": report["p95_seconds"],
                "timeouts": report["timeouts"],
                "g5_passed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
