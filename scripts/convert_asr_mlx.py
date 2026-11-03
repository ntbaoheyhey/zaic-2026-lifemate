"""Convert only the allowlisted original ASR to MLX bf16, with hash provenance."""

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from autopilot_state import now
from count_model_tensors import read_headers

from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_source(source, allowed):
    manifest = json.loads((source / "download-manifest.json").read_text())
    if (
        manifest.get("repo_id"),
        manifest.get("revision"),
        manifest.get("base_parameter_count"),
    ) != (
        allowed["base_model"],
        allowed["base_revision"],
        allowed["base_parameter_count"],
    ):
        raise ValueError("Conversion source must match the allowlisted base pin")
    config = json.loads((source / "config.json").read_text())
    if config.get("quantization") or config.get("quantization_config"):
        raise ValueError("Do not dequantize 8-bit weights and call them original bf16")
    if not config["thinker_config"]["text_config"].get("tie_word_embeddings"):
        raise ValueError("ASR converter assumes the original tied output head")
    tensors, _ = read_headers(source)
    count = sum(math.prod(t["shape"]) for t in tensors.values())
    if count != allowed["base_parameter_count"]:
        raise ValueError("Original tensor count differs from allowlist")
    return manifest, count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", default="models/hf-qwen3-asr-original", type=Path)
    p.add_argument("--output", default="models/qwen3-asr-0.6b-bf16-v5-01", type=Path)
    p.add_argument("--run-dir", default="outputs/m2-a1-convert-v5-01", type=Path)
    args = p.parse_args()
    if any(p.is_absolute() for p in [args.source, args.output, args.run_dir]):
        p.error("Use repository-relative paths")
    if args.output.exists() or args.run_dir.exists():
        raise ValueError("Never overwrite a conversion or its provenance")
    allowed = json.loads(Path("configs/models.json").read_text())["qwen3-asr"]
    manifest, count = verify_source(args.source, allowed)
    provenance = {
        "kind": "model-conversion",
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "created": now(),
        "source": str(args.source),
        "output": str(args.output),
        "base_model": allowed["base_model"],
        "base_revision": allowed["base_revision"],
        "license": allowed["license"],
        "release_date": allowed["base_release_date"],
        "source_sha256": {
            p.name: digest(p) for p in sorted(args.source.iterdir()) if p.is_file()
        },
        "source_tensor_elements": count,
        "method": "mlx_audio.convert.convert; dtype=bfloat16; no quantization; standard sanitize strips thinker prefix, transposes Conv2D and removes tied lm_head duplicate.",
    }
    atomic_json(args.run_dir / "run.json", {**provenance, "status": "running"})
    from mlx_audio.convert import convert

    convert(
        hf_path=str(args.source),
        mlx_path=str(args.output),
        dtype="bfloat16",
        model_domain="stt",
    )
    tensors, _ = read_headers(args.output)
    actual = sum(math.prod(t["shape"]) for t in tensors.values())
    if any(t["dtype"] != "BF16" for t in tensors.values()) or actual >= 1_000_000_000:
        raise ValueError(
            "Converted ASR must be bf16 with fewer than 1B tensor elements"
        )
    provenance.update(
        output_sha256={
            p.name: digest(p) for p in sorted(args.output.iterdir()) if p.is_file()
        },
        output_tensor_elements=actual,
        completed=now(),
        status="completed",
    )
    atomic_json(
        args.output / "download-manifest.json", {**manifest, "conversion": provenance}
    )
    atomic_json(args.run_dir / "run.json", provenance)
    print(
        json.dumps(
            {
                "status": "completed",
                "output": str(args.output),
                "tensor_elements": actual,
                "run_json": str(args.run_dir / "run.json"),
            }
        )
    )


if __name__ == "__main__":
    main()
