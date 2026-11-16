"""Prepare the identical clean G0 sources for both native model templates."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import unicodedata
from pathlib import Path

from build_trajectories import allowed_specs, replay
from v20_train_core import ranked_sources, render_trajectory

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json


def whole_messages(trajectory, catalog):
    messages = build_messages(trajectory["item"], partial_capability_prompt=True)
    first_current = len(messages)
    tools = [
        {"type": "function", "function": spec}
        for spec in allowed_specs(trajectory["item"], catalog)
    ]
    for index, step in enumerate(trajectory["steps"]):
        call_id = f"call_{index}_0"
        messages.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"id": call_id, "type": "function", "function": step["action"]}
                ],
            }
        )
        if step["action"]["name"] == "sys.ask_missing_info":
            if index != len(trajectory["steps"]) - 1:
                raise ValueError("Gold calls follow terminal ASK")
            return messages, tools, first_current
        messages.append(
            {
                "role": "tool",
                "name": step["action"]["name"],
                "tool_call_id": call_id,
                "content": json.dumps(
                    step["result"], ensure_ascii=False, separators=(",", ":")
                ),
            }
        )
    # The kit has no current-turn final-text label; native completion is EOS.
    messages.append({"role": "assistant", "content": ""})
    return messages, tools, first_current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, output = args.repo, args.output
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    if output.exists():
        raise ValueError("Use a fresh preparation directory")
    load = lambda name: json.loads((repo / name).read_text())
    panels = {
        "A152": load("outputs/dev-ab.json")["partitions"]["dev-A"],
        "H150": load("outputs/v8-r-agent-heldout-150-01/manifest.json")["ids"],
        "T100": load("outputs/v13-eng/t001-dfit-01/plan.json")["ids"],
    }
    raw = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    heldout = {sid for ids in panels.values() for sid in ids}
    # Also exclude duplicate-transcript ancestors, as in the original split.
    text_key = lambda row: " ".join(
        unicodedata.normalize("NFC", row["audio_text"]).lower().split()
    )
    heldout_text = {text_key(raw[sid]) for sid in heldout}
    excluded = {
        sid for sid, row in raw.items() if text_key(row) in heldout_text
    } | heldout
    selected = ranked_sources(raw, excluded)
    h50 = ranked_sources(panels["H150"], [], count=50, seed="v20-h50")
    output.mkdir(parents=True)
    atomic_json(
        output / "selection.json",
        {
            "seed": "v20-g0",
            "train_ids": selected,
            "h50_ids": h50,
            "excluded_ancestor_ids": sorted(excluded),
            "frozen_panels": panels,
            "dataset_sha256": hashlib.sha256(
                (root / "train/train.jsonl").read_bytes()
            ).hexdigest(),
            "decision": "This can change G0-A/G0-B: exact train fit and comparable H50 generalisation.",
        },
    )
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    trajectories = [
        replay(
            raw[sid],
            catalog,
            lambda source: runtime.ToolEnv("train", source, root=root),
        )
        for sid in selected
    ]
    from transformers import AutoTokenizer

    report = {}
    for arm, model in [
        ("G0-A", "hf-qwen3.5-4b"),
        ("G0-B", "qwen3-4b-instruct-2507-mlx-4bit"),
    ]:
        tokenizer_path = (
            repo / "models" / model
            if arm == "G0-A"
            else repo / "outputs/handoff/v20/qwen3-tokenizer"
        )
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
        records = []
        for trajectory in trajectories:
            messages, tools, first_current = whole_messages(trajectory, catalog)
            rendered = render_trajectory(messages, tools, tokenizer)
            records.append(
                {
                    "id": trajectory["id"],
                    "messages": messages,
                    "tools": tools,
                    "first_current_message": first_current,
                    **rendered,
                }
            )
        path = output / (arm + ".jsonl")
        path.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        )
        report[arm] = {
            "sources": len(records),
            "tokens": sum(len(r["input_ids"]) for r in records),
            "maximum_tokens": max(len(r["input_ids"]) for r in records),
            "assistant_turns": sum(len(r["spans"]) for r in records),
            "supervised_tokens": sum(
                sum(x != -100 for x in r["labels"]) for r in records
            ),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "template_sha256": hashlib.sha256(
                tokenizer.chat_template.encode()
            ).hexdigest(),
        }
    # Evaluation inputs have only whitelisted visible fields and initial ToolEnv state.
    evaluation = output / "evaluation/data/train"
    evaluation.mkdir(parents=True)
    ids = selected + h50
    rows = [
        {k: raw[sid][k] for k in ("id", "audio", "audio_text", "context", "history")}
        for sid in ids
    ]
    (evaluation / "train.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    )
    shutil.copy2(
        root / "train/train_tools_catalog.json", evaluation / "train_tools_catalog.json"
    )
    shutil.copytree(
        root / "train/zaic_tools",
        evaluation / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    initial = {}
    for sid in ids:
        env = runtime.ToolEnv("train", sid, root=root)
        initial[sid] = env.get_state_hash()
        destination = evaluation / "train_environment" / sid
        destination.mkdir(parents=True)
        shutil.copy2(
            root / "train/train_environment" / sid / "state.json",
            destination / "state.json",
        )
    atomic_json(
        output / "evaluation/config.json",
        {
            "panels": {"train100": selected, "h50": h50},
            "initial_state_hashes": initial,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        },
    )
    atomic_json(output / "report.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
