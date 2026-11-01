"""Atomic checkpoints and an append-only aggregate experiment journal."""

from __future__ import annotations

import argparse
import copy
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def now():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="seconds")


@contextmanager
def locked(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def atomic_write(path, value):
    path = Path(path)
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def update_state(path, transform):
    """Serialize read-modify-write; reject invalid budgets before replacement."""
    path = Path(path)
    with locked(path):
        state = json.loads(path.read_text()) if path.exists() else {}
        updated = transform(copy.deepcopy(state))
        for key, limit in (("dev_b_uses", 6), ("validation_uses", 2)):
            value = updated.get(key, 0)
            if type(value) is not int or not 0 <= value <= limit:
                raise ValueError(f"{key} must be between 0 and {limit}")
            if value < state.get(key, 0):
                raise ValueError(f"Cannot decrease {key}")
        updated["last_update"] = now()
        atomic_write(path, updated)
        return updated


def append_experiment(path, event):
    """One completed/failed aggregate record per run, never edit previous rows."""
    required = {"id", "partition", "commit", "decision", "reason"}
    if not required <= event.keys():
        raise ValueError(f"Missing journal fields: {sorted(required - event.keys())}")
    forbidden = {
        "messages",
        "transcript",
        "transcripts",
        "tool_calls",
        "arguments",
        "label",
        "final_state",
    }
    if forbidden & event.keys():
        raise ValueError("Raw sample data must not be in the aggregate journal")
    payload = json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n"
    path = Path(path)
    with locked(path):
        rows = path.read_text().splitlines() if path.exists() else []
        if any(json.loads(row)["id"] == event["id"] for row in rows):
            raise ValueError("Run already journaled")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", default="outputs/autopilot-state.json")
    parser.add_argument("--patch", help="JSON file containing top-level updates")
    args = parser.parse_args()
    if args.patch:
        patch = json.loads(Path(args.patch).read_text())
        state = update_state(args.path, lambda old: {**old, **patch})
    else:
        state = json.loads(Path(args.path).read_text())
    print(
        json.dumps(
            {
                k: state.get(k)
                for k in (
                    "phase",
                    "gate_passed",
                    "running_jobs",
                    "dev_b_uses",
                    "validation_uses",
                    "last_update",
                )
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
