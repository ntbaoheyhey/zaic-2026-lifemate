"""Census complete eligible v15 assistant steps without loading model weights."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_trajectories import step_examples

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def eligible_ids(original, heldout):
    train = original["partitions"]["train"]
    if len(train) != len(set(train)) or len(heldout) != len(set(heldout)):
        raise ValueError("Duplicate partition IDs")
    if not set(heldout) <= set(train):
        raise ValueError("H150 must remain inside original train")
    return sorted(set(train) - set(heldout))


def reachable_pairs(trajectory, pairs):
    asks = [
        i
        for i, step in enumerate(trajectory["steps"])
        if step["action"]["name"] == "sys.ask_missing_info"
    ]
    if asks and asks != [len(trajectory["steps"]) - 1]:
        raise ValueError("Gold calls follow a terminal ask; audit before training")
    return {row["step"]: row for row in pairs if not (asks and row["terminal"])}


def trim_post_eos(pair, tokenizer, eos_ids):
    ids = tokenizer.encode(pair["completion"], add_special_tokens=False)
    ends = [i for i, token in enumerate(ids) if token in eos_ids]
    if len(ends) != 1:
        raise ValueError("Expected exactly one supervised EOS")
    end = ends[0]
    suffix = tokenizer.decode(ids[end + 1 :])
    if suffix not in ("", "\n"):
        raise ValueError("Unexpected post-EOS content")
    completion = tokenizer.decode(ids[: end + 1])
    prefix = tokenizer.encode(pair["prompt"], add_special_tokens=False)
    full = tokenizer.encode(pair["prompt"] + completion, add_special_tokens=False)
    if full != prefix + ids[: end + 1]:
        raise ValueError("Training prefix/target token boundary changed")
    return {
        **pair,
        "completion": completion,
        "prompt_tokens": len(prefix),
        "completion_tokens": len(full) - len(prefix),
        "total_tokens": len(full),
    }


def main():
    from p11_mmr_quota import MMRQuotaBank
    from render_fewshot_training import render_source

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh output directory")
    from transformers import AutoTokenizer

    original_path = Path("outputs/splits.json")
    heldout_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    replay_report = json.loads(Path("outputs/p4-g3-gold-01/report.json").read_text())
    original = json.loads(original_path.read_text())
    heldout = json.loads(heldout_path.read_text())["ids"]
    if (
        len(heldout) != 150
        or digest(args.root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Frozen original data or H150 changed")
    if replay_report["files_sha256"][str(replay_path)] != digest(replay_path):
        raise ValueError("Cached verified replay changed")
    allowed = eligible_ids(original, heldout)
    raw = {r["id"]: r for r in read_jsonl(args.root / "train/train.jsonl")}
    replays = {r["id"]: r for r in read_jsonl(replay_path)}
    if not set(allowed) <= set(replays):
        raise ValueError("Missing eligible source replay")
    bank = MMRQuotaBank("outputs/e5-fewshot-bank-v4-02")
    if set(heldout) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout demo leak")
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    config = json.loads((args.model / "generation_config.json").read_text())
    ends = config["eos_token_id"]
    eos = {tokenizer.eos_token_id, *(ends if isinstance(ends, list) else [ends])}
    catalog = tools_from_catalog(args.root, "train")
    args.output.mkdir(parents=True)
    atomic_json(
        args.output / "plan.json",
        {
            "id": "A1-coverage",
            "eligible_ids": allowed,
            "original_sha256": digest(original_path),
            "heldout_sha256": digest(heldout_path),
            "replay_sha256": digest(replay_path),
            "code_sha256": digest(__file__),
            "arms": ["none", "mmr"],
            "context_limit": 16384,
            "generation_reserve": 256,
        },
    )
    stats = {arm: Counter() for arm in ["none", "mmr"]}
    lengths = {arm: [] for arm in stats}
    with (args.output / "lengths.jsonl").open("x") as handle:
        for sid in allowed:
            trajectory = replays[sid]
            if (
                trajectory["item"] != make_input(raw[sid], "train")
                or [s["action"] for s in trajectory["steps"]]
                != raw[sid]["label"]["tool_calls"]
            ):
                raise ValueError("Cached replay is not the frozen source")
            base = reachable_pairs(
                trajectory, step_examples(trajectory, catalog, "native", tokenizer)
            )
            arms = {
                "none": list(base.values()),
                "mmr": [
                    row
                    for row, _ in render_source(
                        trajectory, catalog, tokenizer, bank, "gold", base
                    )
                ],
            }
            for arm, pairs in arms.items():
                stats[arm]["sources"] += 1
                for pair in pairs:
                    pair = trim_post_eos(pair, tokenizer, eos)
                    size = pair["total_tokens"]
                    stats[arm].update(
                        pairs=1,
                        terminal=int(pair["terminal"]),
                        over16k=int(size > 16384),
                        inference_over16k=int(pair["prompt_tokens"] + 256 > 16384),
                        over256=int(pair["completion_tokens"] > 256),
                    )
                    lengths[arm].append(size)
                    handle.write(
                        json.dumps(
                            {
                                "source_id": sid,
                                "step": pair["step"],
                                "arm": arm,
                                "terminal": pair["terminal"],
                                **{
                                    k: pair[k]
                                    for k in [
                                        "prompt_tokens",
                                        "completion_tokens",
                                        "total_tokens",
                                    ]
                                },
                            }
                        )
                        + "\n"
                    )
            handle.flush()
            if len(lengths["none"]) % 50 < len(base):
                print(
                    json.dumps({"source": sid, "pairs": len(lengths["none"])}),
                    flush=True,
                )
    atomic_json(
        args.output / "report.json",
        {
            arm: {
                **stats[arm],
                "max_tokens": max(lengths[arm]),
                "p95_tokens": sorted(lengths[arm])[int(0.95 * (len(lengths[arm]) - 1))],
            }
            for arm in stats
        },
    )
    print((args.output / "report.json").read_text(), flush=True)


if __name__ == "__main__":
    main()
