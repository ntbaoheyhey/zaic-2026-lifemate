"""Stage measured synthetic failures using immutable, validated original labels.

This prepares a local candidate only. The strict leak check and C2A/C2D handoff are
separate, mandatory steps. Missing measurements never become failed examples.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DEADLINE = datetime(2026, 11, 15, 9, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
SEED = "v24-C-hard-examples-20261114"


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or digest(path) != expected:
        raise ValueError("Input SHA256 differs from the supplied handoff pin")
    return Path(path)


def publish_handoff(root, entry, leak_receipt):
    """Publish the same reviewed hard pack to A and D, preserving their buses.

    Call only after the manual audit and strict leak check. A scanner pass by
    itself does not authorize a new pack: the staging validator and source
    provenance remain mandatory.
    """
    if datetime.now(DEADLINE.tzinfo) >= DEADLINE:
        raise ValueError("Hard-example delivery deadline has passed")
    if entry.get("leak_check") != "pass" or not entry.get("time"):
        raise ValueError("Require an explicitly reviewed, timestamped handoff")
    root = Path(root).resolve()
    path = (root / entry["path"]).resolve()
    if not path.is_relative_to(root / "outputs/handoff/v22/C"):
        raise ValueError("Hard examples must be a C-owned pack")
    pinned(path, entry["sha256"])
    if type(entry.get("rows")) is not int or not 0 < entry["rows"] <= 3000:
        raise ValueError("Invalid hard-example row count")
    if sum(1 for _ in read_rows(path)) != entry["rows"]:
        raise ValueError("Hard-example row count differs from the handoff")
    receipt = json.loads(Path(leak_receipt).read_text())
    if receipt.get("leak_check") != "pass" or not any(
        (root / item["path"]).resolve() == path and item["sha256"] == entry["sha256"]
        for item in receipt.get("files", [])
    ):
        raise ValueError("Strict leak receipt does not cover these exact bytes")
    pending = []
    for name in ["C2A.json", "C2D.json"]:
        bus = root / "outputs/handoff/v22" / name
        value = json.loads(bus.read_text()) if bus.exists() else {"session": "C"}
        value["hard_examples"] = entry
        value["updated_at"] = entry["time"]
        pending.append((bus, json.dumps(value, indent=2) + "\n"))
    # Both payloads are prepared before any mutation. Each replacement is atomic;
    # an interrupted pair can be completed by repeating this idempotent operation.
    for bus, value in pending:
        temporary = bus.with_suffix(".json.tmp")
        temporary.write_text(value)
        temporary.replace(bus)


def read_rows(path):
    with Path(path).open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def source_jobs(manifest):
    if manifest.get("training") is not False:
        raise ValueError("Require an inference-only mining manifest")
    jobs = {}
    for shard in manifest["shards"]:
        if shard["rows"] != len(shard["ids"]):
            raise ValueError("Shard count differs from its source list")
        for sid in shard["ids"]:
            if not re.fullmatch(r"syn-[A-Za-z0-9-]+", sid) or sid in jobs:
                raise ValueError("Require unique clean invented source IDs")
            jobs[sid] = shard["job"]
    if len(jobs) != manifest["rows"] or not jobs:
        raise ValueError("Mining manifest count differs from source coverage")
    return jobs


def measured_failures(outcomes, jobs):
    measured, failed = set(), set()
    for row in outcomes:
        sid = row["id"]
        if sid not in jobs or sid in measured or row.get("job") != jobs[sid]:
            raise ValueError("Unknown, repeated or wrong-job measured source")
        if any(
            type(row.get(k)) is not bool
            for k in ("passed", "state_match", "timed_out", "execution_error")
        ):
            raise ValueError("Measurement flags must be explicit booleans")
        score, elapsed = row.get("score"), row.get("elapsed_seconds")
        if (
            type(score) not in (int, float)
            or not math.isfinite(score)
            or not 0 <= score <= 1
            or type(elapsed) not in (int, float)
            or not math.isfinite(elapsed)
            or elapsed < 0
        ):
            raise ValueError("Require finite measured score and elapsed time")
        passed = (
            row["state_match"]
            and score >= 1 - 1e-12
            and not row["timed_out"]
            and not row["execution_error"]
        )
        if row["passed"] != passed:
            raise ValueError("Passed flag disagrees with the measured result")
        measured.add(sid)
        if not passed:
            failed.add(sid)
    return failed, {
        "expected": len(jobs),
        "measured": len(measured),
        "failed": len(failed),
        "passed": len(measured) - len(failed),
        "unobserved": len(jobs) - len(measured),
    }


def residual_source_jobs(manifest, manifest_sha256, residual, previous, combined):
    """Bind a pinned residual run only to original sources not previously measured."""
    jobs = source_jobs(manifest)
    measured_failures(previous, jobs)
    if residual.get("original_manifest_sha256") != manifest_sha256 or residual.get(
        "batches"
    ) != manifest.get("batches"):
        raise ValueError("Residual run differs from the original source manifest")
    prior = {row["id"]: row for row in previous}
    remaining = source_jobs(residual)
    if set(remaining) != set(jobs) - set(prior):
        raise ValueError("Residual run must cover exactly the unobserved sources")
    current = {row["id"]: row for row in combined}
    if any(current.get(sid) != row for sid, row in prior.items()):
        raise ValueError("A previously measured outcome changed or disappeared")
    return {**jobs, **remaining}


def original_rows(manifest, handoff, root, failed):
    """Read C's pinned accepted files, never predictions or reconstructed labels."""
    entries = {e["batch"]: e for e in handoff["synth_batches"]}
    excluded = set(handoff.get("synth_quality_exclusions", {}).get("row_ids", []))
    candidates, origins = {}, []
    for item in manifest["batches"]:
        entry = entries[item["batch"]]
        if entry["sha256"] != item["input_sha256"] or entry.get("leak_check") != "pass":
            raise ValueError("Mining batch differs from the accepted leak-checked pin")
        path = (root / entry["path"]).resolve()
        if not path.is_relative_to(
            (root / "outputs/handoff/v22/synth/accepted").resolve()
        ):
            raise ValueError("Training sources must be original accepted batches")
        pinned(path, entry["sha256"])
        origins.append({"batch": item["batch"], "sha256": entry["sha256"]})
        for row in read_rows(path):
            sid = row["id"]
            if sid not in failed or sid in excluded:
                continue
            if (
                sid in candidates
                or row.get("view") != "clean"
                or row.get("parent_id") != sid
                or row.get("validation_row", {}).get("id") != sid
            ):
                raise ValueError("Failure does not map to one unchanged clean source")
            candidates[sid] = row
    if set(candidates) != failed - excluded:
        raise ValueError(
            "A measured failure is absent from its original accepted batch"
        )
    return candidates, origins, len(failed & excluded)


