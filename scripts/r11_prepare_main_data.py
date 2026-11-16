"""Recover complete main-training trajectories and real ASR inputs on CPU.

Use only existing main training exposures; replay each unique source once and
compare its observations. Labels remain local. No model inference or training.
"""

from __future__ import annotations

import argparse
import copy
import json
from collections import Counter
from pathlib import Path

from prepare_r5_recipe import complete_groups
from r11_rationalize import digest

from lifemate.data import load_runtime, make_input, read_jsonl
from lifemate.run_io import atomic_json, timestamp


def reconstruct(groups, raw, replays, transcripts, runtime, root):
    verified = {}
    result = []
    for sid, mode in sorted(groups):
        row, replay = raw[sid], replays[sid]
        if replay["item"] != make_input(row, "train"):
            raise ValueError("Cached original input changed")
        if sid not in verified:
            env = runtime.ToolEnv("train", sid, root=root)
            expected = copy.deepcopy(env.get_state())
            expected.update(copy.deepcopy(row["label"]["final_state"]))
            calls = row["label"]["tool_calls"]
            if [step["action"] for step in replay["steps"]] != calls:
                raise ValueError("Cached original action sequence changed")
            for step in replay["steps"]:
                action = step["action"]
                observed = env.call(action["name"], action.get("arguments", {}))
                if observed != step["result"] or observed.get("ok") is False:
                    raise ValueError("Cached original observation failed real replay")
            if (
                env.get_tool_calls() != calls
                or env.get_state_hash() != runtime.state_hash(expected)
            ):
                raise ValueError("Original main trajectory failed call/hash replay")
            verified[sid] = env.get_state_hash()
        result.append(
            {
                "id": f"{sid}:main:{mode}",
                "source_id": sid,
                "input_mode": mode,
                "item": make_input(
                    row, "train", transcripts if mode == "asr" else None
                ),
                "steps": copy.deepcopy(replay["steps"]),
                "replay_hash": verified[sid],
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Use a fresh relative output")
    paths = [
        Path(p)
        for p in (
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
            "outputs/e5-training-bundle-v4-01/report.json",
        )
    ]
    original, partition, heldout, old = [json.loads(p.read_text()) for p in paths]
    allowed = set(partition["partitions"]["train"]) - set(heldout["ids"])
    if allowed & set(partition["partitions"]["train-heldout"]) or not allowed <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("Training source overlap")
    if digest(args.root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Dataset fingerprint changed")
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    transcript_path = Path("outputs/p4-train-asr-01/checkpoint.json")
    pairs_path = Path("outputs/e5-training-bundle-v4-01/train-ready.jsonl")
    for path in (replay_path, transcript_path, *paths[:2]):
        if digest(path) != old["input_sha256"][str(path)]:
            raise ValueError("Original training input fingerprint changed")
    if digest(pairs_path) != old["files_sha256"][str(pairs_path)]:
        raise ValueError("Original training pairs fingerprint changed")
    raw = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in allowed
    }
    groups = complete_groups(
        read_jsonl(pairs_path),
        {sid: len(r["label"]["tool_calls"]) for sid, r in raw.items()},
        allowed,
        8072,
    )
    checkpoint = json.loads(transcript_path.read_text())
    if checkpoint["status"] != "complete":
        raise ValueError("Real training ASR cache is incomplete")
    transcripts = {r["audio"]: r["text"] for r in checkpoint["records"]}
    replays = {r["id"]: r for r in read_jsonl(replay_path)}
    trajectories = reconstruct(
        groups, raw, replays, transcripts, load_runtime(args.root, "train"), args.root
    )
    args.output.mkdir(parents=True)
    output = args.output / "trajectories.jsonl"
    with output.open("x") as handle:
        for row in trajectories:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = {
        "created_at": timestamp(),
        "trajectories": len(trajectories),
        "source_count": len({r["source_id"] for r in trajectories}),
        "modes": dict(Counter(r["input_mode"] for r in trajectories)),
        "no_call_trajectories": sum(not r["steps"] for r in trajectories),
        "input_sha256": {
            str(p): digest(p)
            for p in [
                *paths,
                replay_path,
                transcript_path,
                pairs_path,
                Path(__file__).relative_to(Path.cwd()),
            ]
        },
        "files_sha256": {str(output): digest(output)},
        "scope": "Existing main train exposures only; complete trajectories; real ToolEnv observations/hash; real train ASR; no heldout or model run. Balance empty after rendering.",
    }
    atomic_json(args.output / "report.json", report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "trajectories",
                    "source_count",
                    "modes",
                    "no_call_trajectories",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
