"""Measure sample-local prefix reuse on the retained I08 train-only panel."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from submission_runtime import HardWatchdog, run_guarded_samples
from v20_g0_cuda import FittedGoldSample
from v208_merge_probe import MergeProbeSample

from lifemate.cuda_cache import CudaPrefixCache
from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


class CachedProbeSample(FittedGoldSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        if self.tensor_count >= 5_000_000_000:
            raise ValueError("Actual LLM tensors must remain below 5B")


class MergedCachedProbeSample(MergeProbeSample):
    def __init__(self, settings):
        if settings.get("merge") is not True:
            raise ValueError("The interaction arm requires the measured I08 merge")
        super().__init__(settings)
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)


def cache_verdict(ids, panels, traces, *, baseline="unmerged"):
    """Local quality scoring is required; faster wrong answers cannot pass."""
    if len(ids) != 20 or len(set(ids)) != 20:
        raise ValueError("Require the original twenty unique train sources")
    if baseline not in ("unmerged", "merged"):
        raise ValueError("Require a retained I08 baseline")
    if set(panels) != set(traces) or set(panels) != {baseline, "cached"}:
        raise ValueError("Evidence must contain exactly the selected pair")
    medians, errors, timeouts = {}, {}, {}
    for arm in (baseline, "cached"):
        rows, panel = traces[arm], panels[arm]
        if [row["id"] for row in rows] != ids:
            raise ValueError("Incomplete or reordered paired evidence")
        durations = [row["elapsed_seconds"] for row in rows]
        if not all(math.isfinite(x) and x >= 0 for x in durations):
            raise ValueError("Invalid measured runtime")
        if not (
            panel["complete"]
            and math.isfinite(panel["score"])
            and 0 <= panel["score"] <= 100
        ):
            raise ValueError("Require complete locally scored train evidence")
        medians[arm] = statistics.median(durations)
        errors[arm] = sum(bool(row.get("execution_error")) for row in rows)
        timeouts[arm] = sum(bool(row.get("timed_out")) for row in rows)
    if medians[baseline] <= 0:
        raise ValueError("Invalid baseline duration")
    cached_samples = sum(
        any(event.get("cached_prompt_tokens", 0) for event in row.get("trace", []))
        for row in traces["cached"]
    )
    passed = (
        not errors["cached"]
        and panels["cached"]["score"] >= panels[baseline]["score"]
        and medians["cached"] <= 0.9 * medians[baseline]
        and timeouts["cached"] <= timeouts[baseline]
    )
    return {
        "status": "PASS_CACHE_PILOT" if passed else "FAIL_CACHE_PILOT",
        "baseline": baseline,
        "samples_per_arm": 20,
        "train20_score": {arm: panels[arm]["score"] for arm in panels},
        "median_seconds": medians,
        "execution_errors": errors,
        "timeouts": timeouts,
        "samples_with_cache_reuse": cached_samples,
        "promotion": False,
        "changes_running_gate_stack": False,
    }


def run(bundle, base, adapter, output):
    config = json.loads((bundle / "config.json").read_text())
    evaluation = bundle / "evaluation"
    eval_config = json.loads((evaluation / "config.json").read_text())
    ids = config["probe_ids"]
    if not (
        config["initiative"] in ("I09", "I10")
        and config["training"] is False
        and len(ids) == len(set(ids)) == 20
        and set(ids) <= set(eval_config["panels"]["train100"])
    ):
        raise ValueError("Require the approved train-only cache probe")
    controller = config["controller"]
    if not (
        controller["timeout"] == 30
        and controller["max_tokens"] == 256
        and controller["context_limit"] == 16384
        and controller["controller"] == "native"
        and controller["fewshot_token_budget"] == 0
    ):
        raise ValueError("The cache probe changed the fixed runtime")
    rows = read_jsonl(evaluation / "data/train/train.jsonl")
    if [row["id"] for row in rows] != ids or any(
        set(row) - {"id", "context", "history", "audio_text"} for row in rows
    ):
        raise ValueError("Changed source order or nonvisible inference fields")
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(evaluation / "data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": controller,
        "initial_state_hashes": eval_config["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
    }
    merged = config["initiative"] == "I10"
    if merged:
        settings.update(
            merge=True,
            startup_receipt=str(output / "cached-startup.jsonl"),
        )
    watchdog = HardWatchdog(
        MergedCachedProbeSample if merged else CachedProbeSample,
        settings,
        startup=600,
    )
    with RunStore(
        output / "cached.jsonl",
        {
            "panel": "train20",
            "arm": "cached",
            "status": "running",
            "cache": {"exact_boundary": True, "chunk_size": 512},
            "inference_transform": "untied-merge-i08" if merged else "unmerged",
        },
        ids,
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, output / "cached-attempts")
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )
    atomic_json(
        output / "report.json",
        {"status": "AWAIT_LOCAL_PAIRED_SCORE", "samples": 20, "promotion": False},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
