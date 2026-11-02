"""Reproducible CPU-only L1 token audit; no model load or environment access."""

import argparse
import hashlib
import importlib.metadata
import json
import statistics
import subprocess
from pathlib import Path

from build_trajectories import allowed_specs

from lifemate import native_agent
from lifemate.data import make_input, select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--manifest", default="outputs/dev-ab.json")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if Path(args.output).exists():
        raise ValueError("Choose an unused output path")
    from transformers import AutoTokenizer

    model = Path(args.model)
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    rows = select_rows(args.root, "train", args.manifest, "dev-A")
    catalog = tools_from_catalog(args.root, "train")
    before, after = [], []
    for row in rows:
        item = make_input(row, "train")
        specs = allowed_specs(item, catalog)
        for compact, counts in ((False, before), (True, after)):
            tools = [
                {
                    "type": "function",
                    "function": {
                        **spec,
                        "parameters": native_agent.compact_schema(spec["parameters"])
                        if compact
                        else spec["parameters"],
                    },
                }
                for spec in specs
            ]
            rendered = tokenizer.apply_chat_template(
                native_agent.build_messages(item),
                tools=tools,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            counts.append(len(tokenizer.encode(rendered, add_special_tokens=False)))
    sources = [
        *sorted(Path("src/lifemate").glob("*.py")),
        Path(__file__),
        Path("scripts/build_trajectories.py"),
    ]
    data = [
        Path(args.root) / "train/train.jsonl",
        Path(args.root) / "train/train_tools_catalog.json",
        Path(args.manifest),
        Path("outputs/splits.json"),
    ]
    tokenizer_files = [
        f
        for f in model.iterdir()
        if f.is_file()
        and (
            f.name.startswith("tokenizer")
            or f.name
            in {
                "chat_template.jinja",
                "special_tokens_map.json",
                "added_tokens.json",
                "vocab.json",
                "merges.txt",
            }
        )
    ]
    report = {
        "kind": "CPU token audit; no model evaluation",
        "samples": len(rows),
        "fixed_system_tokens": len(
            tokenizer.encode(native_agent.SYSTEM, add_special_tokens=False)
        ),
        "prompt_mean_before": statistics.mean(before),
        "prompt_mean_after": statistics.mean(after),
        "tokens_saved_mean": statistics.mean(
            a - b for a, b in zip(before, after, strict=True)
        ),
        "reduction_fraction": 1 - sum(after) / sum(before),
        "provenance": {
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "source_sha256": {str(f): digest(f) for f in sources},
            "data_sha256": {str(f): digest(f) for f in data},
            "selection_sha256": hashlib.sha256(
                "\n".join(r["id"] for r in rows).encode()
            ).hexdigest(),
            "model": json.loads((model / "download-manifest.json").read_text()),
            "tokenizer_sha256": {f.name: digest(f) for f in sorted(tokenizer_files)},
            "transformers_version": importlib.metadata.version("transformers"),
            "tokenizers_version": importlib.metadata.version("tokenizers"),
            "system_sha256": hashlib.sha256(native_agent.SYSTEM.encode()).hexdigest(),
            "rendering": "tokenize=False, add_generation_prompt=True, enable_thinking=False; encode add_special_tokens=False",
        },
        "note": "First-turn prompt only, no generated content. Schema annotations removed; SYSTEM and top-level tool descriptions unchanged. No quality/latency claim.",
    }
    atomic_json(args.output, report)
    print(
        json.dumps({k: v for k, v in report.items() if k not in {"provenance", "note"}})
    )


if __name__ == "__main__":
    main()
