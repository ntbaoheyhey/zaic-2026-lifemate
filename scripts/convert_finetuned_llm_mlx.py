"""Convert a verified merged Qwen3.5 LLM to the BEST control's MLX 4-bit format."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from autopilot_state import now
from count_model_tensors import audit, read_headers
from export_selected_llm_lora import read
from prepare_p2_llm_continuation import digest

from lifemate.run_io import atomic_json


def verify_merged(source, allowed):
    record = read(source / "run.json")
    pin = read(source / "download-manifest.json")
    if (
        record.get("status") != "export-complete"
        or record.get("merged_layers_verified", 0) <= 0
        or record.get("base_model") != allowed["base_model"]
        or record.get("base_revision") != allowed["base_revision"]
        or pin.get("conversion") != record
    ):
        raise ValueError("Merged LLM lacks pinned, layer-verified provenance")
    files = record["files_sha256"]
    actual = {p.name for p in source.iterdir() if p.is_file()} - {
        "run.json",
        "download-manifest.json",
    }
    if actual != set(files) or any(digest(source / n) != h for n, h in files.items()):
        raise ValueError("Merged LLM files differ from export hashes")
    return pin, record


def text_tensor_inventory(directory):
    """Mirror Qwen3.5's standard MLX key/shape sanitization without loading weights."""
    config = read(directory / "config.json")
    quant = config.get("quantization", config.get("quantization_config", {}))
    tensors, _ = read_headers(directory)
    packed = {
        name
        for name, tensor in tensors.items()
        if tensor["dtype"] == "U32"
        and name.endswith(".weight")
        and name.removesuffix(".weight") + ".scales" in tensors
    }
    auxiliary = {
        name.removesuffix(".weight") + suffix
        for name in packed
        for suffix in (".scales", ".biases")
    }
    if packed:
        audit(directory)  # Validate all packing dimensions and quantization metadata.
    inventory, omitted, total = {}, 0, 0
    for name, tensor in tensors.items():
        if name in auxiliary:
            continue
        shape = list(tensor["shape"])
        if name in packed:
            shape[-1] *= 32 // quant["bits"]
        count = math.prod(shape)
        total += count
        if name.startswith(("model.visual.", "vision_tower.", "mtp.")):
            omitted += count
            continue
        if name.startswith("model.language_model."):
            name = name.replace("model.language_model.", "language_model.model.", 1)
        elif not name.startswith("language_model."):
            name = "language_model." + name
        if name.endswith("conv1d.weight") and len(shape) == 3 and shape[-1] != 1:
            shape = [shape[0], shape[2], shape[1]]
        if name in inventory:
            raise ValueError("Duplicate normalized language-model tensor")
        inventory[name] = shape
    if not inventory:
        raise ValueError("No language-model tensors")
    return inventory, {"total_parameters": total, "omitted_parameters": omitted}


def verify_text_conversion(source, converted, control):
    original, source_count = text_tensor_inventory(source)
    actual, converted_count = text_tensor_inventory(converted)
    reference, control_count = text_tensor_inventory(control)
    if actual != original or actual != reference:
        raise ValueError("Language-model tensor names or logical shapes differ")
    if converted_count["omitted_parameters"]:
        raise ValueError(
            "Standard MLX conversion must contain only runtime text tensors"
        )
    return {
        "tensor_count": len(actual),
        "text_parameters": sum(math.prod(shape) for shape in actual.values()),
        "source_parameters": source_count["total_parameters"],
        "source_excluded_parameters": source_count["omitted_parameters"],
        "control_excluded_parameters": control_count["omitted_parameters"],
        "inventory_sha256": hashlib.sha256(
            json.dumps(actual, sort_keys=True).encode()
        ).hexdigest(),
        "policy": "Standard Qwen3.5 text runtime excludes vision and unused MTP tensors; compare every remaining name and logical shape with FP16 source and control.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--control", type=Path, default=Path("models/qwen3.5-4b-4bit"))
    parser.add_argument(
        "--asr-control", type=Path, default=Path("models/qwen3-asr-0.6b-8bit")
    )
    args = parser.parse_args()
    if any(p.is_absolute() for p in vars(args).values()):
        parser.error("Use repository-relative paths")
    if args.output.exists():
        raise ValueError("Use a fresh MLX output directory")
    allowed = read("configs/models.json")["qwen3.5-4b"]
    pin, merged = verify_merged(args.source, allowed)
    control = audit(args.control)
    quant = control["quantization"]
    if quant["bits"] != 4 or quant.get("mode", "affine") != "affine":
        raise ValueError("Expected the audited affine 4-bit LLM control")
    import mlx.core as mx

    mx.set_default_device(mx.cpu)
    from mlx_lm.convert import convert

    convert(
        hf_path=str(args.source),
        mlx_path=str(args.output),
        quantize=True,
        q_group_size=quant["group_size"],
        q_bits=quant["bits"],
        q_mode="affine",
        dtype="float16",
        trust_remote_code=False,
    )
    atomic_json(args.output / "download-manifest.json", pin)
    converted = audit(args.output)
    inventory = verify_text_conversion(args.source, args.output, args.control)
    logical = converted["unpacked_weight_and_other_elements"]
    llm = converted["conservative_elements_including_auxiliary"]
    asr = audit(args.asr_control)["conservative_elements_including_auxiliary"]
    if (
        logical != inventory["text_parameters"]
        or inventory["source_parameters"] != merged["saved_tensor_elements"]
        or converted["quantization"] != quant
        or llm >= 5_000_000_000
        or llm + asr >= 6_000_000_000
        or merged["saved_tensor_elements"] >= 5_000_000_000
        or merged["saved_tensor_elements"] + asr >= 6_000_000_000
    ):
        raise ValueError(
            "Converted LLM inventory, quantization or parameter limit mismatch"
        )
    record = {
        "status": "completed",
        "created": now(),
        "quality_measured": False,
        "base_model": allowed["base_model"],
        "base_revision": allowed["base_revision"],
        "source_run_sha256": digest(args.source / "run.json"),
        "checkpoint_sha256": merged["checkpoint_sha256"],
        "output_tensor_elements": logical,
        "source_tensor_elements": merged["saved_tensor_elements"],
        "text_inventory": inventory,
        "conservative_llm": llm,
        "conservative_total": llm + asr,
        "quantization": quant,
        "converter_sha256": digest(__file__),
        "method": "mlx_lm standard Qwen3.5 sanitize; CPU-merged FP16 source; control-matched affine 4-bit.",
        "output_sha256": {
            p.name: digest(p)
            for p in args.output.iterdir()
            if p.is_file() and p.name != "download-manifest.json"
        },
    }
    atomic_json(args.output / "download-manifest.json", {**pin, "conversion": record})
    atomic_json(args.output / "run.json", record)
    print(
        json.dumps(
            {
                k: record[k]
                for k in ("status", "output_tensor_elements", "conservative_total")
            }
        )
    )


if __name__ == "__main__":
    main()
