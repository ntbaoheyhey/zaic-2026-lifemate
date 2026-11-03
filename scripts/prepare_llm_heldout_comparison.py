"""Prepare identical original-train heldout examples for comparing LLM caps."""

import argparse
import json
import shutil
from pathlib import Path

from completion_dataset import load_completion_dataset
from p2_train_lora_cuda import digest, verify_bundle, write


def matched_rows(left, right):
    manifests, configs = zip(*(verify_bundle(path) for path in (left, right)))
    comparable = [
        {k: v for k, v in config.items() if k not in {"job_id", "max_seq_length"}}
        for config in configs
    ]
    if comparable[0] != comparable[1]:
        raise ValueError("Comparison requires the same runtime and training settings")
    shared = (
        "train.jsonl",
        "train-heldout.jsonl",
        "partition.json",
        "original-train-only.json",
    )
    if any(digest(left / name) != digest(right / name) for name in shared):
        raise ValueError("Original examples and source partitions must be identical")
    immutable = [
        {k: v for k, v in manifest["files_sha256"].items() if k != "config.json"}
        for manifest in manifests
    ]
    if immutable[0] != immutable[1] or (
        manifests[0]["original_split_sha256"] != manifests[1]["original_split_sha256"]
    ):
        raise ValueError("Runtime bytes or original split provenance differ")
    original = json.loads((left / "original-train-only.json").read_text())
    if (
        set(original["partitions"]) != {"train"}
        or len(set(original["partitions"]["train"])) != 1081
    ):
        raise ValueError("Require the original 1081-sample train partition only")
    cap = min(config["max_seq_length"] for config in configs)
    dataset = load_completion_dataset(
        left / "train-heldout.jsonl",
        None,  # This preparation never loads a tokenizer or model.
        left / "partition.json",
        left / "original-train-only.json",
        "train-heldout",
        cap,
    )
    rows = list(dataset)
    if not rows:
        raise ValueError("The matched heldout must be nonempty")
    return rows, {
        "kind": "matched-original-train-heldout",
        "max_seq_length": cap,
        "examples": len(rows),
        "source_samples": len({row["source_id"] for row in rows}),
        "asr_examples": sum(row.get("input_mode") == "asr" for row in rows),
        "completion_tokens": sum(row["completion_tokens"] for row in rows),
        "source_bundles": [str(left), str(right)],
        "source_manifests_sha256": [digest(p / "manifest.json") for p in (left, right)],
        "source_data_sha256": {name: digest(left / name) for name in shared},
        "original_split_sha256": [m["original_split_sha256"] for m in manifests],
        "runtime_config": comparable[0],
        "model_loaded": False,
        "quality_measured": False,
        "policy": "Use both heldout-selected adapters on these exact rows, one identical CUDA runtime and completion-token-weighted loss. Do not compare their native 48-vs-91 heldout losses. This does not replace A's audio quality gate.",
    }


def prepare(left, right, output):
    if output.exists():
        raise ValueError("Use a fresh comparison directory")
    rows, record = matched_rows(left, right)
    output.mkdir(parents=True)
    with (output / "train-heldout.jsonl").open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    for name in ("partition.json", "original-train-only.json"):
        shutil.copy2(left / name, output / name)
    record["files_sha256"] = {
        p.name: digest(p) for p in output.iterdir() if p.is_file()
    }
    write(output / "run.json", record)
    return {key: record[key] for key in ("examples", "asr_examples", "max_seq_length")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("left", "right", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if any(path.is_absolute() or ".." in path.parts for path in vars(args).values()):
        parser.error("Use repository-relative paths")
    print(json.dumps(prepare(args.left, args.right, args.output)))
