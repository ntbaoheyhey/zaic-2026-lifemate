"""Assemble already accepted G2 evidence into model-independent trajectories.

This consumes existing verdicts without rerunning generation, replay or audits.
Masking, the final G3 mixture and authorization remain separate gated steps.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from v20_prepare_g0 import whole_messages


def digest(value):
    return hashlib.sha256(value).hexdigest()


def wording_parent(task, parents):
    parent = parents[task["parent_id"]]
    for key in (
        "initial_state",
        "reference_calls",
        "reference_results",
        "reference_hash",
        "template_id",
        "runtime_panel",
        "catalog_path",
    ):
        if task[key] != parent[key]:
            raise ValueError(f"Wording changed parent {key}")
    visible = copy.deepcopy(task["visible_input"])
    visible["request"] = parent["visible_input"]["request"]
    if visible != parent["visible_input"]:
        raise ValueError("Wording changed visible context or history")
    return parent


def assemble(repo, programs, wordings, teachers, output):
    repo, output = Path(repo).resolve(), Path(output)
    if output.exists():
        raise ValueError("Use a fresh G2 assembly output")
    assets, cache = {}, {}

    def load(relative):
        path = (repo / relative).resolve()
        relative = str(path.relative_to(repo))
        if relative not in cache:
            data = path.read_bytes()
            assets[relative] = digest(data)
            cache[relative] = json.loads(data)
        return cache[relative]

    parents, rows, seen, ids = {}, [], set(), set()
    omitted = []
    input_counts = Counter()

    def append(task, kind, source, *, steps=None, row_id=None, parent_id=None):
        row_id = row_id or task["id"]
        if row_id in ids:
            raise ValueError("Duplicate assembly row ID")
        ids.add(row_id)
        catalog = {
            tool["name"]: tool
            for app in load(task["catalog_path"])["apps"]
            for tool in app["tools"]
        }
        if steps is None:
            steps = [
                {"action": call, "result": result}
                for call, result in zip(
                    task["reference_calls"], task["reference_results"], strict=True
                )
            ]
        messages, tools, first = whole_messages(
            {"id": row_id, "item": task["visible_input"], "steps": steps}, catalog
        )
        key = digest(
            json.dumps(
                {"messages": messages, "tools": tools},
                sort_keys=True,
                ensure_ascii=False,
            ).encode()
        )
        if kind != "program" and key in seen:
            omitted.append(
                {"id": row_id, "kind": kind, "reason": "identical training row"}
            )
            return
        seen.add(key)
        rows.append(
            {
                "id": row_id,
                "parent_id": parent_id or task["id"],
                "kind": kind,
                "source": source,
                "runtime_panel": task["runtime_panel"],
                "template_id": task["template_id"],
                "messages": messages,
                "tools": tools,
                "first_current_message": first,
                "function_masked": False,
            }
        )

    for source in programs:
        source = Path(source)
        if (repo / source / "verdict.json").exists():
            verdict = load(source / "verdict.json")
            tasks = load(source / "eligible-tasks.json")
        else:
            verdict = load(source / "report.json")
            tasks = load(source / "tasks.json")
        if verdict.get("training_eligible") is not True:
            raise ValueError("Program source is not accepted")
        if len(tasks) != verdict["tasks"]:
            raise ValueError("Program verdict count differs")
        for task in tasks:
            if task.get("training_eligible") is not True or task["id"] in parents:
                raise ValueError("Ineligible or duplicate program parent")
            parents[task["id"]] = task
            input_counts["program"] += 1
            append(task, "program", str(source))

    for source in wordings:
        source = Path(source)
        verdict = load(source / "verdict.json")
        if (
            verdict.get("status") != "PASS"
            or verdict["manual_passed"] < 18
            or verdict["manual_total"] != 20
        ):
            raise ValueError("Wording source did not pass the existing gate")
        tasks = load(source / "eligible-tasks.json")
        if len(tasks) != verdict["eligible_rewrites"]:
            raise ValueError("Wording verdict count differs")
        rejected = load(source / "rejected-known.json")
        bad_ids = {r["id"] if isinstance(r, dict) else r for r in rejected}
        for task in tasks:
            if task.get("training_eligible") is not True or task["id"] in bad_ids:
                raise ValueError("Known rejected or quarantined wording")
            parent = wording_parent(task, parents)
            input_counts["wording"] += 1
            append(task, "wording", str(source), parent_id=parent["id"])

    for source in teachers:
        source = Path(source)
        verdict = load(source / "verdict.json")
        accepted = [
            r for r in load(source / "trajectories.json") if r.get("accepted") is True
        ]
        if len(accepted) != verdict["g2c_eligible"]:
            raise ValueError("Teacher verdict count differs")
        for record in accepted:
            task = parents[record["id"]]
            trajectory = record["trajectory"]
            if (
                trajectory["id"] != task["id"]
                or trajectory["state_hash"] != task["reference_hash"]
                or [s["action"] for s in trajectory["observations"]]
                != trajectory["actual_calls"]
            ):
                raise ValueError(
                    "Accepted teacher evidence differs from parent or calls"
                )
            input_counts["teacher"] += 1
            append(
                task,
                "teacher",
                str(source),
                steps=trajectory["observations"],
                row_id=task["id"] + "-teacher-" + source.name,
            )

    output.mkdir(parents=True)
    messages = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (output / "messages.jsonl").write_text(messages)
    report = {
        "stage": "Provisional accepted G2 assembly; no new task verification",
        "unique_program_tasks": len(parents),
        "accepted_inputs": dict(input_counts),
        "training_rows": len(rows),
        "row_kinds": dict(Counter(r["kind"] for r in rows)),
        "identical_variants_omitted": omitted,
        "assets_sha256": assets,
        "messages_sha256": digest(messages.encode()),
        "masking_pending_final_mix": True,
        "g3_frozen": False,
        "launch_authorized": False,
    }
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--program", action="append", required=True)
    parser.add_argument("--wording", action="append", default=[])
    parser.add_argument("--teacher", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = assemble(args.repo, args.program, args.wording, args.teacher, args.output)
    print(json.dumps({k: v for k, v in report.items() if k != "assets_sha256"}))


if __name__ == "__main__":
    main()
