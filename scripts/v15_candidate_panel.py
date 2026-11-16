"""Input-only epoch rollout evaluation; all scoring remains on the local host."""

import argparse
import json
from pathlib import Path

from kaggle_inputs import verify_files
from p11_mmr_quota import MMRQuotaBank
from submission_runtime import HardWatchdog, run_guarded_samples
from v15_panel import RUNTIME, PanelSample, digest, validate_panel_membership

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore


def verify_input(bundle):
    from v15_train_core import validate_rows

    cfg = json.loads((bundle / "config.json").read_text())
    validate_rows(read_jsonl(bundle / "pairs.jsonl"), cfg)
    evaluation = cfg["evaluation"]
    data = bundle / "evaluation"
    original = json.loads((data / "original.json").read_text())
    rows = read_jsonl(data / "data/train/train.jsonl")
    validate_panel_membership(evaluation["panels"], original, rows)
    if (
        evaluation["runtime"] != RUNTIME
        or not set(evaluation["panels"]["T100"]) <= set(cfg["allowed_sources"])
        or set(evaluation["panels"]["H150"]) != set(cfg["heldout_sources"])
    ):
        raise ValueError("Controller or train/heldout eligibility changed")
    bank = MMRQuotaBank(data / "fewshot", data / "original.json")
    if evaluation["bank_pin"] != bank.pin or set(cfg["heldout_sources"]) & {
        r["id"] for r in bank.examples
    }:
        raise ValueError("Heldout demo leakage or bank changed")
    return cfg


def infer(bundle, model, panel, output, cpu2=False):
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    data = bundle / "evaluation"
    evaluation = cfg["evaluation"]
    if output.exists() or panel not in evaluation["panels"]:
        raise ValueError("Use a fresh output for a frozen gold panel")
    exported = None
    if not cpu2:
        import importlib.metadata

        import torch

        if not torch.cuda.is_available() or torch.cuda.get_device_name(0) != "Tesla T4":
            raise ValueError("Require Kaggle T4 for candidate controls")
        if importlib.metadata.version("transformers") != "5.13.0":
            raise ValueError("Inference runtime changed")
        exported = json.loads((model / "run.json").read_text())
        if (
            exported["status"] != "export-complete"
            or exported["bundle_sha256"] != digest(bundle / "research-manifest.json")
            or exported["train_id"] != cfg["id"]
            or exported["retrieval"] != cfg["retrieval"]
        ):
            raise ValueError("Candidate does not match training provenance")
        for name, expected in exported["files_sha256"].items():
            if digest(model / name) != expected:
                raise ValueError("Candidate export bytes changed")
    ids = evaluation["panels"][panel][:2] if cpu2 else evaluation["panels"][panel]
    indexed = {r["id"]: r for r in read_jsonl(data / "data/train/train.jsonl")}
    settings = {
        "root": str(data / "data"),
        "model": str(model),
        "config": evaluation["runtime"],
        "cuda_dtype": "float16",
        "cuda_attention": "memory-efficient",
        "cpu2": cpu2,
        "initial_state_hashes": evaluation["initial_state_hashes"],
        "fewshot": {
            "directory": str(data / "fewshot"),
            "original_manifest": str(data / "original.json"),
        }
        if cfg["retrieval"] == "mmr_quota"
        else None,
    }
    meta = {
        "id": cfg["id"] + "-" + panel,
        "panel": panel,
        "samples": len(ids),
        "config": evaluation["runtime"],
        "retrieval": cfg["retrieval"],
        "status": "running",
        "input_manifest_sha256": digest(bundle / "research-manifest.json"),
        "model_export_sha256": digest(model / "run.json") if exported else None,
        "epoch": exported["epoch"] if exported else None,
        "mode": "CPU2-no-model" if cpu2 else "Kaggle-T4-FP16-gold",
    }
    watchdog = HardWatchdog(PanelSample, settings)
    with RunStore(output, meta, ids, resume=False) as store:
        run_guarded_samples(
            [indexed[sid] for sid in ids],
            store,
            watchdog,
            output.with_suffix(".watchdog"),
            check_first=2,
        )
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "model", "output"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--panel", choices=("T100", "H150"), required=True)
    p.add_argument("--cpu2", action="store_true")
    args = p.parse_args()
    infer(args.bundle, args.model, args.panel, args.output, args.cpu2)
