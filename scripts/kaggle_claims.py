"""Serialize shared Kaggle reservations with the v7.2 mkdir lock protocol."""

import json
import math
import re
import shutil
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import atomic_write, now

ACCOUNTS = {f"acc{i}" for i in range(1, 22)}
BUSY = {"claimed", "running"}


@contextmanager
def edit_claims(
    path="outputs/handoff/kaggle-claims.json",
    *,
    timeout=120,
    handoff="research/lifemate/HANDOFF-train.md",
):
    """Read and atomically replace claims only while holding the shared lock."""
    path = Path(path)
    lock = path.with_name("kaggle-claims.lockdir")
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 600:
                report = Path(handoff)
                text = report.read_text() if report.exists() else ""
                report.write_text(
                    text.rstrip()
                    + f"\n- Đã gỡ khóa kaggle-claims kẹt quá10 phút lúc {now()}.\n"
                )
                shutil.rmtree(lock)
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError("Shared Kaggle claims lock remained busy")
            time.sleep(5)
    try:
        document = (
            json.loads(path.read_text())
            if path.exists()
            else {"schema_version": 1, "claims": []}
        )
        if document.get("schema_version") != 1 or not isinstance(
            document.get("claims"), list
        ):
            raise ValueError("Unsupported shared claims document")
        yield document
        document["updated_at"] = now()
        atomic_write(path, document)
    finally:
        lock.rmdir()


def concurrency_limit(path="outputs/handoff/kaggle-concurrency.json"):
    """Only D's measured two-session receipt lifts the single-session default."""
    try:
        value = json.loads(Path(path).read_text()).get("gpu_batch_concurrent")
    except (OSError, ValueError, AttributeError):
        return 1
    return 2 if type(value) is int and value == 2 else 1


def _lane(session):
    match = re.fullmatch(r"V[0-9.]+([ABCD])", session)
    return match[1] if match else session


def _timestamp(value):
    if not isinstance(value, str):
        raise TypeError("An admission timestamp must be an ISO string")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("An admission timestamp must include its timezone")
    return stamp


def eligible_accounts(
    document,
    session,
    estimates,
    observations,
    *,
    concurrency_path="outputs/handoff/kaggle-concurrency.json",
):
    """Rank owned capacity using live inventory, aggregate quota and deadlines.

    A second session requires the measured limit, matching live GPU job IDs,
    aware ``observed_at`` and ``next_deadline`` timestamps, and every active
    claim's expected end. Unknown or overdue running work blocks admission.
    Quota must cover running remainders, the new job and a one-hour reserve.
    Call under ``edit_claims`` immediately before reserving a new job.
    """
    limit = concurrency_limit(concurrency_path)
    blocked = {
        c["account"]
        for c in document["claims"]
        if c.get("status") in {"unavailable", "reserved"}
    }
    handoff = Path(concurrency_path).parent / "v22/A2D.json"
    if _lane(session) == "A" and handoff.exists():
        release = json.loads(handoff.read_text())
        blocked.update(row["account"] for row in release.get("released_to_D", []))
        blocked.update(row["account"] for row in release.get("pending_releases", []))
    eligible = []
    for account in ACCOUNTS - blocked:
        busy = [
            c
            for c in document["claims"]
            if c["account"] == account and c.get("status") in BUSY
        ]
        if len(busy) >= limit or any(
            _lane(c.get("session", "")) != _lane(session) for c in busy
        ):
            continue
        evidence = observations.get(account, {})
        hours = estimates.get(account)
        remaining = evidence.get("gpu_hours_remaining")
        if (
            not all(
                type(value) in (int, float) and math.isfinite(value) and value >= 0
                for value in (hours, remaining)
            )
            or evidence.get("gpu_verified") is not True
        ):
            continue
        reserved = 0.0
        if busy:
            inventory = evidence.get("inventory_gpu_jobs")
            if (
                not isinstance(inventory, list)
                or len(inventory) != len(busy)
                or set(inventory) != {c.get("job") for c in busy}
            ):
                continue
            try:
                observed = _timestamp(evidence["observed_at"])
                deadline = _timestamp(evidence["next_deadline"])
                ends = [_timestamp(c["expected_end"]) for c in busy]
                if observed + timedelta(hours=hours) > deadline or any(
                    not observed < end <= deadline for end in ends
                ):
                    continue
                reserved = sum((end - observed).total_seconds() / 3600 for end in ends)
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
        elif evidence.get("inventory_idle") is not True or evidence.get(
            "inventory_gpu_jobs", []
        ):
            continue
        if remaining >= reserved + hours + 1.0:
            eligible.append(account)
    return sorted(
        eligible,
        key=lambda account: (-observations[account]["gpu_hours_remaining"], account),
    )
