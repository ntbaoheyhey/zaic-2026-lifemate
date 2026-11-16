"""Prepare local-only gold prefixes for v18.1 without loading model weights."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from build_trajectories import allowed_specs, replay
from p11_mmr_quota import MMRQuotaBank
from render_fewshot_training import CaptureBackend
from v15_coverage import digest, trim_post_eos
from v15_panel import frozen_panels
from v18_gate_funnel import RenameCatalog, public_slice

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages, parse_native_plan
from lifemate.prompt_render import render_pair
from lifemate.run_io import atomic_json


def source_pairs(trajectory, catalog, tokenizer, bank, renamer, eos, source_panel):
    item = trajectory["item"]
    tools = [{"type": "function", "function": s} for s in allowed_specs(item, catalog)]
    messages = build_messages(item, partial_capability_prompt=True)
    capture = CaptureBackend(tokenizer)
    fewshot = FewShotBackend(
        capture, bank, item, source_id=trajectory["id"], token_budget=2048
    )
    asks = [
        i
        for i, s in enumerate(trajectory["steps"])
        if s["action"]["name"] == "sys.ask_missing_info"
    ]
    if asks and asks != [len(trajectory["steps"]) - 1]:
        raise ValueError("Unreachable gold steps after a terminal ask")
    for index, step in enumerate([*trajectory["steps"], None]):
        if step is None and asks:
            break
        if source_panel == "T100" and index > 0:
            break  # This panel is only for first-decision calibration.
        fewshot.complete(messages, tools=tools, max_tokens=256, deadline=float("inf"))
        assistant = {"role": "assistant", "content": ""}
        if step is not None:
            assistant["tool_calls"] = [
                {
                    "id": f"call_{index}_0",
                    "type": "function",
                    "function": step["action"],
                }
            ]
        modes = ["CAL"] if source_panel == "T100" else ["ORIG", "RN"]
        for panel in modes:
            current, target, schemas = capture.messages, assistant, tools
            if panel == "RN":
                current, target, schemas = renamer.transform(current, target, schemas)
            pair = trim_post_eos(
                render_pair(current, target, schemas, tokenizer), tokenizer, eos
            )
            if pair["prompt_tokens"] + 256 > 16384:
                raise ValueError("S1 input exceeds the unchanged context budget")
            expected = [c["function"] for c in target.get("tool_calls", [])]
            renamed_catalog = {s["function"]["name"]: s["function"] for s in schemas}
            ids = tokenizer.encode(pair["completion"], add_special_tokens=False)
            parsed, _ = parse_native_plan(tokenizer.decode(ids[:-1]), renamed_catalog)
            if parsed != expected:
                raise ValueError(
                    "S1 target no longer parses to the original gold action"
                )
            yield {
                "id": f"{trajectory['id']}:{index}:{panel}",
                "source_id": trajectory["id"],
                "source_panel": source_panel,
                "step": index,
                "panel": panel,
                "terminal": step is None,
                "gold_empty": not trajectory["steps"],
                "expected_calls": expected,
                "catalog": renamed_catalog,
                "demo_ids": fewshot.turns[-1]["source_ids"],
                **pair,
            }
        if step is not None:
            messages.extend(
                [
                    assistant,
                    {
                        "role": "tool",
                        "name": step["action"]["name"],
                        "tool_call_id": f"call_{index}_0",
                        "content": json.dumps(
                            step["result"], ensure_ascii=False, separators=(",", ":")
                        ),
                    },
                ]
            )


def prepare(root, model, output):
    if output.exists():
        raise ValueError("Use a fresh local-only S1 directory")
    from jsonschema import Draft202012Validator
    from transformers import AutoTokenizer

    original = json.loads(Path("outputs/splits.json").read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original train data changed")
    panels = frozen_panels()
    if {k: len(v) for k, v in panels.items()} != {
        "T100": 100,
        "H150": 150,
        "A152": 152,
    }:
        raise ValueError("Frozen S1 panel membership changed")
    flat = [sid for ids in panels.values() for sid in ids]
    if len(set(flat)) != len(flat):
        raise ValueError("S1 source panels overlap")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    replay_report = json.loads((replay_path.parent / "report.json").read_text())
    if digest(replay_path) != replay_report["files_sha256"][str(replay_path)]:
        raise ValueError("Verified gold replay changed")
    cached = {r["id"]: r for r in read_jsonl(replay_path)}
    catalog = tools_from_catalog(root, "train")
    renamer = RenameCatalog(catalog)
    runtime = None
    bank = MMRQuotaBank("outputs/e5-fewshot-bank-v4-02")
    if set(panels["H150"] + panels["A152"]) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout labels leaked into the demonstration bank")
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    cfg = json.loads((model / "generation_config.json").read_text())
    stops = cfg["eos_token_id"]
    eos = {tokenizer.eos_token_id, *(stops if isinstance(stops, list) else [stops])}
    output.mkdir(parents=True)
    atomic_json(
        output / "plan.json",
        {
            "local_only": True,
            "upload_allowed": False,
            "panels": panels,
            "original_dataset_sha256": original["dataset_sha256"],
            "replay_sha256": digest(replay_path),
            "bank_pin": bank.pin,
            "rn_seed": "v18.1-rn-01",
            "eos_ids": sorted(eos),
            "system": "C19 partial-capability prompt",
            "generation_limit": 256,
            "context_limit": 16384,
            "scorer_calls_toolenv": False,
            "preparation": "Reuse verified gold observations; missing sources replayed locally once",
        },
    )
    counts = Counter()
    with (output / "pairs.jsonl").open("x") as handle:
        for source_panel in ("H150", "A152", "T100"):
            for sid in panels[source_panel]:
                trajectory = cached.get(sid)
                if trajectory is None:
                    runtime = runtime or load_runtime(root, "train")
                    trajectory = replay(
                        raw[sid],
                        catalog,
                        lambda key, runtime=runtime: runtime.ToolEnv(
                            "train", key, root=root
                        ),
                    )
                    counts["local_gold_replays"] += 1
                if (
                    trajectory["item"] != make_input(raw[sid], "train")
                    or [s["action"] for s in trajectory["steps"]]
                    != raw[sid]["label"]["tool_calls"]
                ):
                    raise ValueError("Gold trajectory differs from the original source")
                for row in source_pairs(
                    trajectory, catalog, tokenizer, bank, renamer, eos, source_panel
                ):
                    for call in row["expected_calls"]:
                        Draft202012Validator(
                            row["catalog"][call["name"]]["parameters"]
                        ).validate(call["arguments"])
                    counts[row["panel"]] += 1
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                counts["sources"] += 1
                if counts["sources"] % 25 == 0:
                    handle.flush()
                    print(json.dumps(dict(counts)), flush=True)
    atomic_json(
        output / "report.json",
        {
            "status": "complete",
            "local_only": True,
            "upload_allowed": False,
            "counts": dict(counts),
            "pairs_sha256": digest(output / "pairs.jsonl"),
            "plan_sha256": digest(output / "plan.json"),
            "schema_and_native_parser_verified": True,
            "description_and_enum_values_unchanged": True,
        },
    )


def freeze_slice(root, output):
    if output.exists():
        raise ValueError("Never reselect the frozen S2 slice")
    source = root / "public_test/public_test.jsonl"
    train = json.loads((root / "train/train_tools_catalog.json").read_text())
    selection = public_slice(read_jsonl(source), {a["id"] for a in train["apps"]})
    atomic_json(
        output,
        {
            **selection,
            "input_sha256": digest(source),
            "status": "frozen-before-slice-output-review",
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--slice-only", action="store_true")
    args = parser.parse_args()
    if args.slice_only:
        freeze_slice(args.root, args.output)
    else:
        if args.model is None:
            parser.error("--model tokenizer directory is required")
        prepare(args.root, args.model, args.output)
