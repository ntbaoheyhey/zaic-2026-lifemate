"""Warm-start the paired I17 pilot and emit inference-only train45/H50 evidence."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from v2010_preference import recipe

from lifemate.data import read_jsonl


def run(stage, work, plan, deadline, env):
    from v208_fit import bounded
    from v208_g1_eval_worker import locate_training

    bundle = stage / "bundle"
    cfg = json.loads((bundle / "config.json").read_text())
    recipe(cfg, read_jsonl(bundle / "training.jsonl"))
    spec = cfg["warm_start_spec"]
    retained = locate_training(
        "/kaggle/input", spec, flat_destination=stage / "warm-start"
    )
    cfg["warm_start_directory"] = str(retained / spec["adapter_directory"])
    (bundle / "config.json").write_text(json.dumps(cfg))
    env = dict(
        env,
        CUDA_VISIBLE_DEVICES="0",
        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
    )
    seconds = min(plan["training_seconds"], deadline - time.monotonic() - 3500)
    if seconds < 180:
        raise TimeoutError("Setup consumed the registered training allowance")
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
        work / "training.log",
        env,
        deadline - 3500,
    )
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v2010_preference_runtime.py"),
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

    from lifemate.run_io import RunStore

    config = json.loads((bundle / "config.json").read_text())
    training = read_jsonl(bundle / "training.jsonl")
    recipe(config, training)
    evaluation = bundle / "evaluation"
    ec = json.loads((evaluation / "config.json").read_text())
    parents = {r["parent_id"] for r in training}
    if not (
        set(ec["panels"]) == {"train45", "h50"}
        and len(ec["panels"]["train45"]) == 45
        and set(ec["panels"]["train45"]) == parents
        and len(ec["panels"]["h50"]) == len(set(ec["panels"]["h50"])) == 50
        and set(ec["panels"]["h50"]) <= set(config["excluded_ancestry"])
    ):
        raise ValueError("Registered train45 or clean H50 panel changed")
    indexed = {r["id"]: r for r in read_jsonl(evaluation / "data/train/train.jsonl")}
    if set(indexed) != parents | set(ec["panels"]["h50"]) or any(
        set(r) - {"id", "context", "history", "audio_text"} for r in indexed.values()
    ):
        raise ValueError("Evaluation must contain only the exact visible inputs")
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(evaluation / "data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": config["controller"],
        "initial_state_hashes": ec["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "merge": True,
        "startup_receipt": str(output / "startup.jsonl"),
    }
    watchdog = HardWatchdog(MergedCachedProbeSample, settings, startup=600)
    try:
        watchdog.start()
        for panel in ("train45", "h50"):
            ids = ec["panels"][panel]
            with RunStore(
                output / (panel + ".jsonl"),
                {"panel": panel, "status": "running"},
                ids,
                resume=False,
            ) as store:
                run_guarded_samples(
                    [indexed[sid] for sid in ids],
                    store,
                    watchdog,
                    output / (panel + "-attempts"),
                )
                store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
