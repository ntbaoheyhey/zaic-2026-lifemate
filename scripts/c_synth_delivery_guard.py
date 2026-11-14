"""Pin prior deliveries so overlapping intake stages cannot miss duplicates."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path


def source_paths(synth):
    """Map logical source names to plain or losslessly archived deliveries."""
    accepted = Path(synth) / "accepted"
    paths = {}
    for pattern in ("*-sources.jsonl", "*-sources.jsonl.gz"):
        for path in accepted.glob(pattern):
            name = path.name.removesuffix(".gz")
            if name in paths:
                raise ValueError("Duplicate source representations: " + name)
            paths[name] = path
    return dict(sorted(paths.items()))


def iter_sources(synth, *, exclude_batch=None):
    """Keep every delivered source in deduplication after archival."""
    for name, path in source_paths(synth).items():
        if name == f"{exclude_batch}-sources.jsonl":
            continue
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                if line.strip():
                    yield json.loads(line)


def source_pins(synth):
    """Pin logical bytes, so lossless compression preserves existing receipts."""
    pins = {}
    for name, path in source_paths(synth).items():
        digest = hashlib.sha256()
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        pins[name] = digest.hexdigest()
    return pins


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
