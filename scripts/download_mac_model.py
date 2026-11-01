"""Download a pinned public quantization; never reads competition data."""

import argparse
import json
from pathlib import Path


def main():
    registry = json.loads(
        (Path(__file__).resolve().parent.parent / "configs/models.json").read_text()
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=[*registry, "all"], default="qwen3-4b")
    parser.add_argument("--output", help="Destination for a single model")
    args = parser.parse_args()
    if args.model == "all" and args.output:
        parser.error("--output applies to one model only")
    from huggingface_hub import snapshot_download

    for key in registry if args.model == "all" else [args.model]:
        spec = registry[key]
        path = snapshot_download(
            spec["repo_id"],
            revision=spec["revision"],
            local_dir=args.output or str(Path("models") / spec["directory"]),
            allow_patterns=[
                "*.json",
                "*.safetensors",
                "*.txt",
                "*.jinja",
                "README.md",
                "LICENSE*",
            ],
        )
        (Path(path) / "download-manifest.json").write_text(
            json.dumps(spec, indent=2) + "\n"
        )
        print(path, flush=True)


if __name__ == "__main__":
    main()
