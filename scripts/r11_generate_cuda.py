"""Private TRAIN-only R3 generation; score and curate outputs locally afterward."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import random
import time
from pathlib import Path

from r11_expansion_protocol import TaskToolHint
from r11_rationalize import digest

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json, timestamp

RUNTIME_PROFILE = {
    "convolution": "fla",
    "prefix_cache": "exact-boundary",
    "prefill_chunk_size": 512,
    "synthetic_warmup_tokens": [64, 1024, 4096],
}


def warmup_generation(backend):
    """Compile on synthetic text before task RNG and the 30s sample budget."""
    started = time.monotonic()
    try:
        for count in RUNTIME_PROFILE["synthetic_warmup_tokens"]:
            backend.start_sample()
            backend.complete(
                [{"role": "user", "content": "0 " * count}],
                max_tokens=2,
                deadline=time.monotonic() + 240,
            )
    finally:
        backend.start_sample()
    return time.monotonic() - started


class SamplingModel:
    """Only this training-data worker overrides the backend's greedy generate."""

    def __init__(self, model):
        self._model = model

    def __getattr__(self, name):
        return getattr(self._model, name)

    def __call__(self, *args, **kwargs):
        return self._model(*args, **kwargs)

    def generate(self, *args, **kwargs):
        kwargs.update(do_sample=True, temperature=0.7, top_p=0.9, top_k=0)
        return self._model.generate(*args, **kwargs)


def verify_bundle(bundle):
    bundle = Path(bundle).resolve()
    manifest = json.loads((bundle / "generation.json").read_text())
    files = {
        str(p.relative_to(bundle))
        for p in bundle.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and p != bundle / "generation.json"
    }
    if files != set(manifest["files_sha256"]):
        raise ValueError("Unexpected generation bundle contents")
    for name, sha in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle) or digest(path) != sha:
            raise ValueError("Generation bundle fingerprint changed")
    catalog = tools_from_catalog(bundle / "data", "train")
    tasks = read_jsonl(bundle / "tasks.jsonl")
    ids = manifest["ids"]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Duplicate or missing generation sources")
    expected = {(sid, t) for sid in ids for t in range(1, 5)}
    if (
        len(tasks) != len(expected)
        or {(t["source_id"], t["trial"]) for t in tasks} != expected
    ):
        raise ValueError("Require four complete tasks per source")
    for task in tasks:
        TaskToolHint(task, catalog)
    samples = read_jsonl(bundle / "data/train/train.jsonl")
    by_id = {row["id"]: row for row in samples}
    if set(by_id) != set(ids) or any(
        t["sample"] != by_id[t["source_id"]] for t in tasks
    ):
        raise ValueError("Task and runtime input differ")
    if (
        manifest["sampling"]
        != {"do_sample": True, "temperature": 0.7, "top_p": 0.9, "top_k": 0}
        or manifest["timeout"] != 30
        or manifest.get("runtime_profile") != RUNTIME_PROFILE
    ):
        raise ValueError("Frozen sampling or watchdog changed")
    return manifest, tasks, catalog


