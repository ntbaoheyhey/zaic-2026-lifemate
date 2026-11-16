"""Audit frozen FT completion targets against train labels, without training."""

import argparse
import collections
import hashlib
import json
from pathlib import Path

from diagnose_v10 import selected

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Keep prior audit immutable")
    train = {r["id"]: r for r in selected(args.root, "train")}
    agent_ids = {r["id"] for r in selected(args.root, "train-heldout")}
    report = {}
    for role in ("main", "fast"):
        path = Path(f"outputs/kaggle/v6-ft-{role}-epoch-01/dataset/train.jsonl")
        records = read_jsonl(path)
        source_ids = {r["source_id"] for r in records}
        if not source_ids <= train.keys():
            raise ValueError("Training data includes forbidden partition")
        first = [r for r in records if r["step"] == 0]
        empty_first = [r for r in first if "<tool_call>" not in r["completion"]]
        wrong = [
            r["id"] for r in empty_first if train[r["source_id"]]["label"]["tool_calls"]
        ]
        report[role] = {
            "source": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "examples": len(records),
            "source_samples": len(source_ids),
            "no_tool_tag_completions": sum(
                "<tool_call>" not in r["completion"] for r in records
            ),
            "terminal_completions": sum(r["terminal"] for r in records),
            "step0_examples": len(first),
            "step0_no_tool_tag": len(empty_first),
            "step0_empty_unique_sources": len({r["source_id"] for r in empty_first}),
            "premature_empty_target_ids": wrong,
            "agent150_train_overlap": len(source_ids & agent_ids),
            "modes": dict(collections.Counter(r["input_mode"] for r in records)),
            "terminal_example": next(r["completion"] for r in records if r["terminal"]),
            "caveat": "Descriptive data audit. Terminal examples are expected after actions; frequency alone does not prove a causal stopping bias.",
        }
    atomic_json(args.output, report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
