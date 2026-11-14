"""Score completed synthetic mining locally; never label unobserved rows as failures."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from job_status import complete_rows
from v20_g1_evaluate import verify_files
from v20_score_g0 import rollout_metric
from v24_mining_prepare import file_sha

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def paired_rows(collected, ids):
    predictions, traces = {}, {}
    allowed = set(ids)
    if len(allowed) != len(ids) or any(
        sid.startswith(("public_", "private_")) for sid in ids
    ):
        raise ValueError("Require distinct synthetic sources")
    for index in (0, 1):
        for target, suffix in ((predictions, ".jsonl"), (traces, ".traces.jsonl")):
            for row in complete_rows(collected / f"mining-p{index}{suffix}"):
                if row["id"] not in allowed or row["id"] in target:
                    raise ValueError("Unexpected or duplicate mining ID")
                target[row["id"]] = row
    measured = [sid for sid in ids if sid in predictions and sid in traces]
    return measured, {
        "complete": True,
        "expected": len(measured),
        "predictions": {sid: predictions[sid] for sid in measured},
        "traces": {sid: traces[sid] for sid in measured},
    }


def outcomes(details, job):
    rows = []
    for detail in details:
        score = detail["score_with_recorded_timeouts"]
        passed = (
            detail["state_match"]
            and score >= 1 - 1e-12
            and not detail["timed_out"]
            and not detail["execution_error"]
        )
        rows.append(
            {
                "id": detail["id"],
                "job": job,
                "passed": passed,
                "score": score,
                **{
                    key: detail[key]
                    for key in (
                        "state_match",
                        "timed_out",
                        "execution_error",
                        "elapsed_seconds",
                    )
                },
            }
        )
    return rows


def score_collected(repo, mining, index, output):
    repo, mining, output = Path(repo), Path(mining), Path(output)
    if output.exists():
        raise ValueError("Preserve an existing mining score")
    manifest = json.loads((mining / "manifest.json").read_text())
    if manifest["training"] is not False:
        raise ValueError("Mining must be inference only")
    record = next(row for row in manifest["shards"] if row["index"] == index)
    job, ids = record["job"], record["ids"]
    if Path(job).name != job or record["rows"] != len(ids):
        raise ValueError("Invalid mining job identity")
    launched = repo / "outputs/kaggle" / job / "launch"
    collected = launched.parent / "collected"
    local = mining / f"p{index}"
    plan_path = launched / "plan.local.json"
    if file_sha(plan_path) != record["plan_sha256"] or file_sha(
        local / "scoring.jsonl"
    ) != record["scoring_sha256"]:
        raise ValueError("Mining plan or local-only labels changed")
    plan = json.loads(plan_path.read_text())
    provenance = json.loads((collected / "input-provenance.json").read_text())
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    if (
        plan["training"] is not False
        or plan["authorization"] != "USER-APPROVED v24-A V7"
        or provenance["job"] != job
        or provenance["training"] is not False
        or provenance["evaluation_labels_uploaded"] is not False
        or provenance["final_states_uploaded"] is not False
        or provenance["file_pins"] != plan["pins"]
        or provenance["spec"] != spec
        or spec["alpha"] != 1
    ):
        raise ValueError("Mining provenance differs from the sealed inference plan")
    collection = json.loads((collected / "collection.json").read_text())
    if collection["job"] != job or collection["remote_status"] not in {
        "COMPLETE",
        "ERROR",
        "CANCELLED",
        "CANCEL_ACKNOWLEDGED",
    }:
        raise ValueError("Collect a terminal mining job before scoring")
    for name, pin in collection["files_sha256"].items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or file_sha(path) != pin:
            raise ValueError("Collected mining evidence changed")
    evidence = {"input-provenance.json"} | {
        path.name for path in collected.glob("mining-p*.jsonl")
    }
    if not evidence <= collection["files_sha256"].keys():
        raise ValueError("Unpinned mining evidence cannot be scored")
    bundle = local / "synth-hold"
    bundle_manifest = json.loads((bundle / "manifest.json").read_text())
    if bundle_manifest["ids"] != ids or not bundle_manifest["invented_fixtures_only"]:
        raise ValueError("Local scoring fixture differs from the mining shard")
    verify_files(bundle, bundle_manifest["files_sha256"])
    for name, pin in bundle_manifest["files_sha256"].items():
        if plan["pins"].get("synth-hold/" + name) != pin:
            raise ValueError("Local runtime differs from the inference runtime")
    raw = {row["id"]: row for row in read_jsonl(local / "scoring.jsonl")}
    if set(raw) != set(ids):
        raise ValueError("Local scoring labels do not match the declared sources")
    measured, panel = paired_rows(collected, ids)
    root = bundle / "data"
    score = (
        rollout_metric(
            panel,
            measured,
            root,
            raw,
            tools_from_catalog(root, "train"),
            load_runtime(root, "train"),
        )
        if measured
        else {"details": []}
    )
    rows = outcomes(score["details"], job)
    output.mkdir(parents=True)
    path = output / "rows.jsonl"
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    report = {
        "job": job,
        "checkpoint": "F5-c1646-alpha1",
        "status": "COMPLETE" if len(measured) == len(ids) else "PARTIAL",
        "expected": len(ids),
        "measured": len(measured),
        "passed": sum(row["passed"] for row in rows),
        "failed": sum(not row["passed"] for row in rows),
        "unobserved_ids": [sid for sid in ids if sid not in set(measured)],
        "score": score.get("score"),
        "timeouts": sum(row["timed_out"] for row in rows),
        "execution_errors": sum(row["execution_error"] for row in rows),
        "rows_sha256": file_sha(path),
        "collection_sha256": file_sha(collected / "collection.json"),
        "plan_sha256": record["plan_sha256"],
        "scoring_sha256": record["scoring_sha256"],
        "evaluation_labels_uploaded": False,
        "test_sources": 0,
    }
    atomic_json(output / "report.json", report)
    return {key: value for key, value in report.items() if key != "unobserved_ids"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "mining", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--index", type=int, required=True)
    print(json.dumps(score_collected(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
