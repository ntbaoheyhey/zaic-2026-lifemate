"""Descriptive H50 gold rollout for the recovered R2, with the shipped watchdog."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from r2_adapter_audio import R2AudioSample
from submission_entrypoint import verify_package
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore


class R2GoldSample(R2AudioSample):
    def __call__(self, row, publish):
        result = CudaSubmissionSample.__call__(self, row, publish)
        result["trace"]["r2_receipt_digest"] = self.receipt_digest
        result["trace"]["r2_alpha"] = self.receipt["alpha"]
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "bundle", "training", "spec", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    package = verify_package(args.package)
    cfg = json.loads((args.bundle / "config.json").read_text())
    ids = cfg["panels"]["h50"]
    if len(ids) != 50 or len(set(ids)) != 50 or args.output.exists():
        raise ValueError("Require fresh frozen H50 output")
    indexed = {r["id"]: r for r in read_jsonl(args.bundle / "data/train/train.jsonl")}
    if any("label" in indexed[sid] or "final_state" in indexed[sid] for sid in ids):
        raise ValueError("Evaluation targets must stay on the local host")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    spec = json.loads(args.spec.read_text())
    settings = {
        "root": str(args.bundle / "data"),
        "split": "train",
        "model": str(args.package / package["model_directory"]),
        "asr_model": str(args.package / package["asr_directory"]),
        "config": package["config"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": cfg["initial_state_hashes"],
        "r2_training": str(args.training),
        "r2_base": str(args.package / package["model_directory"]),
        "r2_spec": spec,
        "r2_receipt": str(args.output.with_suffix(".adapter.json")),
    }
    watchdog = HardWatchdog(R2GoldSample, settings, startup=1200)
    meta = {
        "panel": "H50",
        "samples": 50,
        "alpha": spec["alpha"],
        "mode": "gold",
        "retrieval": "none",
        "status": "running",
    }
    with RunStore(args.output, meta, ids, resume=False) as store:
        run_guarded_samples(
            [indexed[sid] for sid in ids],
            store,
            watchdog,
            args.output.with_suffix(".watchdog"),
        )
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    main()
