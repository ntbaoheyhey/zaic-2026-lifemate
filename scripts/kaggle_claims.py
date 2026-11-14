"""Serialize shared Kaggle reservations with the v7.2 mkdir lock protocol."""

import json
import math
import shutil
import time
from contextlib import contextmanager
from datetime import datetime, timezone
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
    # Worktrees may link the shared JSON. Lock and replace its target, not the
    # local symlink; otherwise two lanes can hold different locks and lose data.
    path = Path(path).resolve()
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


def _hours(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def remaining_claim_hours(claim, at):
    """Use an explicit remaining estimate, or conservatively prorate the budget.

    An overdue live job has unknown remaining work: retain its original budget.
    Missing budgets fail closed instead of treating a running kernel as free.
    """
    remaining = claim.get("remaining_gpu_hours_estimate")
    if remaining is not None:
        return remaining if _hours(remaining) else math.inf
    budget = claim.get("gpu_hours_estimate")
    if not _hours(budget):
        return math.inf
    try:
        start = datetime.fromisoformat(claim.get("submitted_at") or claim["claimed_at"])
        end = datetime.fromisoformat(claim["expected_end"])
        total = (end - start).total_seconds()
        left = (end - at).total_seconds()
        if start.tzinfo is not None and end.tzinfo is not None and 0 < left < total:
            return budget * left / total
    except (KeyError, TypeError, ValueError):
        pass
    return budget


def eligible_accounts(
    document,
    session,
    estimates,
    observations,
    *,
    concurrency_path="outputs/handoff/kaggle-concurrency.json",
    at=None,
):
    """Apply measured per-account capacity, live inventory and one-hour reserve.

    Another lane's busy account remains unavailable. For a second own job the
    caller must verify that live inventory contains exactly the busy claim jobs.
    Account release authorization and deadlines remain launch-time checks.
    """
    capacity = 1
    path = Path(concurrency_path)
    if path.exists():
        capacity = json.loads(path.read_text())["gpu_batch_concurrent"]
        if type(capacity) is not int or capacity not in (1, 2):
            raise ValueError("Concurrency must be measured as one or two GPU batches")
    at = at or datetime.now(timezone.utc)
    eligible = []
    for account in ACCOUNTS:
        claims = [c for c in document["claims"] if c.get("account") == account]
        busy = [c for c in claims if c.get("status") in BUSY]
        if (
            any(c.get("status") == "unavailable" for c in claims)
            or len(busy) >= capacity
            or any(c.get("session") != session for c in busy)
        ):
            continue
        evidence = observations.get(account, {})
        hours = estimates.get(account)
        remaining = evidence.get("gpu_hours_remaining")
        inventory_ok = evidence.get("inventory_idle") is True
        if busy:
            inventory_ok = (
                evidence.get("inventory_verified") is True
                and all(c.get("job") for c in busy)
                and set(evidence.get("active_jobs", [])) == {c["job"] for c in busy}
            )
        reserved = sum(remaining_claim_hours(c, at) for c in busy)
        if (
            _hours(hours)
            and inventory_ok
            and evidence.get("gpu_verified") is True
            and _hours(remaining)
            and remaining >= reserved + hours + 1.0
        ):
            eligible.append(account)
    return sorted(
        eligible,
        key=lambda account: (-observations[account]["gpu_hours_remaining"], account),
    )
