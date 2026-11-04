"""Merge the heldout-selected QLoRA into its original pinned CPU base."""

import argparse
import json
import math
import shutil
from pathlib import Path

from autopilot_state import now
from count_model_tensors import read_headers
from export_completed_asr_lora import normalize_generation
from prepare_p2_llm_continuation import digest, verified_best

from lifemate.run_io import atomic_json


def read(path):
    return json.loads(Path(path).read_text())


def verify_selection_history(progress):
    """Bind the chosen checkpoint to the earliest minimum heldout evaluation."""
    history = progress.get("evaluation_history", [])
    if not history:
        raise ValueError("Selected checkpoint has no heldout evaluation history")
    previous = 0
    previous_attempt = 0
    for item in history:
        step, attempt, loss = item.get("step"), item.get("attempt"), item.get("loss")
        if (
            type(step) is not int
            or type(attempt) is not int
            or not previous < step <= progress["optimizer_updates"]
            or not previous_attempt < attempt <= progress["step"]
            or attempt < step
            or isinstance(loss, bool)
            or not isinstance(loss, (int, float))
            or not math.isfinite(loss)
            or loss < 0
        ):
            raise ValueError("Invalid heldout evaluation history")
        previous, previous_attempt = step, attempt
    chosen = min(history, key=lambda item: item["loss"])
    if (
        chosen["loss"] != progress["best_loss"]
        or f"checkpoint-{chosen['attempt']:06d}" != progress["best_checkpoint"]
    ):
        raise ValueError("Selected checkpoint is not the earliest heldout minimum")
    return chosen


def selected_checkpoint(result, bundle):
    record = read(result / "run.json")
    latest = (result / record["checkpoint"]).resolve()
    if latest.parent != result.resolve():
        raise ValueError("Checkpoint path escapes result directory")
    saved = read(latest / "progress.json")
    if saved["provenance"] != record["provenance"]:
        raise ValueError("Checkpoint provenance differs from training")
    name, hashes = verified_best(result, latest)
    if name is None:
        raise ValueError(
            "No heldout-selected checkpoint; training smoke is insufficient"
        )
    progress = saved["progress"]
    if not math.isfinite(progress["best_loss"]):
        raise ValueError("Nonfinite heldout loss")
    chosen = verify_selection_history(progress)
    selected_progress = read(result / name / "progress.json")["progress"]
    if (
        selected_progress["optimizer_updates"] != chosen["step"]
        or selected_progress["step"] != chosen["attempt"]
        or verify_selection_history(selected_progress) != chosen
    ):
        raise ValueError("Selected checkpoint boundary differs from heldout history")
    observed = record.get("progress", progress)
    if any(
        observed.get(k) != progress.get(k) for k in ("best_checkpoint", "best_loss")
    ):
        raise ValueError("Recorded selected checkpoint differs from saved boundary")
    manifest = read(bundle / "manifest.json")
    if manifest != record["provenance"]["bundle"]:
        raise ValueError("Training bundle provenance mismatch")
    for file, expected in manifest["files_sha256"].items():
        if Path(file).name != file or digest(bundle / file) != expected:
            raise ValueError("Training bundle bytes differ")
    return record, result / name, hashes


def verify_base(base, record, allowed):
    pin = read(base / "download-manifest.json")
    model = record["provenance"]["config"]["model"]
    if (pin.get("repo_id"), pin.get("revision")) != (
        allowed["base_model"],
        allowed["base_revision"],
    ) or (model["repo_id"], model["revision"]) != (
        allowed["base_model"],
        allowed["base_revision"],
    ):
        raise ValueError("Base revision differs from allowlist or training")
    config = read(base / "config.json")
    if config.get("model_type") != "qwen3_5" or any(
        config.get(k) for k in ("quantization", "quantization_config")
    ):
        raise ValueError("Require the original unquantized Qwen3.5 base")
    expected = record["provenance"]["model_files"]
    weights = {p.name for p in base.glob("*.safetensors")}
    if weights != {name for name in expected if name.endswith(".safetensors")}:
        raise ValueError("Original weight inventory differs from training")
    for name, value in expected.items():
        if Path(name).name != name:
            raise ValueError("Unexpected model file path")
        # Download manifests may differ in formatting; the equivalent pin above
        # and every actual model/tokenizer file below must match the training job.
        if name != "download-manifest.json" and digest(base / name) != value:
            raise ValueError("Original base bytes differ from training")
    return pin


