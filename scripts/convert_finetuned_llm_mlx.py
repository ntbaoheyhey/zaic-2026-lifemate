"""Convert a verified merged Qwen3.5 LLM to the BEST control's MLX 4-bit format."""

import argparse
import json
from pathlib import Path

from autopilot_state import now
from count_model_tensors import audit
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
    logical = converted["unpacked_weight_and_other_elements"]
    llm = converted["conservative_elements_including_auxiliary"]
    asr = audit(args.asr_control)["conservative_elements_including_auxiliary"]
    if (
        logical != control["unpacked_weight_and_other_elements"]
        or converted["quantization"] != quant
        or llm >= 5_000_000_000
        or llm + asr >= 6_000_000_000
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