def stratified(rows, checked, limit=3000):
    if not 1 <= limit <= 3000 or len(rows) != len(checked):
        raise ValueError("Require matched validator evidence and at most 3000 rows")
    groups = defaultdict(list)
    rejected = Counter()
    for row, result in zip(rows, checked, strict=True):
        if not result["pass"]:
            rejected[result["reason"]] += 1
            continue
        meta = row["validation_row"]["meta"]
        key = (
            meta.get("app") or min(result["apps"]),
            meta.get("family") or result["family"],
        )
        groups[key].append(row)
    total = sum(map(len, groups.values()))
    target = min(total, limit)
    keys = sorted(groups)
    # Reserve one per stratum, then distribute remaining capacity proportionally.
    allocation = {k: int(target >= len(keys)) for k in keys}
    remaining = target - sum(allocation.values())
    capacity = {k: len(groups[k]) - allocation[k] for k in keys}
    denominator = sum(capacity.values())
    fractions = {}
    for key in keys:
        share = remaining * capacity[key] / denominator if denominator else 0
        allocation[key] += int(share)
        fractions[key] = share - int(share)
    for key in sorted(keys, key=lambda k: (-fractions[k], k))[
        : target - sum(allocation.values())
    ]:
        allocation[key] += 1
    selected = []
    coverage = []
    for key in keys:
        group = sorted(
            groups[key],
            key=lambda r: hashlib.sha256((SEED + r["id"]).encode()).digest(),
        )
        selected.extend(group[: allocation[key]])
        coverage.append(
            {
                "app": key[0],
                "family": key[1],
                "available": len(group),
                "selected": allocation[key],
            }
        )
    return selected, {"eligible": total, "rejected": dict(rejected), "strata": coverage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "outcomes", "directory"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("manifest-sha256", "outcomes-sha256"):
        parser.add_argument("--" + name, required=True)
    for name in ("residual-manifest", "previous-outcomes"):
        parser.add_argument("--" + name, type=Path)
        parser.add_argument("--" + name + "-sha256")
    args = parser.parse_args()
    if datetime.now(DEADLINE.tzinfo) >= DEADLINE:
        parser.error("The authorized hard-example delivery deadline has passed")
    root = Path("outputs").resolve().parent
    destination = args.directory.resolve()
    if destination.exists() or not destination.is_relative_to(
        (root / "outputs/handoff/v22/C").resolve()
    ):
        parser.error("Use a new C-owned directory")
    manifest = json.loads(pinned(args.manifest, args.manifest_sha256).read_text())
    outcome_path = pinned(args.outcomes, args.outcomes_sha256)
    outcomes = list(read_rows(outcome_path))
    jobs = source_jobs(manifest)
    residual_evidence = None
    residual_args = [
        args.residual_manifest,
        args.residual_manifest_sha256,
        args.previous_outcomes,
        args.previous_outcomes_sha256,
    ]
    if any(residual_args):
        if not all(residual_args):
            parser.error(
                "Residual intake requires both manifest and prior outcome pins"
            )
        residual = json.loads(
            pinned(args.residual_manifest, args.residual_manifest_sha256).read_text()
        )
        previous = list(
            read_rows(pinned(args.previous_outcomes, args.previous_outcomes_sha256))
        )
        jobs = residual_source_jobs(
            manifest, args.manifest_sha256, residual, previous, outcomes
        )
        residual_evidence = {
            "manifest_sha256": args.residual_manifest_sha256,
            "previous_outcomes_sha256": args.previous_outcomes_sha256,
            "previous_measured": len(previous),
            "previous_outcomes_unchanged": True,
            "previously_unobserved_sources": residual["rows"],
        }
    failures, counts = measured_failures(outcomes, jobs)
    handoff = json.loads((root / "outputs/handoff/v22/C2A.json").read_text())
    candidates, origins, excluded = original_rows(manifest, handoff, root, failures)
    sys.path.insert(0, str(root / "outputs/handoff/v22/synth/pack-v1"))
    from validate_synth import batch

    ordered = [candidates[sid] for sid in sorted(candidates)]
    checked, validation = batch(ordered, fmt="trainer", jobs=1)
    selected, distribution = stratified(ordered, checked)
    destination.mkdir(parents=True)
    path = destination / "hard-examples.jsonl"
    path.write_text(
        "".join(
            json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"
            for r in selected
        )
    )
    receipt = {
        "time": datetime.now(DEADLINE.tzinfo).isoformat(),
        "status": "STAGED_REQUIRES_STRICT_LEAK_CHECK_AND_HANDOFF",
        "rows": len(selected),
        "sha256": digest(path),
        "manifest_sha256": args.manifest_sha256,
        "outcomes_sha256": args.outcomes_sha256,
        "measurements": counts,
        "historical_exclusions": excluded,
        "original_batches": origins,
        "selection_seed": SEED,
        "distribution": distribution,
        "validation": validation,
        "label_rule": "Unchanged clean rows from SHA256-pinned accepted batches; no prediction content copied into labels or prompts",
        "public_or_private_test_inputs": False,
        "leak_check": "pending",
    }
    if residual_evidence:
        receipt["residual_run"] = residual_evidence
    (destination / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(
        json.dumps(
            {"rows": len(selected), "status": receipt["status"], "measurements": counts}
        )
    )


if __name__ == "__main__":
    main()
