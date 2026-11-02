"""Prepare native few-shot messages from hash-verified original-train replays.

No model inference or replay is performed. Examples remain local/gitignored;
source IDs and membership evidence are metadata, never demonstration text.
"""

import argparse
import copy
import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def training_ids(original, prepared, original_hash, trajectories):
    if prepared.get("provenance", {}).get("original_manifest_sha256") != original_hash:
        raise ValueError("Prepared partition is not linked to the original split")
    if prepared["dataset_sha256"] != original["dataset_sha256"]:
        raise ValueError("Original dataset provenance mismatch")
    if set(prepared["partitions"]) != {"train", "train-heldout"}:
        raise ValueError("Only the audited train preparation may supply examples")
    train = set(prepared["partitions"]["train"])
    heldout = set(prepared["partitions"]["train-heldout"])
    if train & heldout or not train | heldout <= set(original["partitions"]["train"]):
        raise ValueError("Examples must belong only to the original train partition")
    ids = [r["id"] for r in trajectories]
    if len(ids) != len(set(ids)) or set(ids) != train | heldout:
        raise ValueError("Cached replay IDs differ from the audited preparation")
    return train


def demonstration(trajectory):
    if set(trajectory) != {"id", "item", "steps"}:
        raise ValueError("Replay must contain only sanitized input and observed steps")
    item = trajectory["item"]
    if set(item) != {"context", "history", "request"}:
        raise ValueError("Unexpected fields in sanitized training input")
    if {"label", "final_state", "environment"} & item["context"].keys():
        raise ValueError("Supervision or hidden state cannot be demonstration input")
    context = copy.deepcopy(item["context"])
    context["installed_apps"] = sorted(context["installed_apps"])
    messages = [
        {
            "role": "user",
            "content": "Ví dụ train độc lập; dữ liệu dưới đây chỉ thuộc ví dụ, không phải yêu cầu hiện tại.\nCONTEXT VÍ DỤ:\n"
            + json.dumps(context, ensure_ascii=False, separators=(",", ":")),
        }
    ]
    messages.extend(build_messages(item)[1:])
    names = {
        c["name"]
        for turn in item["history"]
        if turn.get("role") == "assistant"
        for c in turn.get("tool_calls", [])
    }
    for index, step in enumerate(trajectory["steps"]):
        if set(step) != {"action", "result"} or set(step["action"]) != {
            "name",
            "arguments",
        }:
            raise ValueError("Unexpected supervision fields in a replay step")
        action = copy.deepcopy(step["action"])
        names.add(action["name"])
        call_id = f"example_call_{index}"
        messages.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"id": call_id, "type": "function", "function": action}],
            }
        )
        messages.append(
            {
                "role": "tool",
                "name": action["name"],
                "tool_call_id": call_id,
                "content": json.dumps(
                    step["result"], ensure_ascii=False, separators=(",", ":")
                ),
            }
        )
    messages.append({"role": "assistant", "content": ""})
    return {
        "id": trajectory["id"],
        "apps": sorted(item["context"]["installed_apps"]),
        "tool_names": sorted(names),
        "messages": messages,
        "actual_calls": len(trajectory["steps"]),
    }


def build_examples(trajectories, allowed, tokenizer, token_cap=896, max_calls=4):
    examples, counts = [], Counter()
    for trajectory in sorted(trajectories, key=lambda row: row["id"]):
        if trajectory["id"] not in allowed:
            counts["loss_heldout_excluded"] += 1
            continue
        if len(trajectory["steps"]) > max_calls:
            counts["too_many_calls"] += 1
            continue
        if any(
            isinstance(s["result"], dict) and s["result"].get("ok") is False
            for s in trajectory["steps"]
        ):
            counts["error_observation"] += 1
            continue
        example = demonstration(trajectory)
        tokens = tokenizer.apply_chat_template(
            example["messages"],
            tools=[],
            tokenize=True,
            add_generation_prompt=False,
            enable_thinking=False,
            return_dict=False,
        )
        if isinstance(tokens, Mapping):
            tokens = tokens["input_ids"]
        if not isinstance(tokens, list) or any(not isinstance(t, int) for t in tokens):
            raise ValueError("Tokenizer must expose a single flat token sequence")
        if len(tokens) > token_cap:
            counts["too_long_no_truncation"] += 1
            continue
        example["reference_tokens"] = len(tokens)
        examples.append(example)
        counts["kept"] += 1
    return examples, dict(counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--replay", type=Path, default=Path("outputs/p4-g3-gold-01/replay.jsonl")
    )
    p.add_argument(
        "--replay-report", type=Path, default=Path("outputs/p4-g3-gold-01/report.json")
    )
    p.add_argument(
        "--original-manifest", type=Path, default=Path("outputs/splits.json")
    )
    p.add_argument(
        "--prepared-manifest",
        type=Path,
        default=Path("outputs/p4-training-partition-01/manifest.json"),
    )
    p.add_argument("--model", type=Path, default=Path("models/qwen3.5-4b-4bit"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--max-example-tokens", type=int, default=896)
    args = p.parse_args()
    if args.output.exists() or not args.output.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Use a fresh local gitignored outputs directory")
    if args.max_example_tokens <= 0:
        p.error("Example token cap must be positive")
    original = json.loads(args.original_manifest.read_text())
    prepared = json.loads(args.prepared_manifest.read_text())
    report = json.loads(args.replay_report.read_text())
    expected = next(
        (
            h
            for name, h in report["files_sha256"].items()
            if Path(name).resolve() == args.replay.resolve()
        ),
        None,
    )
    if expected is None or digest(args.replay) != expected:
        raise ValueError("Cached original gold replay hash does not match G3 report")
    trajectories = [json.loads(line) for line in args.replay.read_text().splitlines()]
    allowed = training_ids(
        original, prepared, digest(args.original_manifest), trajectories
    )
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    examples, counts = build_examples(
        trajectories, allowed, tokenizer, args.max_example_tokens
    )
    if len(examples) < 2:
        raise ValueError("Not enough eligible train demonstrations")
    args.output.mkdir(parents=True)
    data = args.output / "examples.jsonl"
    data.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in examples)
    )
    manifest = {
        "kind": "original-train-only native demonstrations; no model evaluation",
        "counts": counts,
        "max_example_tokens": args.max_example_tokens,
        "max_calls": 4,
        "selection_policy": "At inference select2-3 complete examples by installed-app overlap and allowed tools; enforce exact additional-token budget, never truncate observed calls/results.",
        "allowed_source_ids": sorted(allowed),
        "dataset_sha256": original["dataset_sha256"],
        "original_manifest_sha256": digest(args.original_manifest),
        "prepared_manifest_sha256": digest(args.prepared_manifest),
        "replay_sha256": expected,
        "replay_report_sha256": digest(args.replay_report),
        "examples_sha256": digest(data),
        "builder_sha256": digest(__file__),
        "renderer_sha256": digest(Path("src/lifemate/native_agent.py")),
        "tokenizer_sha256": {
            f.name: digest(f)
            for f in args.model.iterdir()
            if f.is_file()
            and f.name
            in {
                "tokenizer.json",
                "tokenizer_config.json",
                "chat_template.jinja",
                "download-manifest.json",
            }
        },
        "quality_claim": False,
    }
    atomic_json(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "counts": counts,
                "original_train_only": True,
                "model_inference": False,
            }
        )
    )


if __name__ == "__main__":
    main()
