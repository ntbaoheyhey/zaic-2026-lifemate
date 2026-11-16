"""Freeze teacher novelty references, then report all fixed terminal attempt slots."""

import argparse
import collections
import hashlib
import json
import statistics
from pathlib import Path

from v13_teacher import digest
from v13_teacher_metrics import (
    generation_boundaries,
    multi_record_bindings,
    semantic_signature,
)

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp

REFERENCES = (
    Path("outputs/v11-r3-expanded-curated-01/trajectories.jsonl"),
    Path("outputs/v11-r4-entities-grounded-cpu911-03/trajectories.jsonl"),
)


def prepare(root, pilot, output):
    if output.exists():
        raise ValueError("Preserve prior metric definitions")
    catalog = tools_from_catalog(root, "train")
    inputs = read_jsonl(pilot / "inputs.jsonl")
    references = {
        row["id"]: {
            semantic_signature(
                [s["action"] for s in row["builder_only_original_trajectory"]],
                catalog,
            )
        }
        for row in inputs
    }
    counts = {}
    for path in REFERENCES:
        rows = read_jsonl(path)
        counts[str(path)] = len(rows)
        for row in rows:
            sid = row.get("source_id", row["id"].split(":")[0])
            if sid in references:
                references[sid].add(
                    semantic_signature([s["action"] for s in row["steps"]], catalog)
                )
    paths = [
        *REFERENCES,
        pilot / "plan.json",
        pilot / "inputs.jsonl",
        Path("scripts/v13_teacher_report.py"),
        Path("scripts/v13_teacher_metrics.py"),
        Path("scripts/v13_teacher.py"),
    ]
    atomic_json(
        output / "plan.json",
        {
            "ticket": "T-005",
            "created_at": timestamp(),
            "source_sha256": {str(p): digest(p) for p in paths},
            "catalog_sha256": digest(root / "train/train_tools_catalog.json"),
            "reference_counts": counts,
            "references": {sid: sorted(values) for sid, values in references.items()},
            "audit_seed": "v13-teacher-audit-01:",
            "binding_policy": "Only earlier generation batches are solver-visible; proxy awaits ARCH review",
        },
    )


def complete_slots(rows, inputs):
    expected = [f"{source['id']}:{variant}" for source in inputs for variant in (0, 1)]
    if len(expected) != 100 or [r["id"] for r in rows] != expected:
        raise ValueError("Require every fixed attempt once and in frozen order")
    return expected


def report(root, pilot, output):
    if (output / "report.json").exists():
        raise ValueError("Preserve prior report")
    plan = json.loads((output / "plan.json").read_text())
    for p, expected in plan["source_sha256"].items():
        if digest(p) != expected:
            raise ValueError("Frozen metric/reference source changed")
    if digest(root / "train/train_tools_catalog.json") != plan["catalog_sha256"]:
        raise ValueError("Catalog changed")
    run = json.loads((pilot / "run.json").read_text())
    if run["status"] != "complete" or run["completed_slots"] != 100:
        raise ValueError("Do not inspect incomplete pilot outcomes")
    inputs, rows = (
        read_jsonl(pilot / "inputs.jsonl"),
        read_jsonl(pilot / "journal.jsonl"),
    )
    complete_slots(rows, inputs)
    catalog = tools_from_catalog(root, "train")
    accepted = [r for r in rows if r["self_consistency_pass"]]
    novelty, bindings, signatures = [], [], []
    for row in accepted:
        a, b = row["solver_a"], row["solver_b"]
        if not a["ok"] or not b["ok"]:
            raise ValueError("Accepted failed solver")
        signature = semantic_signature(a["actual_calls"], catalog)
        signatures.append(signature)
        if signature and signature not in {
            tuple(v) for v in plan["references"][row["source_id"]]
        }:
            novelty.append(row["id"])
        matches = multi_record_bindings(
            row["request"],
            a["observations"],
            catalog,
            generation_indices=generation_boundaries(a),
        )
        # The second pass is equally required to expose matching generation logs.
        generation_boundaries(b)
        if matches:
            bindings.append({"id": row["id"], "candidates": matches})
    audit = sorted(
        (r["id"] for r in accepted),
        key=lambda ident: hashlib.sha256(
            (plan["audit_seed"] + ident).encode()
        ).digest(),
    )[:20]
    seconds = [
        r[s]["elapsed_seconds"]
        for r in rows
        for s in ("solver_a", "solver_b")
        if s in r
    ]
    result = {
        "ticket": "T-005",
        "time": timestamp(),
        "attempts": len(rows),
        "self_consistency_accepted": len(accepted),
        "automatic_verified_yield": len(accepted) / 100,
        "correctness": "pending ARCH semantic audit; automatic agreement is not correctness",
        "source_coverage": len({r["source_id"] for r in accepted}),
        "novel_tasks": novelty,
        "novel_unique_signatures": len(
            {signatures[i] for i, r in enumerate(accepted) if r["id"] in novelty}
        ),
        "duplicate_accepted_signatures": len(signatures) - len(set(signatures)),
        "multi_record_candidate_tasks": bindings,
        "multi_record_correctly_bound": None,
        "audit20_ids": audit,
        "strata": {
            s: {
                "attempted": sum(r["stratum"] == s for r in rows),
                "accepted": sum(r["stratum"] == s for r in accepted),
            }
            for s in ("action", "ask", "no-call")
        },
        "accepted_ask": sum(
            any(
                c["name"] == "sys.ask_missing_info"
                for c in r["solver_a"]["actual_calls"]
            )
            for r in accepted
        ),
        "accepted_no_call": sum(not r["solver_a"]["actual_calls"] for r in accepted),
        "failures": dict(
            collections.Counter(reason for r in rows for reason in r.get("reasons", []))
        ),
        "solver_seconds": {
            "count": len(seconds),
            "median": statistics.median(seconds) if seconds else None,
            "maximum": max(seconds, default=None),
        },
        "peak_mlx_gib": max(r["memory"]["mlx_peak_gib"] for r in rows),
        "artifact_bytes": sum(
            p.stat().st_size for p in pilot.rglob("*") if p.is_file()
        ),
        "journal_sha256": digest(pilot / "journal.jsonl"),
        "plan_sha256": digest(output / "plan.json"),
        "decision": "ARCH review required; no scale-up or student training authorized",
    }
    atomic_json(output / "report.json", result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "attempts",
                    "self_consistency_accepted",
                    "source_coverage",
                    "novel_unique_signatures",
                    "peak_mlx_gib",
                )
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "report"))
    for name in ("root", "pilot", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    (prepare if a.action == "prepare" else report)(a.root, a.pilot, a.output)
