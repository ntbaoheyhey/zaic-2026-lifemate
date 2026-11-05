"""Apply explicit train-only semantic reviews without changing the R3 yield gate.

The provided state hash omits free text. A maximum scorer result therefore does
not authorize an unreviewed non-gold target for SFT. Retained rows are copied
verbatim; this step cannot repair a rollout or turn a rejected row into gold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from r11_rationalize import digest
from render_fewshot_training import verify_paths

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def row_digest(row):
    return hashlib.sha256(
        json.dumps(row, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def select_reviewed(rows, audit, reviews):
    """Require a fingerprinted, explained decision for every non-gold target."""
    indexed = {row["id"]: row for row in rows}
    details = {row["id"]: row for row in audit["details"]}
    if (
        len(indexed) != len(rows)
        or len(details) != len(audit["details"])
        or indexed.keys() != details.keys()
        or audit.get("input_and_observation_replay_verified") is not True
    ):
        raise ValueError("Complete unique replay-audited trajectory inventory required")
    needed = {key for key, detail in details.items() if not detail["exact_gold_calls"]}
    reviewed = {row["id"]: row for row in reviews}
    if len(reviewed) != len(reviews) or reviewed.keys() != needed:
        raise ValueError(
            "Review every non-gold target exactly once and no other target"
        )
    for key, decision in reviewed.items():
        if (
            decision.get("row_sha256") != row_digest(indexed[key])
            or type(decision.get("keep")) is not bool
            or not isinstance(decision.get("reason"), str)
            or not decision["reason"].strip()
        ):
            raise ValueError("Review must pin the unmodified trajectory and explain it")
    kept = [
        row for row in rows if row["id"] not in needed or reviewed[row["id"]]["keep"]
    ]
    return kept, [reviewed[row["id"]] for row in rows if row["id"] in needed]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or any(
        path.is_absolute()
        for path in (args.source, args.audit, args.review, args.output)
    ):
        raise ValueError("Use relative inputs and a fresh output")
    source = args.source / "stripped-trajectories.jsonl"
    source_report = args.source / "report.json"
    report = json.loads(source_report.read_text())
    audit = json.loads(args.audit.read_text())
    review = json.loads(args.review.read_text())
    verify_paths(report["files_sha256"])
    verify_paths(audit["input_sha256"])
    if (
        report["samples"] != 64
        or audit["pilot_yield"]["samples"] != 64
        or audit["input_sha256"].get(str(source)) != digest(source)
        or audit["input_sha256"].get(str(source_report)) != digest(source_report)
        or review.get("source_sha256") != digest(source)
        or review.get("audit_sha256") != digest(args.audit)
        or any(report.get(key) != value for key, value in audit["pilot_yield"].items())
    ):
        raise ValueError("Full64 audit, review and frozen source identities must agree")
    rows = read_jsonl(source)
    if len(rows) != report["kept_unique_trajectories"]:
        raise ValueError("Accepted trajectory count differs from the frozen report")
    kept, decisions = select_reviewed(rows, audit, review["decisions"])
    args.output.mkdir(parents=True)
    output = args.output / "trajectories.jsonl"
    with output.open("x") as handle:
        for row in kept:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    result = {
        "time": timestamp(),
        "input_trajectories": len(rows),
        "trajectories": len(kept),
        "non_gold_reviewed": len(decisions),
        "excluded": [row["id"] for row in decisions if not row["keep"]],
        "source_count": len({row["source_id"] for row in kept}),
        "no_call_trajectories": sum(not row["steps"] for row in kept),
        "pilot_yield_unchanged": audit["pilot_yield"],
        "decisions": decisions,
        "input_sha256": {
            str(path): digest(path)
            for path in (
                source,
                source_report,
                args.audit,
                args.review,
                Path(__file__).relative_to(Path.cwd()),
            )
        },
        "files_sha256": {str(output): digest(output)},
        "scope": "Explicit semantic review on train only; original rollouts and frozen expansion gate unchanged; no target edits, model run or quality gain",
    }
    atomic_json(args.output / "report.json", result)
    print(
        json.dumps(
            {
                key: result[key]
                for key in ("trajectories", "non_gold_reviewed", "excluded")
            }
        )
    )


if __name__ == "__main__":
    main()
