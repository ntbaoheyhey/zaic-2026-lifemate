"""Assemble automatically accepted rationales with current-turn-only targets."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from v20_train_core import render_trajectory
from v22_data import digest, validate_sources
from v22_rationale import accepted_reason, annotate, load_sources, requests_for

from lifemate.run_io import atomic_json


def selected_rows(rows, records, tokenizer):
    requests = {
        request["id"]: request for row in rows.values() for request in requests_for(row)
    }
    accepted, seen, rejected = {}, set(), Counter()
    for record in records:
        rid = record["id"]
        if rid not in requests or rid in seen:
            raise ValueError("Unknown or duplicate rationale request")
        seen.add(rid)
        if record["accepted"] is not True:
            rejected[record.get("reason") or "teacher_filter"] += 1
            continue
        good, reason = accepted_reason(record["text"], requests[rid], tokenizer)
        if good:
            accepted[rid] = record["text"].strip()
        else:
            rejected[reason] += 1
    selected = {}
    for rid, row in rows.items():
        result = annotate(row, accepted)
        if result is not None:
            selected[rid] = result
    return selected, {
        "total_requests": len(requests),
        "attempted_requests": len(seen),
        "accepted_requests": len(accepted),
        "rejected_requests": dict(rejected),
    }


def source_coverage(rows, ids, selected):
    required = defaultdict(set)
    for rid in ids:
        required[rows[rid]["parent_id"]].add(rid)
    complete = sum(wanted <= set(selected) for wanted in required.values())
    return {
        "sources": len(required),
        "complete_sources": complete,
        "fraction": complete / len(required) if required else 0.0,
        "rows": len(ids),
        "complete_rows": sum(rid in selected for rid in ids),
    }


def build(repo, job, reasons, output):
    from transformers import AutoTokenizer

    repo, job, output = map(Path, (repo, job, output))
    datasets_path = repo / "outputs/handoff/v22/datasets.json"
    datasets = json.loads(datasets_path.read_text())
    frozen = json.loads((job / "cpu-preflight.json").read_text())
    for name, expected in frozen["pool_sha256"].items():
        if datasets["pools"][name]["messages_sha256"] != expected:
            raise ValueError("Rationale source changed after teacher preparation")
    rows, pools = load_sources(repo, datasets)
    tokenizer = AutoTokenizer.from_pretrained(
        repo / "outputs/handoff/v20/qwen3-tokenizer", local_files_only=True
    )
    records = [
        json.loads(line)
        for path in reasons
        for line in Path(path).read_text().splitlines()
        if line.strip()
    ]
    selected, report = selected_rows(rows, records, tokenizer)
    report.update(
        pools={},
        source_pool_sha256=frozen["pool_sha256"],
        reasons_sha256={
            str(Path(p).relative_to(repo)): digest(Path(p).read_bytes())
            for p in reasons
        },
        renderer="v20_train_core.render_trajectory current; history context only",
        training_test_rows=0,
    )
    output.mkdir(parents=True, exist_ok=False)
    for split in ("DEV", "ALL"):
        name = "RATIONALE_" + split
        ids = pools["GOLD_" + split] + pools["NOISY_" + split]
        values = [selected[rid] for rid in ids if rid in selected]
        validate_sources(
            values, datasets["excluded_ancestry"], final_all_data=split == "ALL"
        )
        folder = output / name
        folder.mkdir()
        messages, training = folder / "messages.jsonl", folder / "training.jsonl"
        messages.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in values)
        )
        maximum = 0
        with training.open("x") as handle:
            for row in values:
                rendered = render_trajectory(
                    row["messages"], row["tools"], tokenizer, supervision="current"
                )
                maximum = max(maximum, len(rendered["input_ids"]))
                record = {
                    k: row[k] for k in ("id", "parent_id", "kind", "function_masked")
                }
                record.update(
                    {k: rendered[k] for k in ("input_ids", "labels", "spans")}
                )
                handle.write(json.dumps(record, separators=(",", ":")) + "\n")
        info = {
            "rows": len(values),
            "kinds": dict(Counter(row["kind"] for row in values)),
            "ids": [row["id"] for row in values],
            "max_tokens": maximum,
            "messages": str(messages.relative_to(repo)),
            "training": str(training.relative_to(repo)),
            "messages_sha256": digest(messages.read_bytes()),
            "training_sha256": digest(training.read_bytes()),
            "dev_eligible_rows": sum(
                row["parent_id"] not in datasets["excluded_ancestry"] for row in values
            ),
            "coverage": source_coverage(rows, ids, selected),
            "supervision": "current",
        }
        report["pools"][name] = info
    report["ready"] = report["pools"]["RATIONALE_DEV"]["coverage"]["fraction"] >= 0.9
    atomic_json(output / "report.json", report)
    if report["ready"]:
        datasets["pools"].update(report["pools"])
        datasets["rationale_report"] = str((output / "report.json").relative_to(repo))
        atomic_json(datasets_path, datasets)
        atomic_json(
            repo / "outputs/handoff/v22/A6.done",
            {
                "report": datasets["rationale_report"],
                "coverage": report["pools"]["RATIONALE_DEV"]["coverage"],
                "automatic_filter_only": True,
            },
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "job", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--reasons", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    report = build(
        args.repo.resolve(),
        args.job.resolve(),
        [p.resolve() for p in args.reasons],
        args.output.resolve(),
    )
    print(
        json.dumps(
            {
                "ready": report["ready"],
                "pools": {k: v["coverage"] for k, v in report["pools"].items()},
            }
        )
    )