def locate_model(input_root, identity):
    root = Path(input_root).resolve()
    matches = [
        p.parent
        for p in root.rglob("run.json")
        if p.resolve().is_relative_to(root) and digest(p) == identity["run_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Exact private FP16 main export missing or ambiguous")
    model = matches[0]
    record = json.loads((model / "run.json").read_text())
    if (
        record["status"] != "export-complete"
        or record["checkpoint"] != "checkpoint-000200"
        or record["dtype"] not in {"float16", "torch.float16"}
        or not 0 < record["saved_tensor_elements"] < 5_000_000_000
        or record["combined_with_declared_asr"] >= 6_000_000_000
        or record["files_sha256"] != identity["files_sha256"]
    ):
        raise ValueError("Unapproved checkpoint, precision or parameter count")
    for name, sha in identity["files_sha256"].items():
        if Path(name).name != name or digest(model / name) != sha:
            raise ValueError("Main model bytes differ from verified export")
    if digest(model / "download-manifest.json") != identity["download_sha256"]:
        raise ValueError("Main export provenance changed")
    return model


def generate_task(task, root, runtime, catalog, backend, bank):
    """Exactly one environment and the actual executed calls for each rollout."""
    hint = TaskToolHint(task, catalog)
    backend.start_sample()
    env = runtime.ToolEnv("train", task["source_id"], root=root)
    prediction, trace, _ = run_sample(
        task["sample"],
        "train",
        root,
        catalog,
        env,
        backend,
        timeout=30,
        max_steps=10,
        max_tokens=256,
        controller="native",
        block_repeated_calls=True,
        min_generation_seconds=3,
        fewshot_bank=bank,
        fewshot_token_budget=2048,
        tool_filter=hint,
        tool_filter_mode="oracle-training-only",
    )
    if (
        prediction["tool_calls"] != env.get_tool_calls()
        or prediction["state_hash"] != env.get_state_hash()
    ):
        raise ValueError("Prediction does not match actual environment")
    return {
        "id": task["source_id"],
        "trial": task["trial"],
        "seed": task["seed"],
        "prediction": prediction,
        "trace": trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest, tasks, catalog = verify_bundle(args.bundle)
    if platform.system() != "Linux" or not Path("/kaggle").is_dir():
        raise RuntimeError("Model generation is authorized on Kaggle only")
    if args.output.exists():
        raise ValueError("Preserve existing generation outputs")
    import numpy as np
    import torch
    from fla_conv_runtime import install_fla_convolution

    from lifemate.backends import TransformersBackend
    from lifemate.cuda_cache import CudaPrefixCache

    if torch.cuda.device_count() != 2 or any(
        "T4" not in torch.cuda.get_device_name(i) for i in range(2)
    ):
        raise ValueError("Require Kaggle T4 x2")
    model = locate_model(args.input_root, manifest["model"])
    convolution = install_fla_convolution()
    backend = TransformersBackend(
        str(model),
        context_limit=16384,
        cuda_attention="memory-efficient",
        precision="float16",
    )
    backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
    warmup_seconds = warmup_generation(backend)
    backend.model = SamplingModel(backend.model)
    root = args.bundle / "data"
    runtime = load_runtime(root, "train")
    bank = FewShotBank(args.bundle / "bank", args.bundle / "splits.json")
    args.output.mkdir(parents=True)
    started = time.monotonic()
    record = {
        "job": manifest["job"],
        "status": "running",
        "started_at": timestamp(),
        "bundle_sha256": digest(args.bundle / "generation.json"),
        "model": manifest["model"],
        "sampling": manifest["sampling"],
        "runtime_profile": RUNTIME_PROFILE,
        "convolution_audit": convolution,
        "synthetic_warmup_seconds": warmup_seconds,
        "timeout": 30,
        "tasks": len(tasks),
        "completed_tasks": 0,
        "runtime": {
            name: importlib.metadata.version(name)
            for name in (
                "torch",
                "transformers",
                "accelerate",
                "safetensors",
                "huggingface-hub",
                "flash-linear-attention",
                "fla-core",
            )
        },
        "gpu": [torch.cuda.get_device_name(i) for i in range(2)],
        "scope": "TRAIN generation only; no remote gold scorer or quality claim",
    }
    atomic_json(args.output / "run.json", record)
    try:
        with (args.output / "rollouts.jsonl").open("x") as handle:
            for task in tasks:
                if time.monotonic() - started > manifest["wall_seconds"] - 60:
                    raise TimeoutError("Generation shard wall budget exhausted")
                random.seed(task["seed"])
                np.random.seed(task["seed"])
                torch.manual_seed(task["seed"])
                torch.cuda.manual_seed_all(task["seed"])
                result = generate_task(task, root, runtime, catalog, backend, bank)
                handle.write(json.dumps(result, ensure_ascii=False) + "\n")
                handle.flush()
                record["completed_tasks"] += 1
                atomic_json(args.output / "run.json", record)
                print(
                    json.dumps(
                        {"completed": record["completed_tasks"], "tasks": len(tasks)}
                    ),
                    flush=True,
                )
        record.update(
            status="complete", rollouts_sha256=digest(args.output / "rollouts.jsonl")
        )
    except BaseException as exc:
        record.update(status="failed", error_type=type(exc).__name__)
        raise
    finally:
        record.update(
            finished_at=timestamp(), elapsed_seconds=time.monotonic() - started
        )
        atomic_json(args.output / "run.json", record)


if __name__ == "__main__":
    main()
