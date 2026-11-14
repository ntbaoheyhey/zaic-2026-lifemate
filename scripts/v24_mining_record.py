"""Publish pinned, locally scored mining rows without inventing missing outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from autopilot_state import locked
from v22_results import append_results
from v24_mining_prepare import file_sha
from v24_mining_score import score_collected

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def checked_report(repo, mining, shard, output):
    collection = repo / "outputs/kaggle" / shard["job"] / "collected/collection.json"
    if not collection.exists():
        return None
    destination = output / f"p{shard['index']}"
    if not destination.exists():
        score_collected(repo, mining, shard["index"], destination)
    report = load(destination / "report.json")
    rows_path = destination / "rows.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text().splitlines()]
    observed = [row["id"] for row in rows]
    allowed = shard["ids"]
    if (
        report["job"] != shard["job"]
        or load(collection)["job"] != shard["job"]
        or load(collection)["remote_status"]
        not in {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}
        or report["collection_sha256"] != file_sha(collection)
        or report["plan_sha256"] != shard["plan_sha256"]
        or report["plan_sha256"]
        != file_sha(collection.parent.parent / "launch/plan.local.json")
        or report["scoring_sha256"] != shard["scoring_sha256"]
        or report["scoring_sha256"]
        != file_sha(mining / f"p{shard['index']}" / "scoring.jsonl")
        or report["rows_sha256"] != file_sha(rows_path)
        or len(observed) != len(set(observed))
        or observed != [sid for sid in allowed if sid in set(observed)]
        or any(row["job"] != shard["job"] for row in rows)
        or any(type(row["passed"]) is not bool for row in rows)
        or report["measured"] != len(rows)
        or report["expected"] != len(allowed)
        or report["passed"] != sum(row["passed"] for row in rows)
        or report["failed"] != sum(not row["passed"] for row in rows)
        or report["unobserved_ids"] != [sid for sid in allowed if sid not in observed]
    ):
        raise ValueError("Mining score differs from its pinned terminal evidence")
    return report, rows, destination / "report.json", load(collection)


def record(repo, mining, output):
    repo, mining, output = (Path(path).resolve() for path in (repo, mining, output))
    manifest = load(mining / "manifest.json")
    ids = [sid for shard in manifest["shards"] for sid in shard["ids"]]
    jobs = [shard["job"] for shard in manifest["shards"]]
    if (
        manifest["training"] is not False
        or len(ids) != manifest["rows"]
        or len(ids) != len(set(ids))
        or len(jobs) != len(set(jobs))
        or any(sid.startswith(("public_", "private_")) for sid in ids)
        or any(shard["rows"] != len(shard["ids"]) for shard in manifest["shards"])
    ):
        raise ValueError("Require distinct synthetic sources and mining jobs")
    output.mkdir(parents=True, exist_ok=True)
    completed, rows, measurements = {}, [], []
    for shard in manifest["shards"]:
        checked = checked_report(repo, mining, shard, output)
        if checked is None:
            continue
        report, observed, report_path, collection = checked
        rows.extend(observed)
        completed[shard["job"]] = {
            "status": collection["remote_status"],
            "measured": report["measured"],
            "passed": report["passed"],
            "failed": report["failed"],
            "report": report_path.relative_to(repo).as_posix(),
            "report_sha256": file_sha(report_path),
        }
        measurements.append(
            {
                "session": "A",
                "time": collection["time"],
                "checkpoint": report["checkpoint"],
                "arm": "V7-mining",
                "sources_seen": report["measured"],
                "metric": "SYNTH_HARD@50",
                "value": report["score"],
                "timeouts": report["timeouts"],
                "empty": None,
                "asr": "gold",
                "watchdog": 50,
                "job": shard["job"],
                **{
                    key: report[key]
                    for key in ("expected", "measured", "passed", "failed")
                },
                "execution_errors": report["execution_errors"],
                "unobserved": len(report["unobserved_ids"]),
                "report_sha256": file_sha(report_path),
                "purpose": "Synthetic hard-example selection; not a public score",
            }
        )
    if not completed:
        return {"status": "IN_PROGRESS", "terminal_shards": 0, "measured": 0}
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    pin = hashlib.sha256(payload.encode()).hexdigest()
    combined = output / f"combined-{pin[:16]}.jsonl"
    if combined.exists() and combined.read_text() != payload:
        raise ValueError("Preserve existing combined mining evidence")
    combined.write_text(payload)
    status = "COMPLETE" if len(rows) == len(ids) else "PARTIAL"
    if len(completed) != len(jobs):
        status = "IN_PROGRESS"
    summary = {
        "status": status,
        "terminal_shards": len(completed),
        "expected_sources": len(ids),
        "measured": len(rows),
        "passed": sum(row["passed"] for row in rows),
        "failed": sum(not row["passed"] for row in rows),
        "unobserved": len(ids) - len(rows),
        "path": combined.relative_to(repo).as_posix(),
        "result_path": combined.relative_to(repo).as_posix(),
        "sha256": pin,
        "result_sha256": pin,
        "manifest_sha256": file_sha(mining / "manifest.json"),
        "evaluation_labels_uploaded": False,
        "public_or_private_test_sources": 0,
    }
    bus = repo / "outputs/handoff/v22"
    added = append_results(bus / "RESULTS.jsonl", measurements)
    handoff = bus / "A2C.json"
    with locked(handoff):
        document = load(handoff)
        previous = document.get("hard_example_run", {})
        shards = previous.get("shards", manifest["shards"])
        document["hard_example_run"] = {
            **previous,
            **summary,
            "shards": [{**s, **completed.get(s["job"], {})} for s in shards],
            "next": "C may filter measured failures only; unobserved sources are not failures. Hard-example pack due Sunday09:00 VN.",
        }
        document["updated_at"] = datetime.now().astimezone().isoformat()
        atomic_json(handoff, document)
    return {**summary, "measurements_added": added}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "mining", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(record(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
