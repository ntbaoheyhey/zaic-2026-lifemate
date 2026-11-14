"""Render the pinned F5syn pools with cards while preserving every target token."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from pathlib import Path

from v20_train_core import render_trajectory
from v22_data import validate_sources
from v23_synth_intake import call_only_render

from lifemate.tool_cards import apply_tool_cards, cards_for_row, load_tool_cards


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def supervised_tokens(row):
    if len(row["input_ids"]) != len(row["labels"]):
        raise ValueError("Token and loss-mask lengths differ")
    return [
        token
        for token, label in zip(row["input_ids"], row["labels"], strict=True)
        if label != -100
    ]


def parent_ordered_row(row, reference, tokenizer, pool):
    """Recover JSON key order lost when the source message pack was sorted.

    The pinned token pack is authoritative. Parse only its existing tool specs
    and calls, require semantic equality with the message pack, then prove a
    complete byte/token round trip before adding any documentation.
    """

    def render(value):
        if pool == "SYNTH":
            return call_only_render(value, tokenizer, 16384)
        return render_trajectory(value["messages"], value["tools"], tokenizer)

    original = render(row)
    if original["input_ids"] == reference["input_ids"]:
        return row
    text = tokenizer.decode(reference["input_ids"], skip_special_tokens=False)
    blocks = re.findall(r"\n<tools>\n(.*?)\n</tools>", text, re.DOTALL)
    if len(blocks) != 1:
        raise ValueError("Pinned parent has an ambiguous tool-schema block")
    tools = [json.loads(line) for line in blocks[0].splitlines()]
    if tools != row["tools"]:
        raise ValueError("Pinned parent tools differ from the source message pack")
    restored = copy.deepcopy(row)
    restored["tools"] = tools
    assistants = re.findall(
        r"<\|im_start\|>assistant\n(.*?)<\|im_end\|>", text, re.DOTALL
    )
    messages = [m for m in restored["messages"] if m["role"] == "assistant"]
    if len(assistants) != len(messages):
        raise ValueError("Pinned parent assistant count changed")
    for message, body in zip(messages, assistants, strict=True):
        calls = [
            json.loads(raw)
            for raw in re.findall(
                r"<tool_call>\s*(.*?)\s*</tool_call>", body, re.DOTALL
            )
        ]
        expected = message.get("tool_calls", [])
        if len(calls) != len(expected):
            raise ValueError("Pinned parent tool-call count changed")
        for target, source in zip(expected, calls, strict=True):
            function = target.get("function", target)
            arguments = function["arguments"]
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            if function["name"] != source["name"] or arguments != source["arguments"]:
                raise ValueError("Source changed an assistant target")
            function["arguments"] = source["arguments"]
    roundtrip = render(restored)
    if any(
        roundtrip[key] != reference[key] for key in ("input_ids", "labels", "spans")
    ):
        raise ValueError("Source cannot reproduce the pinned parent serialization")
    return restored


def render_row(row, reference, tokenizer, cards, pool, *, dropout=0.3, seed=2026):
    """Keep synthetic historical prose masked exactly as in the parent recipe."""
    validate_sources([row], [], final_all_data=True)
    if row["id"] != reference["id"]:
        raise ValueError("Source identity differs from the pinned training row")
    row = parent_ordered_row(row, reference, tokenizer, pool)
    selected = cards_for_row(cards, pool + ":" + row["id"], dropout=dropout, seed=seed)
    tools = apply_tool_cards(row["tools"], selected)
    if pool == "SYNTH":
        rendered = call_only_render({**row, "tools": tools}, tokenizer, 16384)
    else:
        rendered = render_trajectory(row["messages"], tools, tokenizer)
    if (
        supervised_tokens(rendered) != supervised_tokens(reference)
        or [s["message_index"] for s in rendered["spans"]]
        != [s["message_index"] for s in reference["spans"]]
        or rendered.get("masked_history_message_indices", [])
        != reference.get("masked_history_message_indices", [])
    ):
        raise ValueError("Cards changed an assistant target or supervision policy")
    result = {
        k: v
        for k, v in reference.items()
        if k not in {"input_ids", "labels", "spans", "text"}
    }
    result.update({k: rendered[k] for k in ("input_ids", "labels", "spans")})
    return result, rendered["text"]


def prepare(
    repo, recipe_plan, cards_path, cards_sha256, tokenizer_path, output, resume=False
):
    from transformers import AutoTokenizer

    repo, cards_path, output = Path(repo), Path(cards_path), Path(output)
    if output.exists() and not resume:
        raise ValueError("Use a new immutable cards training pack")
    if (output / "report.json").exists():
        raise ValueError("Completed training packs are immutable")
    cards = load_tool_cards({"path": str(cards_path), "sha256": cards_sha256})
    if not cards:
        raise ValueError("Training requires the pinned cards file to be present")
    bus = json.loads((repo / "outputs/handoff/v22/datasets.json").read_text())
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != bus["template_sha256"]
    ):
        raise ValueError("Native tokenizer differs from the parent's renderer")
    pools = {
        name: bus["pools"][name]
        for name in ("GOLD_ALL", "NOISY_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED")
    }
    recipe = json.loads(Path(recipe_plan).read_text())["config"]
    if recipe["arm_name"] != "F5syn" or not recipe["arm"]["final_all_data"]:
        raise ValueError("Use the pinned all-train F5syn recipe")
    if any(
        info["training_sha256"] != recipe["pool_pins"].get(name)
        for name, info in pools.items()
    ):
        raise ValueError("Natural/noise pools differ from the frozen F5syn recipe")
    resample = bus["v24_resamples"]["W2a"]
    source = repo / resample["path"]
    if sha(source / "report.json") != resample["report_sha256"]:
        raise ValueError("W2a resample receipt differs from its bus pin")
    receipt = json.loads((source / "report.json").read_text())
    if receipt["status"] != "PASS" or not receipt.get("render_review_pass"):
        raise ValueError("Require A's reviewed W2a synthetic resample")
    pools["SYNTH"] = {
        "messages": str(source / "messages.jsonl"),
        "messages_sha256": resample["files_sha256"]["messages.jsonl"],
        "training": str(source / "training.jsonl"),
        "training_sha256": resample["files_sha256"]["training.jsonl"],
    }
    # Validate all input pins before creating an output. No evaluation labels
    # or test fixtures are read by this preparation path.
    for info in pools.values():
        for kind in ("messages", "training"):
            if sha(repo / info[kind]) != info[kind + "_sha256"]:
                raise ValueError("Parent pool changed: " + kind)
    output.mkdir(parents=True, exist_ok=resume)
    report = {
        "status": "RENDERING",
        "cards_sha256": cards_sha256,
        "dropout": 0.3,
        "dropout_seed": 2026,
        "dropout_key": "pool:row_id plus tool name and schema SHA256",
        "template_sha256": bus["template_sha256"],
        "recipe_plan_sha256": sha(recipe_plan),
        "recipe": recipe["arm"],
        "natural_source_pins_match_F5syn": True,
        "synth_resample_report_sha256": resample["report_sha256"],
        "pools": {},
        "target_tokens_unchanged": True,
        "test_rows": 0,
        "dropped_rows": 0,
    }
    if resume:
        prior = json.loads((output / "progress.json").read_text())
        if any(
            prior.get(key) != value for key, value in report.items() if key != "pools"
        ):
            raise ValueError("Cannot resume with changed training-pack inputs")
        report["pools"] = prior["pools"]
    previews = []
    for name, info in pools.items():
        messages = {}
        with (repo / info["messages"]).open() as stream:
            for line in stream:
                row = json.loads(line)
                if row["id"] in messages:
                    raise ValueError("Duplicate source ID")
                messages[row["id"]] = row
        maximum, count = 0, 0
        destination = output / (name + ".jsonl")
        completed = report["pools"].get(name)
        if completed:
            if (
                sha(destination) != completed["training_sha256"]
                or completed["source_messages_sha256"] != info["messages_sha256"]
                or completed["source_training_sha256"] != info["training_sha256"]
            ):
                raise ValueError("Completed pool differs from its resume receipt")
            reference = json.loads((repo / info["training"]).open().readline())
            _, text = render_row(
                messages[reference["id"]], reference, tokenizer, cards, name
            )
            previews.append({"pool": name, "id": reference["id"], "rendered": text})
            print(
                json.dumps({"pool": name, "reused_rows": completed["rows"]}), flush=True
            )
            continue
        if destination.exists():
            # Only an empty failed output is safe to replace without a receipt.
            if not resume or destination.stat().st_size:
                raise ValueError(
                    "Unverified partial pool must be preserved for diagnosis"
                )
            destination.unlink()
        with (
            destination.open("x") as target,
            (repo / info["training"]).open() as stream,
        ):
            for line in stream:
                reference = json.loads(line)
                row = messages.pop(reference["id"])
                rendered, text = render_row(row, reference, tokenizer, cards, name)
                maximum = max(maximum, len(rendered["input_ids"]))
                if count == 0:
                    previews.append({"pool": name, "id": row["id"], "rendered": text})
                target.write(json.dumps(rendered, separators=(",", ":")) + "\n")
                count += 1
        if messages or not count:
            raise ValueError("Every pinned source must be retained exactly once")
        report["pools"][name] = {
            "rows": count,
            "max_tokens": maximum,
            "training": destination.name,
            "training_sha256": sha(destination),
            "source_messages": info["messages"],
            "source_messages_sha256": info["messages_sha256"],
            "source_training_sha256": info["training_sha256"],
        }
        (output / "progress.json").write_text(json.dumps(report, indent=2) + "\n")
        print(
            json.dumps({"pool": name, "rows": count, "max_tokens": maximum}), flush=True
        )
    preview = output / "rendered-5.jsonl"
    preview.write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in previews)
    )
    report.update(
        status="PASS",
        rendered_examples=len(previews),
        rendered_sha256=sha(preview),
        render_review_pass=False,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return {
        "status": report["status"],
        "pools": len(pools),
        "rows": sum(p["rows"] for p in report["pools"].values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "recipe-plan",
        "cards-path",
        "cards-sha256",
        "tokenizer-path",
        "output",
    ):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--resume", action="store_true")
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
