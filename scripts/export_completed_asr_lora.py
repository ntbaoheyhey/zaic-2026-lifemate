"""Recover a completed ASR adapter after generation-config export failure.

No training or dataset inference is performed. Base files are pinned and hashed;
the completed training checkpoint is retained unchanged.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def completed_checkpoint(result):
    record = read(result / "run.json")
    latest = (result / record["checkpoint"]).resolve()
    if latest.parent != result.resolve():
        raise ValueError("Checkpoint path escapes result directory")
    state = read(latest / "trainer_state.json")
    finished = state["global_step"] == state["max_steps"] and state["epoch"] >= 1
    if not finished and record.get("status") != "complete":
        raise ValueError("Training has not completed its declared epoch")
    if read(latest / "lifemate-provenance.json") != record["provenance"]:
        raise ValueError("Checkpoint and training provenance differ")
    checkpoint = result / Path(state["best_model_checkpoint"]).name
    selected = read(checkpoint / "trainer_state.json")
    if (
        checkpoint.resolve().parent != result.resolve()
        or read(checkpoint / "lifemate-provenance.json") != record["provenance"]
        or selected["global_step"] > state["global_step"]
        or Path(selected["best_model_checkpoint"]).name != checkpoint.name
        or selected.get("best_metric") != state.get("best_metric")
        or not math.isfinite(state.get("best_metric", float("nan")))
    ):
        raise ValueError("Selected heldout checkpoint differs from training")
    if not (checkpoint / "adapter_model.safetensors").is_file():
        raise ValueError("Missing adapter tensors")
    return record, state, checkpoint


def normalize_generation(config):
    """Preserve greedy decoding while dropping inactive sampling settings."""
    if config.do_sample:
        raise ValueError("The selected ASR runtime must remain greedy")
    for name in ("temperature", "top_p", "top_k", "typical_p", "min_p"):
        if hasattr(config, name):
            setattr(config, name, None)
    config.validate(strict=True)


def export(args):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM, AutoProcessor

    if args.output.exists():
        raise ValueError("Use a new output; never overwrite an earlier artifact")
    record, state, checkpoint = completed_checkpoint(args.result)
    registry = read(args.registry)
    entry = registry["qwen3-asr"]
    pin = read(args.base / "download-manifest.json")
    if (
        pin["repo_id"] != entry["base_model"]
        or pin["revision"] != entry["base_revision"]
        or pin.get("conversion") != "original-ASR-to-native-Transformers-v1"
        or pin["converter_sha256"]
        != digest(args.training_payload / "scripts/prepare_asr_hf.py")
    ):
        raise ValueError("Base revision or native converter differs from training")
    for name, expected in pin["files_sha256"].items():
        if digest(args.base / name) != expected:
            raise ValueError("Native base bytes differ from their manifest")
    data_manifest = args.training_payload / "training-data/manifest.json"
    if digest(data_manifest) != record["provenance"]["data_manifest_sha256"]:
        raise ValueError("Training data provenance changed")
    if (
        digest(args.training_payload / "scripts/train_asr_lora_cuda.py")
        != record["provenance"]["trainer_sha256"]
    ):
        raise ValueError("Training source provenance changed")
    torch.set_num_threads(4)
    base = AutoModelForMultimodalLM.from_pretrained(
        args.base,
        dtype=torch.float16,
        local_files_only=True,
        trust_remote_code=False,
        device_map="cpu",
    )
    count = sum(p.numel() for p in base.parameters())
    if count != record["base_parameters"]:
        raise ValueError("Native base parameter count differs from training")
    model = PeftModel.from_pretrained(base, checkpoint, is_trainable=False)
    # PEFT safe_merge casts the delta before adding to the base's storage dtype.
    checks = []
    for name, layer in model.named_modules():
        if hasattr(layer, "lora_A") and "default" in layer.lora_A:
            base_weight = layer.get_base_layer().weight
            delta = layer.get_delta_weight("default")
            expected = base_weight.detach().clone() + delta.to(base_weight.dtype)
            if not torch.isfinite(expected).all():
                raise ValueError("Nonfinite merged adapter tensor")
            checks.append((name, expected))
    if not checks:
        raise ValueError("Adapter contains no mergeable LoRA layers")
    model.eval()
    merged = model.merge_and_unload(safe_merge=True)
    parameters = dict(merged.named_parameters())
    for name, expected in checks:
        key = name.removeprefix("base_model.model.") + ".weight"
        if key not in parameters or not torch.equal(parameters[key], expected):
            raise ValueError("Merged tensor differs from base plus LoRA delta")
    normalize_generation(merged.generation_config)
    processor = AutoProcessor.from_pretrained(args.base, local_files_only=True)
    processor.tokenizer.padding_side = "left"
    args.output.mkdir(parents=True)
    merged.save_pretrained(args.output, safe_serialization=True)
    processor.save_pretrained(args.output)
    total = count + registry["qwen3.5-4b"]["base_parameter_count"] + 16232448
    if total >= 6_000_000_000:
        raise ValueError("Combined LLM/ASR/adapter budget exceeded")
    summary = {
        "status": "export-complete",
        "training_completed": True,
        "training_steps": state["global_step"],
        "selected_checkpoint": checkpoint.name,
        "selected_checkpoint_sha256": {
            name: digest(checkpoint / name)
            for name in (
                "adapter_model.safetensors",
                "adapter_config.json",
                "trainer_state.json",
                "lifemate-provenance.json",
            )
        },
        "epochs": state["epoch"],
        "best_loss": state["best_metric"],
        "quality_measured": False,
        "base_model": entry["base_model"],
        "base_revision": entry["base_revision"],
        "base_parameters": count,
        "adapter_parameters": record["adapter_parameters"],
        "merged_layers_verified": len(checks),
        "combined_bound": total,
        "training_model_manifest_sha256": record["provenance"]["model_manifest_sha256"],
        "local_equivalent_base_manifest_sha256": digest(
            args.base / "download-manifest.json"
        ),
        "native_converter_sha256": pin["converter_sha256"],
        "source_tensor_sha256": pin["source_sha256"]["model.safetensors"],
        "adapter_sha256": digest(checkpoint / "adapter_model.safetensors"),
        "exporter_sha256": digest(__file__),
        "generation_fix": "Remove inactive sampling settings; preserve greedy decoding",
        "files_sha256": {
            p.name: digest(p) for p in args.output.iterdir() if p.is_file()
        },
    }
    (args.output / "run.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "status",
                    "training_steps",
                    "best_loss",
                    "merged_layers_verified",
                ]
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "result", "training-payload", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    export(parser.parse_args())
