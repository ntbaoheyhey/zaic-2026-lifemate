"""CPU contract audit using scripted gold programs, never a model-quality score.

Only original train sources are replayed. This checks that the new declarative
controller can preserve supplied calls/state and bind unique observed IDs. It
does not select rules, train a model, or upload the gold-derived programs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from lifemate.data import load_runtime, make_input, select_rows, tools_from_catalog
from lifemate.plan_execute import run_agent
from lifemate.run_io import atomic_json


def leaves(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from leaves(child, (*path, key))
    elif isinstance(value, list):
        for key, child in enumerate(value):
            yield from leaves(child, (*path, key))
    else:
        yield value, list(path)


def scripted_plan(row, catalog, runtime, root):
    env = runtime.ToolEnv("train", row["id"], root=root)
    steps, known, bound = [], [], 0
    for index, action in enumerate(row["label"]["tool_calls"]):
        arguments = copy.deepcopy(action.get("arguments", {}))
        props = catalog[action["name"]].get("parameters", {}).get("properties", {})
        for key, value in arguments.items():
            if not props.get(key, {}).get("x-ref") or not isinstance(value, str):
                continue
            matches = [
                (sid, path)
                for sid, seen, path in known
                if type(seen) is type(value) and seen == value
            ]
            if len(matches) == 1:
                source, path = matches[0]
                arguments[key] = {"$ref": source, "path": path}
                bound += 1
        ident = f"s{index}"
        steps.append({"id": ident, "tool": action["name"], "arguments": arguments})
        result = env.call(action["name"], action.get("arguments", {}))
        if (
            isinstance(result, dict)
            and result.get("ok") is True
            and result.get("done") is not False
        ):
            known.extend((ident, value, path) for value, path in leaves(result))
    expected = {"tool_calls": env.get_tool_calls(), "state_hash": env.get_state_hash()}
    return {"steps": steps, "complete": True}, expected, bound


class ScriptedBackend:
    def __init__(self, plan):
        self.plan = plan
        self.calls = 0

    def complete(self, messages, **kwargs):
        self.calls += 1
        if self.calls != 1:
            raise RuntimeError("CPU audit has no model to replan")
        return json.dumps(self.plan, ensure_ascii=False)


def audit(root, manifest, output):
    if output.exists():
        raise ValueError("Use a new audit output directory")
    rows = select_rows(root, "train", manifest, "train")
    if len(rows) != 1081:
        raise ValueError("This audit requires all original 1081 training sources")
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    records = []
    for row in rows:
        plan, expected, bound = scripted_plan(row, catalog, runtime, root)
        prediction, trace = run_agent(
            make_input(row, "train"),
            catalog,
            runtime.ToolEnv("train", row["id"], root=root),
            ScriptedBackend(plan),
            max_steps=1,
        )
        records.append(
            {
                "id": row["id"],
                "calls_match": prediction["tool_calls"] == expected["tool_calls"],
                "state_match": prediction["state_hash"] == expected["state_hash"],
                "bound_arguments": bound,
                "gold_calls": len(plan["steps"]),
                "history": bool(row.get("history")),
                "stop_reason": trace["stop_reason"],
                "validation_errors": [
                    e["validation_error"]
                    for e in trace["trace"]
                    if "validation_error" in e
                ],
            }
        )
    report = {
        "kind": "scripted gold-program CPU contract audit; NOT model inference or accuracy",
        "sources": len(records),
        "original_partition": "train",
        "model_loaded": False,
        "calls_match": sum(r["calls_match"] for r in records),
        "state_match": sum(r["state_match"] for r in records),
        "bound_arguments": sum(r["bound_arguments"] for r in records),
        "sources_with_binding": sum(r["bound_arguments"] > 0 for r in records),
        "stop_reasons": dict(Counter(r["stop_reason"] for r in records)),
        "dataset_sha256": hashlib.sha256(
            (root / "train/train.jsonl").read_bytes()
        ).hexdigest(),
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "controller_sha256": hashlib.sha256(
            (Path(__file__).parents[1] / "src/lifemate/plan_execute.py").read_bytes()
        ).hexdigest(),
        "limitations": [
            "Gold constructs the program; these results are not LLM accuracy.",
            "Unique exact-value bindings do not prove semantic record selection.",
            "No dev/validation/public source replayed; no training artifact produced.",
        ],
    }
    output.mkdir(parents=True)
    atomic_json(output / "sources.private.json", records)
    atomic_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.manifest, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
