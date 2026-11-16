"""A matched G1 prefix isolates the preregistered lower learning rate."""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json

AUTHORIZATION = "USER PRE-APPROVED v20.6"


def recipe(config, rows):
    expected = {
        "authorization": AUTHORIZATION,
        "initiative": "I13",
        "fit_arm": "I13-LR",
        "variant": "I13",
        "parallelism": "single",
        "supervision": "all",
        "compact_json": False,
        "lora_input_autocast": True,
        "epochs": 3,
        "rank": 64,
        "learning_rate": 5e-5,
        "hard_wall_seconds": 14400,
    }
    if any(config.get(k) != v for k, v in expected.items()):
        raise ValueError("I13 differs from the registered single-variable pilot")
    if config.get("model", {}).get("base_model") != "Qwen/Qwen3-4B-Instruct-2507":
        raise ValueError("I13 requires the original G1 base")
    if config.get("resume_directory"):
        raise ValueError("I13 starts from the same base initialization")
    parent = config["parent_source_ids"]
    if len(parent) != 3267 or len(set(parent)) != 3267:
        raise ValueError("I13 requires the complete frozen parent order")
    order = list(parent)
    random.Random(2026).shuffle(order)
    expected_ids = order[:1600]
    ids = [row["id"] for row in rows]
    if ids != expected_ids or config["source_ids"] != expected_ids:
        raise ValueError("I13 changed the exact matched prefix or its ordering")
    excluded = set(config["excluded_ancestry"])
    if any(row["id"] in excluded or row.get("parent_id") in excluded for row in rows):
        raise ValueError("Held-out ancestry entered I13")
    return {
        "epochs": 3,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "ordered_source_ids": expected_ids,
        "schedule_total_updates": len(parent) * 3,
    }


def run_pilot(stage, work, plan, deadline, env):
    from v208_fit import bounded

    bundle = stage / "bundle"
    config = json.loads((bundle / "config.json").read_text())
    recipe(config, read_jsonl(bundle / "training.jsonl"))
    if plan.get("initiative") != "I13" or plan["hard_wall_seconds"] != 14400:
        raise ValueError("I13 outer budget changed")
    env = dict(
        env,
        CUDA_VISIBLE_DEVICES="0",
        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
    )
    # Reserve 50*30s, up to600s model startup, and300s for process/receipt overhead.
    seconds = min(11800, deadline - time.monotonic() - 2400)
    if seconds < 120:
        raise TimeoutError("Setup consumed the I13 fitting budget")
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v20_g0_cuda.py"),
            "train",
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--output",
            str(work / "fit"),
            "--seconds",
            str(seconds),
        ],
        work / "training-001.log",
        env,
        deadline - 2400,
    )
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v208_lr_pilot.py"),
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--adapter",
            str(work / "fit/adapter"),
            "--output",
            str(work / "probe"),
        ],
        work / "probe.log",
        env,
        deadline,
    )


def evaluate(bundle, base, adapter, output):
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v208_cache_probe import MergedCachedProbeSample

    config = json.loads((bundle / "config.json").read_text())
    recipe(config, read_jsonl(bundle / "training.jsonl"))
    evaluation = bundle / "evaluation"
    inputs = json.loads((evaluation / "config.json").read_text())
    ids = inputs["panels"]["h50"]
    if (
        len(ids) != 50
        or len(set(ids)) != 50
        or not set(ids) <= set(config["excluded_ancestry"])
    ):
        raise ValueError("I13 requires the original clean H50")
    visible = {r["id"]: r for r in read_jsonl(evaluation / "data/train/train.jsonl")}
    rows = [visible[sid] for sid in ids]
    if any(set(r) - {"id", "context", "history", "audio_text"} for r in rows):
        raise ValueError("I13 evaluation received labels or nonvisible fields")
    controller = config["controller"]
    if any(
        controller.get(k) != v
        for k, v in {
            "timeout": 30,
            "context_limit": 16384,
            "max_tokens": 256,
            "controller": "native",
            "fewshot_token_budget": 0,
        }.items()
    ):
        raise ValueError("I13 changed the runtime contract")
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(evaluation / "data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": controller,
        "initial_state_hashes": inputs["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "merge": True,
        "startup_receipt": str(output / "startup.jsonl"),
    }
    watchdog = HardWatchdog(MergedCachedProbeSample, settings, startup=600)
    try:
        with RunStore(
            output / "h50.jsonl",
            {"panel": "h50", "status": "running"},
            ids,
            resume=False,
        ) as store:
            run_guarded_samples(rows, store, watchdog, output / "h50-attempts")
            store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()
    atomic_json(
        output / "report.json",
        {
            "status": "AWAIT_LOCAL_LOSS_AND_H50_SCORING",
            "samples": 50,
            "inference_transform": "untied-merge-cache-i10",
            "promotion": False,
            "long_run_authorized": False,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