def merge_verified(model, checkpoint, expected_layers):
    import hashlib

    import torch
    from peft import get_peft_model_state_dict
    from safetensors.torch import load_file

    def fingerprint(tensor):
        data = tensor.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes()
        return hashlib.sha256(data).hexdigest()

    stored = load_file(str(checkpoint / "adapter_model.safetensors"))
    loaded = get_peft_model_state_dict(model)
    if stored.keys() != loaded.keys() or any(
        not torch.equal(stored[k], loaded[k].cpu()) for k in stored
    ):
        raise ValueError("Adapter tensors were not loaded exactly")
    checks = {}
    for name, layer in model.named_modules():
        if hasattr(layer, "lora_A") and "default" in layer.lora_A:
            weight = layer.get_base_layer().weight
            delta = layer.get_delta_weight("default").to(weight.dtype)
            expected = weight.detach() + delta
            if not torch.isfinite(expected).all():
                raise ValueError("Nonfinite merged adapter tensor")
            key = name.removeprefix("base_model.model.") + ".weight"
            checks[key] = fingerprint(expected)
    if len(checks) != expected_layers or not checks:
        raise ValueError("Merged layer count differs from the audited training job")
    merged = model.merge_and_unload(safe_merge=True)
    parameters = dict(merged.named_parameters())
    if any(
        k not in parameters or fingerprint(parameters[k]) != h
        for k, h in checks.items()
    ):
        raise ValueError("Merged tensor differs from original base plus LoRA delta")
    return merged, checks


def export(args):
    if args.output.exists():
        raise ValueError("Use a fresh merged output directory")
    registry = read(args.registry)
    record, checkpoint, hashes = selected_checkpoint(args.result, args.bundle)
    pin = verify_base(args.base, record, registry["qwen3.5-4b"])
    adapter = read(checkpoint / "adapter_config.json")
    if (
        adapter.get("peft_type") != "LORA"
        or adapter.get("bias") != "none"
        or any(adapter.get(k) for k in ("use_dora", "modules_to_save", "lora_bias"))
    ):
        raise ValueError("Only the audited standard linear LoRA is supported")
    import torch
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM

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
        raise ValueError("Original parameter count differs from training")
    model = PeftModel.from_pretrained(base, checkpoint, is_trainable=False)
    merged, checks = merge_verified(
        model, checkpoint, record["provenance"]["config"]["expected_modules"]
    )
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
    elements = sum(math.prod(t["shape"]) for t in tensors.values())
    combined = elements + registry["qwen3-asr"]["base_parameter_count"]
    if elements >= 5_000_000_000 or combined >= 6_000_000_000:
        raise ValueError("Merged tensor count exceeds inference parameter limits")
    progress = read(checkpoint / "progress.json")["progress"]
    result = {
        "status": "export-complete",
        "created": now(),
        "quality_measured": False,
        "base_model": pin["repo_id"],
        "base_revision": pin["revision"],
        "base_parameters": count,
        "saved_tensor_elements": elements,
        "combined_with_declared_asr": combined,
        "checkpoint": checkpoint.name,
        "best_loss": progress["best_loss"],
        "optimizer_updates": progress["optimizer_updates"],
        "training_run_sha256": digest(args.result / "run.json"),
        "bundle_manifest_sha256": digest(args.bundle / "manifest.json"),
        "checkpoint_sha256": hashes,
        "merged_layers_verified": len(checks),
        "merged_layer_sha256": checks,
        "exporter_sha256": digest(__file__),
        "method": "Original pinned base on CPU FP16; exact adapter load, PEFT safe_merge, verify every adapted layer against original base plus cast LoRA delta.",
        "files_sha256": {
            p.name: digest(p) for p in args.output.iterdir() if p.is_file()
        },
    }
    atomic_json(args.output / "run.json", result)
    atomic_json(args.output / "download-manifest.json", {**pin, "conversion": result})
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "status",
                    "checkpoint",
                    "best_loss",
                    "merged_layers_verified",
                    "saved_tensor_elements",
                )
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("result", "bundle", "base", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    args = parser.parse_args()
    if any(p.is_absolute() for p in vars(args).values() if isinstance(p, Path)):
        parser.error("Use repository-relative paths")
    export(args)
