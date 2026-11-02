"""Pinned CUDA dev-A latency/parity runner. Preparation does not execute this.

This measures the existing cooperative deadline. It does NOT certify the G5
hard watchdog or audio latency, and never accesses dev-B/validation labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import sys
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_bundle(directory):
    directory = Path(directory).resolve()
    bundle = json.loads((directory / "bundle.json").read_text())
    for relative, expected in bundle["files_sha256"].items():
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or digest(path) != expected:
            raise ValueError("Bundle file provenance mismatch")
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
        a["state_hash"] == b["state_hash"]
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
        "watchdog_seconds": None,
        "g5_passed": False,
        "limitations": [
            "Cooperative deadline only: hard watchdog not certified",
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
    from lifemate import backends, cli

    class MeasuredBackend(backends.TransformersBackend):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if any(
                parameter.device.type != "cuda" for parameter in self.model.parameters()
            ):
                raise RuntimeError("CPU/disk offload invalidates this GPU measurement")

        def start_sample(self):
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()

        def memory_stats(self):
            torch.cuda.synchronize()
            return {
                "cuda_peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                "cuda_peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
            }

    backends.TransformersBackend = MeasuredBackend
    cfg = bundle["config"]
    if cfg["timeout"] != 30:
        raise ValueError("CUDA measurement keeps the 30-second sample deadline")
    command = [
        "lifemate",
        "infer",
        "--root",
        str(bundle_dir / "data"),
        "--manifest",
        str(bundle_dir / "dev-a.json"),
        "--partition",
        "dev-A",
        "--backend",
        "transformers",
        "--model",
        str(model),
        "--output",
        str(output),
    ]
    for key in ("controller", "timeout", "max_steps", "max_tokens", "context_limit"):
        command.extend(["--" + key.replace("_", "-"), str(cfg[key])])
    for key in ("ask_continues", "recheck_empty_done", "compact_tool_spec"):
        if cfg[key]:
            command.append("--" + key.replace("_", "-"))
    if args.resume:
        command.append("--resume")
    sys.argv = command
    cli.main()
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
