"""Validate schema-bound cards, their leak receipt and train-only token budgets."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from lifemate.data import load_runtime, make_input, read_jsonl
from lifemate.native_agent import build_messages
from lifemate.prompt_render import render_chat
from lifemate.tool_cards import apply_tool_cards, schema_sha256, validate_cards


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def percentiles(values):
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "p50": ordered[math.ceil(len(ordered) * 0.5) - 1],
        "p95": ordered[math.ceil(len(ordered) * 0.95) - 1],
        "max": ordered[-1],
    }


def verify(cards_path, root, leak_receipt, tokenizer_path, panel_pins, template_sha256):
    cards = validate_cards(json.loads(cards_path.read_text()))
    catalogs = {
        split: json.loads((root / split / (split + "_tools_catalog.json")).read_text())
        for split in ["train", "public_test"]
    }
    schemas = {}
    for catalog in catalogs.values():
        for app in catalog["apps"]:
            for tool in app["tools"]:
                schemas[(tool["name"], schema_sha256(tool["parameters"]))] = tool
    runtime = load_runtime(root, "public_test")
    example_count = 0
    for card in cards:
        key = (card["tool"], card["schema_sha256"])
        if key not in schemas:
            raise ValueError("Unknown tool/schema card: " + card["tool"])
        if (
            set(card["params"])
            - schemas[key]["parameters"].get("properties", {}).keys()
        ):
            raise ValueError("Card parameter absent from its schema")
        if len(card.get("examples", [])) > 1:
            raise ValueError("A card may contain at most one invented example")
        for example in card.get("examples", []):
            if example.get("name") != card["tool"]:
                raise ValueError("Example must use its card's tool")
            allowed = {card["tool"]}
            error = runtime.schema_error(
                example["name"],
                example["arguments"],
                {card["tool"]: schemas[key]},
                allowed,
            )
            if error:
                raise ValueError("Example failed kit validator: " + str(error))
            example_count += 1
    leak = json.loads(leak_receipt.read_text())
    matched = [
        f
        for f in leak.get("files", [])
        if Path(f["path"]).resolve() == cards_path.resolve()
    ]
    if (
        leak.get("leak_check") != "pass"
        or len(matched) != 1
        or matched[0]["sha256"] != sha(cards_path)
    ):
        raise ValueError("Missing passing leak receipt for these exact cards bytes")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    actual_template = hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
    if actual_template != template_sha256:
        raise ValueError("Tokenizer template differs from the inference contract")
    baseline, augmented, extra, panels = (
        [],
        [],
        [],
        {"A152": ([], [], []), "train_non_dev": ([], [], [])},
    )
    ids = set(json.loads(panel_pins.read_text())["heldout_panels"]["A152"])
    train_tools = {t["name"]: t for a in catalogs["train"]["apps"] for t in a["tools"]}
    for row in read_jsonl(root / "train/train.jsonl"):
        item = make_input(row, "train")
        allowed = {
            n for a in item["context"]["installed_apps"].values() for n in a["tools"]
        } | {"sys.ask_missing_info"}
        tools = [
            {
                "type": "function",
                "function": {
                    k: train_tools[n][k]
                    for k in ["name", "description", "parameters", "returns"]
                    if k in train_tools[n]
                },
            }
            for n in sorted(allowed)
            if n in train_tools
        ]
        messages = build_messages(item, partial_capability_prompt=True)
        lengths = [
            len(
                tokenizer.encode(
                    render_chat(tokenizer, messages, tools=t), add_special_tokens=False
                )
            )
            for t in [tools, apply_tool_cards(tools, cards)]
        ]
        base, on = lengths
        baseline.append(base)
        augmented.append(on)
        extra.append(on - base)
        a, b, c = panels["A152" if row["id"] in ids else "train_non_dev"]
        a.append(base)
        b.append(on)
        c.append(on - base)
    stats = {
        "without_cards": percentiles(baseline),
        "with_cards": percentiles(augmented),
        "added": percentiles(extra),
    }
    panel_stats = {
        name: {
            "without_cards": percentiles(a),
            "with_cards": percentiles(b),
            "added": percentiles(c),
        }
        for name, (a, b, c) in panels.items()
    }
    return {
        "status": "pass" if stats["added"]["p95"] <= 2000 else "fail",
        "cards": len(cards),
        "cards_sha256": sha(cards_path),
        "example_calls_validated": example_count,
        "max_tool_characters": max(len(c["text"]) for c in cards),
        "max_parameter_characters": max(
            len(v) for c in cards for v in c["params"].values()
        ),
        "leak_receipt_sha256": sha(leak_receipt),
        "tokenizer_template_sha256": hashlib.sha256(
            tokenizer.chat_template.encode()
        ).hexdigest(),
        "prompt_tokens": stats,
        "panels": panel_stats,
        "measurement_inputs": "train requests only; no test requests, transcripts or environments",
    }


def invented_prompt_tokens(root, cards_path, tokenizer_path, c_scripts):
    """Measure unseen-app schemas only on C's program-invented inputs."""
    from transformers import AutoTokenizer

    sys.path.insert(0, str(c_scripts))
    from v19_program_tasks import blueprints

    catalog = json.loads(
        (root / "public_test/public_test_tools_catalog.json").read_text()
    )
    schemas = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    cards = validate_cards(json.loads(cards_path.read_text()))
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    baseline, augmented = [], []
    for task in blueprints(catalog):
        item = task["visible_input"]
        allowed = {
            n for a in item["context"]["installed_apps"].values() for n in a["tools"]
        }
        allowed.add("sys.ask_missing_info")
        tools = [
            {
                "type": "function",
                "function": {
                    k: schemas[n][k]
                    for k in ("name", "description", "parameters", "returns")
                    if k in schemas[n]
                },
            }
            for n in sorted(allowed)
        ]
        messages = build_messages(item, partial_capability_prompt=True)
        baseline.append(
            len(
                tokenizer.encode(
                    render_chat(tokenizer, messages, tools=tools),
                    add_special_tokens=False,
                )
            )
        )
        augmented.append(
            len(
                tokenizer.encode(
                    render_chat(
                        tokenizer, messages, tools=apply_tool_cards(tools, cards)
                    ),
                    add_special_tokens=False,
                )
            )
        )
    return {
        "without_cards": percentiles(baseline),
        "with_cards": percentiles(augmented),
        "added": percentiles([b - a for a, b in zip(baseline, augmented, strict=True)]),
        "source": "C program-invented blueprints only",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cards", type=Path, required=True)
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--leak-receipt", type=Path, required=True)
    p.add_argument("--tokenizer", type=Path, required=True)
    p.add_argument("--panel-pins", type=Path, required=True)
    p.add_argument("--template-sha256", required=True)
    p.add_argument("--c-scripts", type=Path)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    if args.report.exists():
        raise ValueError("Use a fresh validation receipt")
    report = verify(
        args.cards,
        args.data_root,
        args.leak_receipt,
        args.tokenizer,
        args.panel_pins,
        args.template_sha256,
    )
    if args.c_scripts:
        report["invented_new_apps"] = invented_prompt_tokens(
            args.data_root, args.cards, args.tokenizer, args.c_scripts
        )
        if report["invented_new_apps"]["added"]["p95"] > 2000:
            report["status"] = "fail"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
