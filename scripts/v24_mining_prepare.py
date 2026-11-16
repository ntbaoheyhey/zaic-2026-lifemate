"""Seal gold-text mining from accepted synthetic sources, keeping labels local."""

from __future__ import annotations

import argparse
import base64
import hashlib
import heapq
import json
from pathlib import Path

from v22_jobs import digest, seal
from v23_synth_hold import accepted_hold_assets, encoded
from v23_synth_intake import audit_pass, text_key, view_name

from lifemate.run_io import atomic_json


def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def select_rows(repo, count):
    """Sample distinct clean sources across every pinned batch with bounded RAM."""
    bus = Path(repo) / "outputs/handoff/v22"
    data = json.loads((bus / "datasets.json").read_text())
    handoff = json.loads((bus / "C2A.json").read_text())
    entries = {entry["batch"]: entry for entry in handoff["synth_batches"]}
    exclusions = set(handoff.get("synth_quality_exclusions", {}).get("row_ids", []))
    reference = set()
    for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"):
        record = data["pools"][name]
        path = Path(repo) / record["messages"]
        if file_sha(path) != record["messages_sha256"]:
            raise ValueError("Reference messages differ from their pin")
        with path.open() as stream:
            reference.update(text_key(json.loads(line)) for line in stream)
    heap, ids, parents, snapshot = [], set(), set(), []
    for batch in data["synth_batches"]:
        entry = entries[batch["batch"]]
        path = Path(repo) / batch["messages"]
        if (
            batch["status"] != "AS1_PASS"
            or not batch["private_group_verified"]
            or not batch["uploaded_bytes_verified"]
            or entry["leak_check"] != "pass"
            or not audit_pass(entry["audit"])
            or batch["input_sha256"] != entry["sha256"]
            or file_sha(Path(repo) / entry["path"]) != entry["sha256"]
            or file_sha(path) != batch["files_sha256"][path.name]
        ):
            raise ValueError("Require the exact audited and privately pinned batch")
        snapshot.append(
            {k: batch[k] for k in ("batch", "input_sha256", "files_sha256")}
        )
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row["id"].startswith(("public_", "private_")) or row[
                    "parent_id"
                ].startswith(("public_", "private_")):
                    raise ValueError("Test source cannot enter mining")
                if row["id"] in exclusions or view_name(row) != "clean":
                    continue
                if row["id"] in ids or row["parent_id"] in parents:
                    raise ValueError("Require distinct invented sources")
                ids.add(row["id"])
                parents.add(row["parent_id"])
                if text_key(row) in reference:
                    raise ValueError("Synthetic source duplicates train or REPLAY")
                key = int(digest(("v24-V7:" + row["id"]).encode()), 16)
                item = (-key, row["id"], row)
                if len(heap) < count:
                    heapq.heappush(heap, item)
                elif key < -heap[0][0]:
                    heapq.heapreplace(heap, item)
    if len(heap) != count:
        raise ValueError("Insufficient accepted sources for the declared mining run")
    return [item[2] for item in sorted(heap, reverse=True)], snapshot


def without_labels(assets):
    """Return upload assets and a separate local-only scoring payload."""
    result = dict(assets)
    scoring = result.pop("synth-hold/scoring.jsonl")
    manifest = json.loads(result["synth-hold/manifest.json"])
    del manifest["files_sha256"]["scoring.jsonl"]
    manifest.update(evaluation_labels_uploaded=False, final_states_uploaded=False)
    result["synth-hold/manifest.json"] = encoded(manifest)
    return result, scoring


def prepare(repo, model_plan, spec_path, output, *, count=5000, parts=4):
    repo, output = Path(repo), Path(output)
    if output.exists() or count < parts or parts < 1:
        raise ValueError("Require a new mining plan with nonempty shards")
    rows, snapshot = select_rows(repo, count)
    parent = json.loads(Path(model_plan).read_text())
    spec = json.loads(Path(spec_path).read_text())
    if spec["alpha"] != 1.0:
        raise ValueError("Mining requires alpha one")
    code = Path(__file__).resolve().parents[1]
    sources = {
        path.relative_to(code).as_posix(): path.read_bytes()
        for pattern in ("scripts/*.py", "src/lifemate/**/*.py")
        for path in code.glob(pattern)
    }
    sources["spec.json"] = encoded(spec)
    output.mkdir(parents=True)
    manifest = {"training": False, "rows": count, "batches": snapshot, "shards": []}
    for index in range(parts):
        subset = rows[index::parts]
        assets, scoring = without_labels(accepted_hold_assets(repo, subset))
        files = {**sources, **assets}
        job = f"v24a-hard-p{index}-01"
        plan = {key: parent[key] for key in ("model", "packages", "template_sha256")}
        plan.update(
            job=job,
            authorization="USER-APPROVED v24-A V7",
            training=False,
            hard_wall_seconds=5400,
            files={
                name: base64.b64encode(value).decode() for name, value in files.items()
            },
            pins={name: digest(value) for name, value in files.items()},
        )
        destination = repo / "kaggle/jobs" / job
        report = seal(plan, sources["scripts/v24_mining.py"], destination)
        report.update(
            passed=True,
            rows=len(subset),
            invented_fixtures_only=True,
            evaluation_labels_uploaded=False,
            final_states_uploaded=False,
        )
        atomic_json(destination / "cpu-preflight.json", report)
        local = output / f"p{index}"
        local.mkdir()
        (local / "scoring.jsonl").write_bytes(scoring)
        (local / "sources.jsonl").write_bytes(b"".join(encoded(row) for row in subset))
        # The same runtime and initial states allow scoring predictions locally.
        for name, content in assets.items():
            target = local / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        manifest["shards"].append(
            {
                "job": job,
                "index": index,
                "rows": len(subset),
                "ids": [r["id"] for r in subset],
                "plan_sha256": report["plan_sha256"],
                "scoring_sha256": digest(scoring),
            }
        )
    atomic_json(output / "manifest.json", manifest)
    return {
        "rows": count,
        "batches": len(snapshot),
        "jobs": parts,
        "labels_uploaded": False,
        "gpu_jobs_launched": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "model-plan", "spec-path", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--count", type=int, default=5000)
    parser.add_argument("--parts", type=int, default=4)
    args = parser.parse_args()
    print(json.dumps(prepare(**vars(args))))


if __name__ == "__main__":
    main()
