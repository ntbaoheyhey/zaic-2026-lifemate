"""Export an epoch boundary for rollout evaluation, without loss-based selection."""

import argparse
import json
import math
import shutil
from pathlib import Path

from count_model_tensors import read_headers
from export_completed_asr_lora import normalize_generation
from export_selected_llm_lora import merge_verified
from kaggle_inputs import verify_files
from p2_train_lora_cuda import digest
from v15_train_core import validate_config, validate_progress
from v15_train_cuda import verify_checkpoint

from lifemate.run_io import atomic_json, timestamp


def export(args):
    verify_files(args.bundle, "research-manifest.json")
    config = json.loads((args.bundle / "config.json").read_text())
    validate_config(config)
    record = json.loads((args.result / "run.json").read_text())
    checkpoint = args.result / record["checkpoint"]
    if checkpoint.resolve().parent != args.result.resolve() or args.output.exists():
        raise ValueError("Require a safe epoch checkpoint and fresh export")
    provenance = record["provenance"]
    if provenance["bundle_sha256"] != digest(args.bundle / "research-manifest.json"):
        raise ValueError("Training bundle changed")
    progress = verify_checkpoint(checkpoint, provenance)
    validate_progress(
        progress, config["expected_pairs"], config["accumulation"], config["epochs"]
    )
    if (
        record["status"] != "epoch-complete"
        or progress["cursor"] != 0
        or progress["epoch"] < 1
    ):
        raise ValueError("Only complete epochs may enter checkpoint selection")
    pin = json.loads((args.base / "download-manifest.json").read_text())
    if any(pin[k] != config["model"][k] for k in ("repo_id", "revision")):
        raise ValueError("Base revision differs")
    if any(
        digest(args.base / name) != sha
        for name, sha in provenance["base_sha256"].items()
    ):
        raise ValueError("Base bytes differ from training")
    import torch
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM

    torch.set_num_threads(4)
    base = AutoModelForMultimodalLM.from_pretrained(
        args.base,
        dtype=torch.float16,
        device_map="cpu",
        local_files_only=True,
        trust_remote_code=False,
    )
    if sum(p.numel() for p in base.parameters()) != config["expected_base_parameters"]:
        raise ValueError("Base parameter count differs")
    model = PeftModel.from_pretrained(base, checkpoint, is_trainable=False)
    merged, checks = merge_verified(model, checkpoint, config["expected_modules"])
    merged.eval()
    merged.config.use_cache = True
    normalize_generation(merged.generation_config)
    args.output.mkdir(parents=True)
    merged.save_pretrained(args.output, safe_serialization=True)
    for name in (
        "tokenizer.json",
        "tokenizer_config.json",
        "merges.txt",
        "vocab.json",
        "chat_template.jinja",
        "preprocessor_config.json",
        "video_preprocessor_config.json",
        "LICENSE",
        "README.md",
    ):
        if (args.base / name).is_file():
            shutil.copy2(args.base / name, args.output / name)
    tensors, _ = read_headers(args.output)
    count = sum(math.prod(t["shape"]) for t in tensors.values())
    if (
        count >= 5_000_000_000
        or count + config["asr_declared_parameters"] >= 6_000_000_000
    ):
        raise ValueError("Release tensor budget exceeded")
    exported = {
        "status": "export-complete",
        "created_at": timestamp(),
        "quality_measured": False,
        "train_id": config["id"],
        "epoch": progress["epoch"],
        "retrieval": config["retrieval"],
        "base_model": pin["repo_id"],
        "base_revision": pin["revision"],
        "bundle_sha256": provenance["bundle_sha256"],
        "epoch_checkpoint_sha256": digest(checkpoint / "progress.json"),
        "saved_tensor_elements": count,
        "combined_with_declared_asr": count + config["asr_declared_parameters"],
        "merged_layers_verified": len(checks),
        "merged_layer_sha256": checks,
        "files_sha256": {
            p.name: digest(p) for p in args.output.iterdir() if p.is_file()
        },
    }
    atomic_json(args.output / "run.json", exported)
    atomic_json(args.output / "download-manifest.json", {**pin, "conversion": exported})
    print(
        json.dumps(
            {
                k: exported[k]
                for k in (
                    "train_id",
                    "epoch",
                    "saved_tensor_elements",
                    "merged_layers_verified",
                )
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "base", "result", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    export(parser.parse_args())
