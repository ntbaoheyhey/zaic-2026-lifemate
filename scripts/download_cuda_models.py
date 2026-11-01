"""Prepare native HF checkpoints before offline NVIDIA runs. Not executed at inference."""

import argparse
import json
from pathlib import Path

MODELS = {
    "qwen3-4b": (
        "Qwen/Qwen3-4B-Instruct-2507",
        "cdbee75f17c01a7cc42f958dc650907174af0554",
        4022468096,
    ),
    "qwen3.5-4b": (
        "Qwen/Qwen3.5-4B",
        "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        4659865088,
    ),
    "qwen3-asr": (
        "Qwen/Qwen3-ASR-0.6B-hf",
        "7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c",
        782426112,
    ),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    from huggingface_hub import snapshot_download

    repo, revision, count = MODELS[args.model]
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
                "license": "Apache-2.0",
            },
            indent=2,
        )
        + "\n"
    )
    print(path)


if __name__ == "__main__":
    main()
