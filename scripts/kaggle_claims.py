"""Serialize shared Kaggle reservations with the v7.2 mkdir lock protocol."""

import json
import math
import shutil
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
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


def gpu_batch_limit(path="outputs/handoff/kaggle-concurrency.json"):
    """Keep one session until the shared measured concurrency receipt exists."""
    if not Path(path).exists():
        return 1
    value = json.loads(Path(path).read_text()).get("gpu_batch_concurrent")
    if type(value) is not int or value not in (1, 2):
        raise ValueError("Invalid measured GPU concurrency limit")
    return value


def remaining_claim_hours(claim, *, at=None):
    """Reserve runtime, not queue age, in the quota API's hour units."""
    if claim.get("gpu_enabled") is False:
        return 0.0
    at = at or datetime.now(timezone.utc)
    hours = claim.get("gpu_hours_estimate", math.inf)
    if not isinstance(hours, (int, float)) or hours < 0 or math.isnan(hours):
        raise ValueError("Invalid active GPU-hour estimate")
    if claim.get("last_remote_status") == "QUEUED":
        return hours
    if claim.get("first_running_observed_at"):
        started = datetime.fromisoformat(claim["first_running_observed_at"])
        if started.tzinfo is None:
            raise ValueError("Observed runtime start must include its timezone")
        return max(0.0, hours - max(0.0, (at - started).total_seconds() / 3600))
    # Submission time does not establish execution start. An unobserved job may
    # still be queued even after its original estimated finish has passed.
    if math.isfinite(hours):
        return hours
    if claim.get("expected_end"):
        end = datetime.fromisoformat(claim["expected_end"])
        if end.tzinfo is None:
            raise ValueError("Claim deadline must include its timezone")
        return max(0.0, (end - at).total_seconds() / 3600)
    return hours


def observe_remote_status(claim, status, *, at=None):
    """Record a conservative runtime start from a fresh, locked API observation."""
    at = at or datetime.now(timezone.utc)
    if at.tzinfo is None:
        raise ValueError("Observation must include its timezone")
    claim.update(last_remote_status=status, last_verified_at=at.isoformat())
    if status == "RUNNING" and not claim.get("first_running_observed_at"):
        hours = claim.get("gpu_hours_estimate")
        if isinstance(hours, (int, float)) and math.isfinite(hours) and hours >= 0:
            claim["first_running_observed_at"] = at.isoformat()
            claim["expected_end"] = (at + timedelta(hours=hours)).isoformat()
            claim["expected_end_basis"] = "first observed runtime plus registered cap"


def quota_usage(claim, remaining):
    """Do not attribute shared account consumption to one overlapping session."""
    delta = claim["quota_at_claim"] - remaining
    overlap = bool(claim.get("overlap_jobs"))
    actual = delta if delta >= 0 and not overlap else None
    return {
        "account_quota_hours_delta": delta,
        "gpu_hours_actual": actual,
        "physical_gpu_hours_actual": 2 * actual if actual is not None else None,
        "usage_crossed_quota_reset": delta < 0,
        "usage_overlaps_other_jobs": overlap,
    }


def inventory_jobs(document, account, live_active_refs, *, sessions):
    """Reconcile every live session with an owned active claim before admission."""
    busy = [
        c
        for c in document["claims"]
        if c["account"] == account and c.get("status") in BUSY
    ]
    if any(c.get("session") not in sessions for c in busy):
        raise ValueError("Another lane still owns an active account claim")
    if any(not c.get("kernel_slug") for c in busy):
        raise ValueError("Unreconciled active claim has no kernel reference")
    if set(live_active_refs) != {c["kernel_slug"] for c in busy}:
        raise ValueError(
            "Live inventory and active claims disagree; collect or reconcile first"
        )
    return [c["job"] for c in busy]


def mark_overlap(document, claim):
    """Record shared quota intervals on both claims while holding the claim lock."""
    overlap = [
        c
        for c in document["claims"]
        if c["account"] == claim["account"] and c.get("status") in BUSY
    ]
    claim["overlap_jobs"] = [c["job"] for c in overlap]
    for current in overlap:
        current.setdefault("overlap_jobs", []).append(claim["job"])


def eligible_accounts(
    document,
    session,
    estimates,
    observations,
    *,
    concurrency_path="outputs/handoff/kaggle-concurrency.json",
    at=None,
):
    """Rank accounts below the measured per-account session limit.

    The caller supplies its owned accounts, fresh live inventory and quota before
    reservation under the shared lock. Remaining quota excludes consumption but
    includes reserved time: active budgets are accounted for exactly once here.
    """
    limit = gpu_batch_limit(concurrency_path)
    at = at or datetime.now(timezone.utc)
    blocked = {
        c["account"] for c in document["claims"] if c.get("status") == "unavailable"
    }
    eligible = []
    for account in ACCOUNTS - blocked:
        busy = [
            c
            for c in document["claims"]
            if c["account"] == account and c.get("status") in BUSY
        ]
        if len(busy) >= limit:
            continue
        evidence = observations.get(account, {})
        hours = estimates.get(account)
        remaining = evidence.get("gpu_hours_remaining")
        inventory_ok = evidence.get("inventory_idle") is True
        if busy:
            inventory_ok = evidence.get("inventory_verified") is True and set(
                evidence.get("inventory_active_jobs", [])
            ) == {c["job"] for c in busy}
        reserved = sum(remaining_claim_hours(c, at=at) for c in busy)
        if (
            isinstance(hours, (int, float))
            and math.isfinite(hours)
            and hours >= 0
            and inventory_ok
            and evidence.get("gpu_verified") is True
            and isinstance(remaining, (int, float))
            and math.isfinite(remaining)
            and remaining >= reserved + hours + 1.0
        ):
            eligible.append(account)
    return sorted(
        eligible,
        key=lambda account: (-observations[account]["gpu_hours_remaining"], account),
    )
