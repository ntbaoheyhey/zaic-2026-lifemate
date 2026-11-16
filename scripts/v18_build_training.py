"""Render the fixed T1 leave-app-out split with train-only ASR2 and masking."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from build_trajectories import allowed_specs, render_pair
from p11_mmr_quota import MMRQuotaBank
from render_fewshot_training import CaptureBackend
from v15_coverage import trim_post_eos
from v18_function_mask import augment

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages, parse_native_plan
from lifemate.run_io import atomic_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_split(plan, raw, original, h150):
    train, heldout, asr = (
        set(plan[k]) for k in ("train_ids", "leave_app_out_ids", "asr_source_ids")
    )
    if (
        len(train) != len(plan["train_ids"])
        or len(heldout) != len(plan["leave_app_out_ids"])
        or train & heldout
        or not asr <= train
        or len(asr) * 2 != len(train)
        or not train | heldout <= set(original["partitions"]["train"]) - set(h150)
    ):
        raise ValueError("Invalid original-train-only split")
    apps = set(plan["holdout_apps"])
    if len(apps) != 6:
        raise ValueError("T1 needs the frozen six-app panel")
    for sid in train | heldout:
        excluded = bool(set(raw[sid]["context"]["installed_apps"]) & apps)
        if excluded != (sid in heldout):
            raise ValueError("Installed-app overlap across the split")
    return train, heldout, asr


def filtered_bank(source, output, train, raw, excluded_apps):
    original = json.loads((source / "manifest.json").read_text())
    if sha(source / "examples.jsonl") != original["examples_sha256"]:
        raise ValueError("Frozen demonstration bank changed")
    examples = [r for r in read_jsonl(source / "examples.jsonl") if r["id"] in train]
    if any(
        set(raw[r["id"]]["context"]["installed_apps"]) & excluded_apps for r in examples
    ):
        raise ValueError("Heldout app in demonstration source")
    output.mkdir()
    (output / "examples.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in examples)
    )
    atomic_json(
        output / "manifest.json",
        {
            **original,
            "allowed_source_ids": sorted(train),
            "examples_sha256": sha(output / "examples.jsonl"),
            "parent_manifest_sha256": sha(source / "manifest.json"),
        },
    )
    return MMRQuotaBank(output)


def render(trajectory, catalog, tokenizer, bank, mode, plan, eos):
    item = trajectory["item"]
    tools = [{"type": "function", "function": s} for s in allowed_specs(item, catalog)]
    original_names = {t["function"]["name"] for t in tools}
    excluded = set(plan["holdout_apps"])
    pool = [
        name
        for name in sorted(catalog)
        if name not in original_names
        and catalog[name]["app"]
        not in excluded | set(item["context"]["installed_apps"])
        and catalog[name]["app"] != "sys"
    ]
    messages = build_messages(item)
    capture = CaptureBackend(tokenizer)
    wrapper = FewShotBackend(
        capture, bank, item, source_id=trajectory["id"], token_budget=2048
    )
    asks = [
        i
        for i, step in enumerate(trajectory["steps"])
        if step["action"]["name"] == "sys.ask_missing_info"
    ]
    if asks and asks != [len(trajectory["steps"]) - 1]:
        raise ValueError("Calls follow a terminal ask")
    for index, step in enumerate([*trajectory["steps"], None]):
        if step is None and asks:
            break
        wrapper.complete(messages, tools=tools, max_tokens=256, deadline=float("inf"))
        selected = wrapper.turns[-1]["source_ids"]
        if trajectory["id"] in selected or not set(selected) <= set(plan["train_ids"]):
            raise ValueError("Self or heldout demonstration")
        assistant = {"role": "assistant", "content": ""}
        if step is not None:
            assistant["tool_calls"] = [
                {
                    "id": f"call_{index}_0",
                    "type": "function",
                    "function": step["action"],
                }
            ]
        seed = int.from_bytes(
            hashlib.sha256(
                f"{plan['seed']}:{trajectory['id']}:{index}".encode()
            ).digest()[:8],
            "big",
        )
        rng = random.Random(seed)
        distractors = rng.sample(pool, rng.randint(0, min(4, len(pool))))
        expanded = copy.deepcopy(tools)
        visible = copy.deepcopy(capture.messages)
        prefix, context_text = visible[0]["content"].rsplit("\nCURRENT CONTEXT:\n", 1)
        context = json.loads(context_text)
        for name in distractors:
            spec = catalog[name]
            expanded.append(
                {
                    "type": "function",
                    "function": {
                        k: spec[k]
                        for k in ("name", "description", "parameters", "returns")
                        if k in spec
                    },
                }
            )
            if spec["app"] not in context["installed_apps"]:
                context["installed_apps"].append(spec["app"])
        visible[0]["content"] = (
            prefix
            + "\nCURRENT CONTEXT:\n"
            + json.dumps(context, ensure_ascii=False, separators=(",", ":"))
        )
        augmented = augment(
            visible, assistant, expanded, seed=seed, mask_ratio=plan["mask_ratio"]
        )
        pair = render_pair(
            augmented["messages"], augmented["target"], augmented["tools"], tokenizer
        )
        pair = trim_post_eos(pair, tokenizer, eos)
        masked_catalog = {
            s["function"]["name"]: s["function"] for s in augmented["tools"]
        }
        completion = tokenizer.decode(
            tokenizer.encode(pair["completion"], add_special_tokens=False)[:-1]
        )
        parsed, _ = parse_native_plan(completion, masked_catalog)
        expected = [c["function"] for c in augmented["target"].get("tool_calls", [])]
        if parsed != expected:
            raise ValueError("Rendered target differs from renamed real action")
        yield (
            {
                "id": f"{trajectory['id']}:{index}",
                "source_id": trajectory["id"],
                "step": index,
                "terminal": step is None,
                "controller": "native",
                "input_mode": mode,
                **pair,
            },
            {
                "masked": augmented["masked"],
                "distractors": len(distractors),
                "demo_ids": selected,
            },
        )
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


def build(args):
    from transformers import AutoTokenizer

    if args.output.exists():
        raise ValueError("Use a fresh output directory")
    plan = json.loads(args.plan.read_text())
    original_path = Path("outputs/splits.json")
    original = json.loads(original_path.read_text())
    if (
        sha(original_path) != plan["source_split_sha256"]
        or sha(args.root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Frozen original training data changed")
    raw = {r["id"]: r for r in read_jsonl(args.root / "train/train.jsonl")}
    h150 = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )["ids"]
    train, heldout, asr = verify_split(plan, raw, original, h150)
    transcript_report = json.loads((args.transcripts / "report.json").read_text())
    if transcript_report["status"] != "complete" or transcript_report["provenance"][
        "plan_sha256"
    ] != sha(args.plan):
        raise ValueError("ASR2 transcripts do not belong to the fixed T1 plan")
    transcripts = json.loads((args.transcripts / "transcripts.json").read_text())
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    replay_report = json.loads(Path("outputs/p4-g3-gold-01/report.json").read_text())
    if sha(replay_path) != replay_report["files_sha256"][str(replay_path)]:
        raise ValueError("Verified ToolEnv replay changed")
    replays = {r["id"]: r for r in read_jsonl(replay_path)}
    args.output.mkdir(parents=True)
    bank = filtered_bank(
        args.bank, args.output / "fewshot", train, raw, set(plan["holdout_apps"])
    )
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    generation_path = args.model / "generation_config.json"
    generation = (
        json.loads(generation_path.read_text())["eos_token_id"]
        if generation_path.exists()
        else tokenizer.eos_token_id
    )
    eos = {
        tokenizer.eos_token_id,
        *(generation if isinstance(generation, list) else [generation]),
    }
    catalog = tools_from_catalog(args.root, "train")
    counts, lengths, sources = Counter(), [], set()
    with (args.output / "pairs.jsonl").open("x") as output:
        for number, sid in enumerate(sorted(train), 1):
            trajectory = copy.deepcopy(replays[sid])
            if (
                trajectory["item"] != make_input(raw[sid], "train")
                or [s["action"] for s in trajectory["steps"]]
                != raw[sid]["label"]["tool_calls"]
            ):
                raise ValueError("Replay is not the original source")
            mode = "asr" if sid in asr else "gold"
            trajectory["item"] = make_input(
                raw[sid], "train", transcripts if sid in asr else None
            )
            for row, audit in render(
                trajectory, catalog, tokenizer, bank, mode, plan, eos
            ):
                if row["total_tokens"] > 16384 or row["prompt_tokens"] + 256 > 16384:
                    raise ValueError("Augmented example exceeds the context cap")
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                counts.update(
                    {
                        "pairs": 1,
                        mode: 1,
                        "masked": int(audit["masked"]),
                        "distractors": audit["distractors"],
                    }
                )
                lengths.append(row["total_tokens"])
                sources.add(sid)
            if number % 50 == 0:
                print(json.dumps({"sources": number, **counts}), flush=True)
    if sources != train:
        raise ValueError("Missing training source")
    atomic_json(
        args.output / "report.json",
        {
            "status": "complete",
            "sources": len(sources),
            "asr_sources": len(asr),
            "leave_app_out_sources": len(heldout),
            "holdout_apps": plan["holdout_apps"],
            **counts,
            "maximum_tokens": max(lengths),
            "pairs_sha256": sha(args.output / "pairs.jsonl"),
            "plan_sha256": sha(args.plan),
            "transcript_sha256": sha(args.transcripts / "transcripts.json"),
            "replay_sha256": sha(replay_path),
            "renderer_sha256": sha(__file__),
            "masking_sha256": sha(Path(__file__).with_name("v18_function_mask.py")),
            "bank": bank.pin,
            "labels_in_agent_input": False,
            "evaluation_labels_uploaded": False,
            "parser_verified_pairs": counts["pairs"],
            "optimizer_updates": 200,
        },
    )
    print((args.output / "report.json").read_text(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "model", "plan", "transcripts", "bank", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    build(parser.parse_args())
