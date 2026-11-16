"""Prepare native HF checkpoints before offline NVIDIA runs. Not executed at inference."""

import argparse
import json
from pathlib import Path


def model_spec(key, registry):
    entry = registry[key]
    revision = entry.get("base_revision", "")
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Original HF checkpoint requires a pinned allowlist revision")
    return (
        entry["base_model"],
        revision,
        entry["base_parameter_count"],
        entry["license"],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model", choices=["qwen3-4b", "qwen3.5-4b", "qwen3-asr"], required=True
    )
    parser.add_argument("--output")
    parser.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    args = parser.parse_args()
    from huggingface_hub import snapshot_download

    repo, revision, count, license_name = model_spec(
        args.model, json.loads(args.registry.read_text())
    )
    path = Path(
        snapshot_download(
            repo,
            revision=revision,
            local_dir=args.output or f"models/hf-{args.model}",
            allow_patterns=[
                "*.json",
                "*.safetensors",
                "*.txt",
                "*.jinja",
                "README.md",
                "LICENSE*",
            ],
        )
    )
    (path / "download-manifest.json").write_text(
        json.dumps(
            {
                "repo_id": repo,
                "revision": revision,
                "base_parameter_count": count,
                "license": license_name,
            },
            indent=2,
        )
        + "\n"
    )
    print(path)


if __name__ == "__main__":
    main()
