"""Training-label consistency audit, not an agent or a competition scorer.

Use exactly one official ToolEnv per train sample. get_state is used only
for the training/debug comparison documented by the supplied README.
No direct environment-file access; no public-test execution or labelling.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.root / "train"))
    from zaic_tools import ToolEnv
    from zaic_tools.utils import state_hash

    rows = [
        json.loads(line)
        for line in (args.root / "train/train.jsonl").read_text().splitlines()
        if line.strip()
    ]
    started = time.monotonic()
    report = {
        "scope": "gold replay on train only; NOT model accuracy or official F1",
        "samples": len(rows),
        "calls": 0,
        "schema_rejections": [],
        "tool_result_mismatches": [],
        "canonical_final_state_mismatches": [],
        "raw_changed_state_mismatches": [],
        "call_log_mismatches": [],
        "gold_noop_call_count": 0,
    }
    for row in rows:
        env = ToolEnv("train", row["id"], root=args.root)
        before = env.get_state()  # allowed training/debug API, never agent input
        expected = copy.deepcopy(before)
        expected.update(copy.deepcopy(row["label"]["final_state"]))
        calls = row["label"]["tool_calls"]
        results = []
        for i, call in enumerate(calls):
            result = env.call(call["name"], call.get("arguments", {}))
            results.append(result)
            report["calls"] += 1
            if result.get("ok") is False:
                report["schema_rejections"].append(
                    {
                        "id": row["id"],
                        "index": i,
                        "tool": call["name"],
                        "error": result.get("error"),
                    }
                )
            if result.get("done") is False:
                report["gold_noop_call_count"] += 1
        after = env.get_state()
        changed = {k: v for k, v in after.items() if v != before.get(k)}
        if results != row["label"]["tool_results"]:
            report["tool_result_mismatches"].append(row["id"])
        if env.get_state_hash() != state_hash(expected):
            report["canonical_final_state_mismatches"].append(row["id"])
        if changed != row["label"]["final_state"]:
            report["raw_changed_state_mismatches"].append(row["id"])
        if env.get_tool_calls() != calls:
            report["call_log_mismatches"].append(row["id"])
    report["wall_seconds"] = round(time.monotonic() - started, 3)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
