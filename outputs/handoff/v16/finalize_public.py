"""Finalize two complete exact-package public shards using existing validators."""

import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from kaggle_public_shards import merge_actual_shards
from make_submission import make_submission
from validate_submission import validate
from v15_panel import append_result
from lifemate.data import read_jsonl


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", choices=["01", "02"])
    args = parser.parse_args()
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    ids = [row["id"] for row in read_jsonl(root / "public_test/public_test.jsonl")]
    assert len(ids) == len(set(ids)) == 634
    shards, reports = [], []
    gate_parent = None
    for index in range(2):
        job = Path("outputs/kaggle") / f"v16-s2-pipeline03-public-p{index}-{args.revision}"
        result = job / "results"
        preflight = json.loads((job / "preflight.json").read_text())
        collection = json.loads((result / "collection.json").read_text())
        assert collection["job"] == job.name and collection["status"] == "COMPLETE"
        for item in collection["files"]:
            assert digest(result / item["path"]) == item["sha256"]
        assert digest(result / "package.json") == preflight["package_sha256"]
        if gate_parent is None:
            gate_parent = Path(preflight["gate_parent"])
        assert Path(preflight["gate_parent"]) == gate_parent
        shards.append({
            "run": json.loads((result / "predictions.run.json").read_text()),
            "selection": json.loads((job / "selection.json").read_text()),
            "predictions": read_jsonl(result / "predictions.jsonl"),
            "traces": read_jsonl(result / "predictions.traces.jsonl"),
        })
        reports.append((job, preflight, digest(result / "collection.json")))
    gate = json.loads((gate_parent / "results/a152-gate.json").read_text())
    gate_run = json.loads((gate_parent / "results/predictions.run.json").read_text())
    predictions, traces = merge_actual_shards(shards, ids, gate_run, gate)
    assert [row["id"] for row in predictions] == ids
    assert len(predictions) == 634
    output = Path("outputs/submissions") / f"v16-pipeline03-package-{args.revision}"
    output.mkdir(exist_ok=False)
    for name, rows in [("predictions.jsonl", predictions), ("predictions.traces.jsonl", traces)]:
        (output / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    converted = make_submission(output / "predictions.jsonl", output / "submission.jsonl", root)
    assert converted["do_nothing_fills"] == 0
    checked = validate(output / "submission.jsonl", root, traces=output / "predictions.traces.jsonl")
    summary = {
        "id": output.name, "created_at": datetime.datetime.now().astimezone().isoformat(),
        "package_sha256": gate["package_sha256"], "entrypoint_sha256": gate["entrypoint_sha256"],
        "gate": str(gate_parent / "results/a152-gate.json"), "gate_score": gate["score"],
        "conversion": converted, "validation": checked, "public_score": None,
        "purpose": "Exact-package confirmation only; no public tuning",
        "current_cleanup_package": args.revision == "02", "portal_submitted": False,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (output / "description-en.txt").write_text(
        "LifeMate pipeline-03 exact-package confirmation: ASR2 checkpoint 792, main checkpoint 200, "
        "MMR demonstrations, FP16, offline native tool controller and 30-second watchdog. "
        "634 ordered unique IDs; actual calls only; zero filled samples. Public score pending.\n"
    )
    (output / "description-vi.txt").write_text(
        "Xác nhận gói LifeMate pipeline-03: ASR2 checkpoint 792, main checkpoint 200, "
        "ví dụ MMR, FP16, bộ điều khiển công cụ offline và watchdog 30 giây. "
        "Đủ 634 ID đúng thứ tự, chỉ có lời gọi thực tế, không điền bù mẫu. Chờ điểm public.\n"
    )
    for (job, preflight, collection_sha), shard in zip(reports, shards, strict=True):
        append_result(Path("outputs/handoff/v16/RESULTS.jsonl"), {
            "id": job.name, "panel": "public317", "config": shard["run"]["config"]["controller"],
            "hashes": {"package": preflight["package_sha256"], "collection": collection_sha},
            "score": None, "CI95": None, "delta": None,
            "empty": sum(not row["tool_calls"] for row in shard["predictions"]),
            "timeouts": sum(bool(row.get("timed_out")) for row in shard["traces"]),
            "P95": None, "decision": "Complete exact-package shard; validated combined file; user upload and public score pending",
            "submission": str(output / "submission.jsonl"),
        })
    journal = Path("research/lifemate/public-submissions.md")
    with journal.open("a") as handle:
        handle.write(f"\n| {output.name} | Exact package `{gate['package_sha256'][:8]}` | Validated 634/634; zero fills; user upload pending | `{converted['sha256']}` | Pending |\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
