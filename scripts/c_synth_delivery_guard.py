"""Pin prior deliveries so overlapping intake stages cannot miss duplicates."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def source_pins(synth):
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((Path(synth) / "accepted").glob("*-sources.jsonl"))
    }


def require_unchanged_sources(synth, expected):
    if expected is None or source_pins(synth) != expected:
        raise ValueError(
            "Prior deliveries changed since staging; restage and repeat the audit"
        )


def rejected_replacement(base, batch, replaces):
    """A replacement is allowed only for the exact entry A rejected."""
    if not replaces:
        return None
    if replaces == batch:
        raise ValueError("A replacement needs a new batch name")
    base = Path(base)
    handoff = json.loads((base / "C2A.json").read_text())
    entry = next(
        (r for r in handoff.get("synth_batches", []) if r["batch"] == replaces),
        None,
    )
    if entry is None:
        raise ValueError("Replacement batch is not an existing delivery")
    answer = json.loads((base / "A2C.json").read_text())
    feedback = [
        r for r in answer.get("synth_feedback", []) if r.get("batch") == replaces
    ]
    rejection = next(
        (
            r
            for r in reversed(feedback)
            if r.get("status") == "REJECTED"
            and r.get("input_sha256") == entry["sha256"]
        ),
        None,
    )
    uploaded = answer.get("synth_intake", {}).get("uploaded_batches", [])
    if (
        rejection is None
        or replaces in uploaded
        or any(r.get("status") == "AS1_PASS" for r in feedback)
    ):
        raise ValueError("Replacement requires A's exact rejection and no acceptance")
    return {"batch": replaces, "sha256": entry["sha256"]}
