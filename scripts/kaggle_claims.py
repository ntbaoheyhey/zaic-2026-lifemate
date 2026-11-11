"""Serialize shared Kaggle reservations with the v7.2 mkdir lock protocol."""

import json
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from autopilot_state import atomic_write, now

ACCOUNTS = {f"acc{i}" for i in range(1, 14)}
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


def eligible_accounts(document, session, estimates, observations):
    """Rank fresh CLI observations; busy/unavailable claims always take priority."""
    active = [c for c in document["claims"] if c.get("status") in BUSY]
    limit = 4 if session == "R" else 3
    if len({c["account"] for c in active if c.get("session") == session}) >= limit:
        return []
    blocked = {
        c["account"]
        for c in document["claims"]
        if c.get("status") in BUSY | {"unavailable"}
    }
    eligible = []
    for account in ACCOUNTS - blocked:
        evidence = observations.get(account, {})
        hours = estimates.get(account)
        remaining = evidence.get("gpu_hours_remaining")
        if (
            hours is not None
            and hours >= 0
            and evidence.get("inventory_idle") is True
            and evidence.get("gpu_verified") is True
            and isinstance(remaining, (int, float))
            and remaining >= hours + 3
        ):
            eligible.append(account)
    return sorted(
        eligible,
        key=lambda account: (-observations[account]["gpu_hours_remaining"], account),
    )
