"""Convert a verified merged native ASR back through the audited MLX converter."""

import argparse
import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

from autopilot_state import now
from convert_asr_mlx import verify_source
from count_model_tensors import audit, read_headers
from prepare_asr_hf import digest, native_name, span_digest

from lifemate.run_io import atomic_json


def original_name(name):
    for native, original in (
        ("model.multi_modal_projector.linear_1.", "thinker.audio_tower.proj1."),
        ("model.multi_modal_projector.linear_2.", "thinker.audio_tower.proj2."),
        ("model.audio_tower.", "thinker.audio_tower."),
        ("model.language_model.", "thinker.model."),
    ):
        if name.startswith(native):
            return original + name.removeprefix(native)
    raise ValueError("Unknown merged native ASR tensor")


def verify_merged(source, original, allowed):
    pin, _ = verify_source(original, allowed)
    record = json.loads((source / "run.json").read_text())
    if (
        record.get("status") != "export-complete"
        or not record.get("training_completed")
        or record.get("base_model") != allowed["base_model"]
        or record.get("base_revision") != allowed["base_revision"]
        or record.get("merged_layers_verified", 0) <= 0
    ):
        raise ValueError(
            "Merged ASR lacks completed, pinned, layer-verified provenance"
        )
    expected = record["files_sha256"]
    actual = {p.name for p in source.iterdir() if p.is_file() and p.name != "run.json"}
    if actual != set(expected) or any(
        digest(source / name) != value for name, value in expected.items()
    ):
        raise ValueError("Merged ASR files differ from export hashes")
    if digest(original / "model.safetensors") != record["source_tensor_sha256"]:
        raise ValueError("Original base tensor hash differs from training/export")
    old, _ = read_headers(original)
    tensors, files = read_headers(source)
    if len(files) != 1 or files[0]["file"] != "model.safetensors":
        raise ValueError("Expected a single merged ASR weight file")
    expected_names = {native_name(n) for n in old if n != "thinker.lm_head.weight"}
    if set(tensors) != expected_names:
        raise ValueError("Merged ASR layer inventory differs from original tied model")
    for name, spec in tensors.items():
        if spec["shape"] != old[original_name(name)]["shape"] or spec["dtype"] != "F16":
            raise ValueError("Merged ASR tensor shape/dtype mismatch")
    count = sum(math.prod(t["shape"]) for t in tensors.values())
    if count != record["base_parameters"]:
        raise ValueError("Merged ASR parameter count differs from export")
    return pin, record, count


def restore_names(source, target):
    """Change only header keys; verify the complete original tensor payload."""
    with source.open("rb") as handle:
        length = struct.unpack("<Q", handle.read(8))[0]
        header = json.loads(handle.read(length))
        renamed = {
            original_name(k) if k != "__metadata__" else k: v for k, v in header.items()
        }
        if len(renamed) != len(header):
            raise ValueError("Tensor renaming collision")
        raw = json.dumps(renamed, separators=(",", ":")).encode()
        raw += b" " * (-len(raw) % 8)
        with target.open("xb") as output:
            output.write(struct.pack("<Q", len(raw)))
            output.write(raw)
            shutil.copyfileobj(handle, output, 1024 * 1024)
    size = source.stat().st_size - 8 - length
    before = span_digest(source, 8 + length, size)
    if before != span_digest(target, 8 + len(raw), size):
        raise ValueError("Tensor payload changed while restoring original names")
    return before


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--source", type=Path, default=Path("models/p2-asr-ft-396-fp16-v5-02")
    )
    p.add_argument(
        "--original", type=Path, default=Path("models/hf-qwen3-asr-original")
    )
    p.add_argument("--control", type=Path, default=Path("models/qwen3-asr-0.6b-8bit"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--bits", type=int, choices=[8])
    args = p.parse_args()
    if any(v.is_absolute() for v in vars(args).values() if isinstance(v, Path)):
        p.error("Use repository-relative paths")
    if args.output.exists() or args.run_dir.exists():
        raise ValueError("Use fresh conversion output and run directory")
    registry = json.loads(Path("configs/models.json").read_text())
    allowed = registry["qwen3-asr"]
    pin, merged, count = verify_merged(args.source, args.original, allowed)
    control = json.loads((args.control / "config.json").read_text())
    quantization = control.get("quantization", control.get("quantization_config"))
    if args.bits and (
        quantization["bits"] != 8 or quantization.get("mode", "affine") != "affine"
    ):
        raise ValueError("Expected the audited affine 8-bit ASR control")
    record = {
        "kind": "fine-tuned-ASR-conversion",
        "status": "running",
        "created": now(),
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "source": str(args.source),
        "output": str(args.output),
        "base_model": allowed["base_model"],
        "base_revision": allowed["base_revision"],
        "license": allowed["license"],
        "release_date": allowed["base_release_date"],
        "source_run_sha256": digest(args.source / "run.json"),
        "source_sha256": merged["files_sha256"],
        "source_tensor_elements": count,
        "adapter_sha256": merged["adapter_sha256"],
        "method": "Restore original tensor names without changing payload; mlx_audio.convert, bf16, standard sanitize; optional control-matched affine 8-bit.",
        "quality_measured": False,
    }
    atomic_json(args.run_dir / "run.json", record)
    staging = args.run_dir / "original-format"
    staging.mkdir()
    for path in args.original.iterdir():
        if (
            path.is_file()
            and path.suffix in {".json", ".txt", ".jinja", ".md"}
            and path.name != "download-manifest.json"
        ):
            shutil.copy2(path, staging / path.name)
    record["restored_payload_sha256"] = restore_names(
        args.source / "model.safetensors", staging / "model.safetensors"
    )
    import mlx.core as mx

    mx.set_default_device(mx.cpu)
    from mlx_audio.convert import convert

    convert(
        hf_path=str(staging),
        mlx_path=str(args.output),
        model_domain="stt",
        dtype="bfloat16",
        quantize=bool(args.bits),
        q_bits=args.bits,
        q_group_size=quantization["group_size"] if args.bits else None,
    )
    atomic_json(args.output / "download-manifest.json", {**pin, "conversion": record})
    if args.bits:
        converted = audit(args.output)
        logical = converted["unpacked_weight_and_other_elements"]
        conservative = converted["conservative_elements_including_auxiliary"]
    else:
        tensors, _ = read_headers(args.output)
        if any(t["dtype"] != "BF16" for t in tensors.values()):
            raise ValueError("Converted nonquantized ASR must be bf16")
        logical = conservative = sum(math.prod(t["shape"]) for t in tensors.values())
    llm = audit(Path("models/qwen3.5-4b-4bit"))[
        "conservative_elements_including_auxiliary"
    ]
    if logical != count or llm >= 5_000_000_000 or llm + conservative >= 6_000_000_000:
        raise ValueError("Converted tensor inventory or inference budget mismatch")
    record.update(
        status="completed",
        completed=now(),
        output_tensor_elements=logical,
        conservative_total=llm + conservative,
        output_sha256={
            p.name: digest(p)
            for p in args.output.iterdir()
            if p.is_file() and p.name != "download-manifest.json"
        },
    )
    atomic_json(args.output / "download-manifest.json", {**pin, "conversion": record})
    atomic_json(args.run_dir / "run.json", record)
    print(
        json.dumps(
            {
                "status": "completed",
                "output": str(args.output),
                "parameters": logical,
                "total": llm + conservative,
            }
        )
    )


if __name__ == "__main__":
    main()
