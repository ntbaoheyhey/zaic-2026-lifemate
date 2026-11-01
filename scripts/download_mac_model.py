"""Download a pinned public quantization; never reads competition data."""

import argparse
import json
from pathlib import Path

MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
REVISION = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="models/qwen3-4b-instruct-2507-mlx-4bit")
    args = parser.parse_args()
    from huggingface_hub import snapshot_download

    path = snapshot_download(
        MODEL,
        revision=REVISION,
        local_dir=args.output,
        allow_patterns=["*.json", "*.safetensors", "*.txt", "*.jinja", "README.md"],
    )
    (Path(path) / "download-manifest.json").write_text(
        json.dumps(
            {
                "repo_id": MODEL,
                "revision": REVISION,
                "base_model": "Qwen/Qwen3-4B-Instruct-2507",
                "base_parameter_count": 4022468096,
                "license": "Apache-2.0",
                "note": "4-bit reduces storage, not parameter count",
            },
            indent=2,
        )
        + "\n"
    )
    print(path)


if __name__ == "__main__":
    main()
