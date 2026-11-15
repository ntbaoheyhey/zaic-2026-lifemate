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


def owns_session(session, existing):
    """V27 explicitly adopts only the three running predecessor sessions."""
    if session == "V27":
        return existing in {"V27", "V26A", "V26B", "V26D"}
    return _lane(existing) == _lane(session)


def _timestamp(value):
    if not isinstance(value, str):
        raise TypeError("An admission timestamp must be an ISO string")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("An admission timestamp must include its timezone")
    return stamp


def remaining_claim_hours(claim, *, at):
    """Reserve the full runtime cap until execution has actually been observed."""
    hours = claim["gpu_hours_estimate"]
    if type(hours) not in (int, float) or not math.isfinite(hours) or hours < 0:
        raise ValueError("Invalid active GPU-hour estimate")
    started = claim.get("first_running_observed_at")
    if claim.get("last_remote_status") != "QUEUED" and started:
        elapsed = max(0.0, (at - _timestamp(started)).total_seconds() / 3600)
        hours = max(0.0, hours - elapsed)
    if claim.get("finish_by"):
        calendar_hours = (_timestamp(claim["finish_by"]) - at).total_seconds() / 3600
        hours = min(hours, max(0.0, calendar_hours))
    return hours


def observe_remote_status(claim, status, *, at):
    """Record a conservative execution start from an API observation under lock."""
    if at.tzinfo is None:
        raise ValueError("Observation must include its timezone")
    claim.update(last_remote_status=status, last_verified_at=at.isoformat())
    if status == "RUNNING" and not claim.get("first_running_observed_at"):
        hours = remaining_claim_hours(claim, at=at)
        claim["first_running_observed_at"] = at.isoformat()
        claim["submission_expected_end"] = claim.get("expected_end")
        claim["expected_end"] = (at + timedelta(hours=hours)).isoformat()
        claim["expected_end_basis"] = "first observed runtime plus registered cap"
        if claim.get("finish_by"):
            claim["expected_end_basis"] += "; bounded by sealed calendar deadline"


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
    if session == "V27":
        blocked.add("acc13")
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
            not owns_session(session, c.get("session", "")) for c in busy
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
                remainders = [
                    max(
                        (end - observed).total_seconds() / 3600,
                        remaining_claim_hours(claim, at=observed),
                    )
                    for claim, end in zip(busy, ends, strict=True)
                ]
                if any(
                    observed + timedelta(hours=remaining) > deadline
                    for remaining in remainders
                ):
                    continue
                reserved = sum(remainders)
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


def live_admission(
    api,
    metadata,
    document,
    session,
    account,
    hours,
    *,
    next_deadline=None,
    new_kernel=None,
    concurrency_path="outputs/handoff/kaggle-concurrency.json",
):
    """Inspect the complete live account inventory while the caller holds its lock.

    Return evidence only when the shared eligibility rule admits the job.
    Active GPU sessions must match owned claims; CPU and old unsaved notebooks
    are preserved. Reserved quota is permitted only with visible GPU sessions.
    """
    inventory, gpu_jobs, seen = [], [], set()
    retry_budget = 120.0

    def read(operation, *args, **kwargs):
        """Retry throttled reads within one bounded inventory scan; never writes."""
        nonlocal retry_budget
        for attempt in range(4):
            try:
                return operation(*args, **kwargs)
            except Exception as error:
                response = getattr(error, "response", None)
                if getattr(response, "status_code", None) != 429 or attempt == 3:
                    raise
                delay = 10.0 * 2**attempt
                try:
                    requested = float(response.headers.get("Retry-After", "0"))
                except (TypeError, ValueError, AttributeError):
                    requested = 0.0
                if math.isfinite(requested):
                    delay = max(delay, requested)
                if delay > 60 or delay > retry_budget:
                    raise
                retry_budget -= delay
                time.sleep(delay)

    page = 1
    while True:
        kernels = read(
            api.kernels_list, mine=True, page=page, page_size=100, sort_by="dateRun"
        )
        for kernel in kernels:
            ref = kernel.ref
            if not ref:
                if (
                    not json.loads(kernel.to_json())
                    .get("lastRunTime", "")
                    .startswith("2010-04-01")
                ):
                    raise ValueError("Unidentified live notebook")
                continue
            if ref in seen or ref == new_kernel:
                raise ValueError("Repeated inventory or existing launch target")
            seen.add(ref)
            try:
                status = str(read(api.kernels_status, ref).status).split(".")[-1]
            except Exception as error:
                if (
                    getattr(getattr(error, "response", None), "status_code", None)
                    != 404
                ):
                    raise
                status = "NO_SAVED_SESSION_404"
            row = {"ref": ref, "status": status}
            if status not in {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}:
                with api.build_kaggle_client() as client:
                    detail = read(metadata, client, {"kind": "kernels", "ref": ref})
                if (
                    status == "NO_SAVED_SESSION_404"
                    and detail.get("currentVersionNumber") is None
                ):
                    if _timestamp(
                        detail["lastRunTime"]
                    ) >= datetime.now().astimezone() - timedelta(days=1):
                        raise ValueError("Recent unsaved notebook needs reconciliation")
                    row["preserved_unsaved_notebook"] = True
                elif detail.get("enableGpu") is False:
                    row["preserved_cpu_only"] = True
                elif detail.get("enableGpu") is True:
                    matches = [
                        c
                        for c in document["claims"]
                        if c.get("account") == account
                        and c.get("kernel_slug") == ref
                        and c.get("status") in BUSY
                    ]
                    if len(matches) != 1:
                        raise ValueError("Live GPU session has no unique active claim")
                    if owns_session(session, matches[0].get("session", "")):
                        observe_remote_status(
                            matches[0], status, at=datetime.now().astimezone()
                        )
                    gpu_jobs.append(matches[0]["job"])
                else:
                    raise ValueError("Live accelerator status is unknown")
            inventory.append(row)
        if len(kernels) < 100:
            break
        page += 1
    quota = read(api.quota_view).gpu_quota
    remaining = (
        quota.total_time_allowed - quota.time_used - quota.time_reserved
    ).total_seconds() / 3600
    observed = datetime.now().astimezone()
    if next_deadline is not None and observed + timedelta(hours=hours) > _timestamp(
        next_deadline
    ):
        raise ValueError("New session would end after the lane deadline")
    evidence = {
        "gpu_verified": quota.total_time_allowed.total_seconds() > 0,
        "inventory_idle": not gpu_jobs and quota.time_reserved.total_seconds() == 0,
        "inventory_gpu_jobs": gpu_jobs,
        "gpu_hours_remaining": remaining,
        "observed_at": observed.isoformat(),
        "next_deadline": next_deadline,
    }
    if account not in eligible_accounts(
        document,
        session,
        {account: hours},
        {account: evidence},
        concurrency_path=concurrency_path,
    ):
        raise ValueError(
            "Account fails live capacity, ownership, quota or deadline admission"
        )
    return {
        **evidence,
        "quota": quota.to_dict(),
        "kernels": inventory,
        "gpu_batch_concurrent": concurrency_limit(concurrency_path),
    }
