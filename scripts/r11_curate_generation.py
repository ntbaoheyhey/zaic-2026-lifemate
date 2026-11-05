"""Apply explicit local semantic reviews to replay-verified R3 CUDA shards.

This does not relax the pilot yield gate, repair targets, or train a model.
The collection report binds every accepted trajectory to its remote inputs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from r11_curate_rationalization import row_digest, select_reviewed
from r11_rationalize import digest
from render_fewshot_training import verify_paths

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def verified_source(directory):
    directory = Path(directory)
    source, report_path = (
        directory / "stripped-trajectories.jsonl",
        directory / "report.json",
    )
    if directory.is_absolute():
        raise ValueError("Use relative source paths")
    report = json.loads(report_path.read_text())
    verify_paths(report["input_sha256"])
    verify_paths(report["files_sha256"])
    if (
        report["files_sha256"].get(str(source)) != digest(source)
        or report.get("input_and_observation_replay_verified") is not True
        or not isinstance(report.get("job"), str)
        or type(report.get("sources")) is not int
        or report["sources"] < 1
        or report.get("tasks") != 4 * report["sources"]
    ):
        raise ValueError("Require a complete replay-verified CUDA collection")
    rows = read_jsonl(source)
    indexed = {r["id"]: r for r in rows}
    details = {r["id"]: r for r in report["details"]}
    if (
        len(rows) != report["kept_unique_trajectories"]
        or len(indexed) != len(rows)
        or len(details) != len(report["details"])
        or indexed.keys() != details.keys()
        or any(
            type(d.get("exact_gold_calls")) is not bool
            or d.get("row_sha256") != row_digest(indexed[key])
            for key, d in details.items()
        )
        or sum(not d["exact_gold_calls"] for d in details.values())
        != report["non_gold_needing_semantic_review"]
    ):
        raise ValueError("Trajectory inventory differs from collection audit")
    return source, report_path, report, rows


def curate(directory, review_path, output):
    review_path, output = Path(review_path), Path(output)
    if output.exists() or review_path.is_absolute() or output.is_absolute():
        raise ValueError("Use relative inputs and a fresh output")
    source, report_path, report, rows = verified_source(directory)
    review = json.loads(review_path.read_text())
    if review.get("source_sha256") != digest(source) or review.get(
        "audit_sha256"
    ) != digest(report_path):
        raise ValueError("Semantic review is stale or belongs to another shard")
    kept, decisions = select_reviewed(rows, report, review["decisions"])
    output.mkdir(parents=True)
    trajectory_path = output / "trajectories.jsonl"
    with trajectory_path.open("x") as handle:
        for row in kept:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    result = {
        "time": timestamp(),
        "job": report["job"],
        "input_trajectories": len(rows),
        "trajectories": len(kept),
        "source_count": len({r["source_id"] for r in kept}),
        "no_call_trajectories": sum(not r["steps"] for r in kept),
        "non_gold_reviewed": len(decisions),
        "excluded": [r["id"] for r in decisions if not r["keep"]],
        "decisions": decisions,
        "input_sha256": {
            str(path): digest(path) for path in (source, report_path, review_path)
        },
        "files_sha256": {str(trajectory_path): digest(trajectory_path)},
        "scope": (
            "Explicit local TRAIN semantic review; unmodified retained targets; "
            "no change to pilot gate or measured CUDA yield; no model-quality claim."
        ),
    }
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = curate(args.source, args.review, args.output)
    print(
        json.dumps(
            {k: result[k] for k in ("trajectories", "non_gold_reviewed", "excluded")}
        )
    )


if __name__ == "__main__":
    main()
