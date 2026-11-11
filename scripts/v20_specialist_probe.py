"""Measure an unmodified specialist on the fixed H50 panel with native tools."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore


def panel_rows(bundle):
    config = json.loads((bundle / "config.json").read_text())
    ids = config["panels"]["h50"]
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    indexed = {row["id"]: row for row in rows}
    if (
        len(ids) != 50
        or len(set(ids)) != 50
        or len(rows) != 50
        or set(indexed) != set(ids)
    ):
        raise ValueError("Require exactly the complete frozen H50 panel")
    allowed = {"id", "context", "history", "audio_text"}
    if any(set(row) - allowed for row in rows):
        raise ValueError("Only visible gold-text evaluation inputs are allowed")
    if set(config["initial_state_hashes"]) != set(ids):
        raise ValueError("Initial-state pins differ from the panel")
    return [indexed[sid] for sid in ids], config


class SpecialistSample(CudaSubmissionSample):
    def __init__(self, settings):
        super().__init__(settings)
        # Some exported training checkpoints disable cache in config.json.
        # Match the cache-enabled inference used by the fitted G0 sample.
        self.backend.model.config.use_cache = True
        self.backend.model.generation_config.use_cache = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    rows, manifest = panel_rows(args.bundle)
    controller = manifest["controller"]
    if not (
        controller["timeout"] == 30
        and controller["max_tokens"] == 256
        and controller["context_limit"] == 16384
        and controller["controller"] == "native"
        and controller["fewshot_token_budget"] == 0
    ):
        raise ValueError("Specialist probe must preserve its registered runtime")
    rows = rows[args.shard :: 2]
    settings = {
        "root": str(args.bundle / "data"),
        "split": "train",
        "model": str(args.base),
        "config": controller,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
    }
    args.output.mkdir(parents=True, exist_ok=False)
    watchdog = HardWatchdog(SpecialistSample, settings, startup=600)
    with RunStore(
        args.output / "h50.jsonl",
        {
            "panel": "h50",
            "mode": "gold",
            "stack": "FP16 specialist",
            "status": "running",
        },
        [row["id"] for row in rows],
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, args.output / "h50-attempts")
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    main()
