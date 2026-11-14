"""Measure the explicitly authorized two-session D0 experiment, without data."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_claims import BUSY, edit_claims, live_observation, remaining_claim_hours
from v25_collect import authenticate, collect
from v25_launch import load, released, sha, share_owned

from lifemate.run_io import atomic_json

JOBS = ("v25d-concurrency-p1-01", "v25d-concurrency-p2-01")
AUTHORIZATION = "USER-APPROVED v25-D D0 controlled two-session probe"
CAP = 600 / 3600


def quota_seconds(quota):
    """The SDK's duration JSON drops whole days; retain total seconds instead."""
    result = {
        key: getattr(quota, key).total_seconds()
        for key in ("time_used", "time_reserved", "total_time_allowed")
    }
    result["remaining_hours"] = (
        result["total_time_allowed"] - result["time_used"] - result["time_reserved"]
    ) / 3600
    return result


def probe_admission(document, evidence, job):
    """The D0 exception cannot admit training or arbitrary second sessions."""
    if job not in JOBS:
        raise ValueError("Only the two preregistered D0 probes are authorized")
    prior = set(JOBS[: JOBS.index(job)])
    claims = [c for c in document["claims"] if c["account"] == "acc7"]
    busy = [c for c in claims if c.get("status") in BUSY]
    if (
        any(c.get("status") in {"reserved", "unavailable"} for c in claims)
        or {c["job"] for c in busy} != prior
        or len(busy) != len(prior)
        or set(evidence["inventory_gpu_jobs"]) != prior
        or any(
            c.get("session") != "V25D"
            or c.get("authorization") != AUTHORIZATION
            or c.get("gpu_hours_estimate") != CAP
            for c in busy
        )
        or evidence.get("gpu_verified") is not True
        or (not prior and evidence.get("inventory_idle") is not True)
    ):
        raise ValueError("Live account must contain only the authorized prior probe")
    stamp = datetime.fromisoformat(evidence["observed_at"])
    deadline = datetime.fromisoformat(evidence["next_deadline"])
    remaining = [remaining_claim_hours(c, at=stamp) for c in busy]
    if (
        stamp.tzinfo is None
        or deadline.tzinfo is None
        or any(stamp + timedelta(hours=h) > deadline for h in [CAP, *remaining])
        or evidence["gpu_hours_remaining"] < sum(remaining) + CAP + 1.0
    ):
        raise ValueError("Probe exceeds the shared quota or deadline")


def validate_notebook(launch, job):
    pre = load(launch / "cpu-preflight.json")
    notebook = launch / "kernel/notebook.ipynb"
    if (
        pre["job"] != job
        or pre["authorization"] != AUTHORIZATION
        or pre["account"] != "acc7"
        or pre["hard_wall_seconds"] != 600
        or pre["sleep_seconds"] != 240
        or pre["training"] is not False
        or pre["datasets"] != []
        or sha(notebook) != pre["notebook_sha256"]
    ):
        raise ValueError("The data-free controlled probe changed")
    for cell in load(notebook)["cells"]:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), str(notebook), "exec")
    return pre


def push_one(repo, api, metadata, owner, job):
    bus = repo / "outputs/handoff/v22"
    released(bus, "acc7")
    if (repo / "outputs/handoff/kaggle-concurrency.json").exists():
        raise ValueError("Never repeat the completed concurrency experiment")
    launch = repo / "outputs/kaggle" / job / "launch"
    pre = validate_notebook(launch, job)
    if (launch / "push-attempt.json").exists():
        raise ValueError("Reconcile the existing probe; never push it twice")
    ref = owner + "/zaic26-" + job
    kernel = {
        "id": ref,
        "title": "ZAIC26 " + job,
        "code_file": "notebook.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": False,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    atomic_json(launch / "kernel/kernel-metadata.json", kernel)
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(bus / "D-NOW.md"),
    ) as document:
        released(bus, "acc7")
        if any(c["job"] == job for c in document["claims"]):
            raise ValueError("Preserve the existing claim")
        now = datetime.now().astimezone()
        observation = live_observation(
            api,
            metadata,
            document,
            "V25D",
            "acc7",
            CAP,
            next_deadline=(now + timedelta(minutes=20)).isoformat(),
            new_kernel=ref,
        )
        probe_admission(document, observation, job)
        claim = {
            "session": "V25D",
            "account": "acc7",
            "job": job,
            "kernel_slug": ref,
            "status": "claimed",
            "claimed_at": now.isoformat(),
            "expected_end": (now + timedelta(seconds=600)).isoformat(),
            "gpu_hours_estimate": CAP,
            "quota_at_claim": observation["gpu_hours_remaining"],
            "quota_shared": True,
            "authorization": pre["authorization"],
            "attempt": 1,
        }
        document["claims"].append(claim)
        atomic_json(launch / "inventory.json", observation)
        atomic_json(launch / "claim.json", claim)
    atomic_json(launch / "push-attempt.json", {"time": now.isoformat()})
    try:
        result = api.kernels_push(
            str(launch / "kernel"), timeout="600", acc="NvidiaTeslaT4"
        ).to_dict()
    except Exception as error:
        atomic_json(
            launch / "push-error.json",
            {"type": type(error).__name__, "error": str(error), "reconcile": True},
        )
        raise
    atomic_json(launch / "push-result.json", result)
    if result.get("versionNumber") != 1 or result.get("error"):
        raise RuntimeError("Reconcile the probe push response before proceeding")
    actual = result["ref"].removeprefix("/code/")
    if actual != ref:
        raise ValueError("Probe ref differs from the claimed resource")
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(bus / "D-NOW.md"),
    ) as document:
        entry = next(c for c in document["claims"] if c["job"] == job)
        entry.update(
            status="running",
            notebook_version=1,
            submitted_at=datetime.now().astimezone().isoformat(),
        )
    return ref


def measured_overlap(records):
    """Require actual GPU execution receipts; API acceptance is not proof."""
    if len(records) != 2:
        raise ValueError("Both probe execution receipts are required")
    intervals = []
    for job, record in zip(JOBS, records, strict=True):
        start, end = record["start"], record["end"]
        begin, finish = map(datetime.fromisoformat, (start["time"], end["time"]))
        if (
            start["job"] != job
            or end["job"] != job
            or start["gpu_count"] < 1
            or start["gpu_count"] != len(start["devices"])
            or end["gpu_count"] != start["gpu_count"]
            or not 235 <= end["elapsed_seconds"] <= 600
            or begin.tzinfo is None
            or finish.tzinfo is None
            or finish <= begin
        ):
            raise ValueError("Probe did not demonstrate bounded GPU execution")
        intervals.append((begin, finish))
    overlap = (
        min(e for _, e in intervals) - max(s for s, _ in intervals)
    ).total_seconds()
    return max(0.0, overlap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("push", "observe", "finish"))
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    bus = repo / "outputs/handoff/v22"
    sys.path.insert(0, str(repo / "outputs/kaggle/group-sharing-20261105-01"))
    from share_records import metadata, principals

    api = authenticate(repo, "acc7")
    if args.mode == "push":
        from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

        with api.build_kaggle_client() as client:
            request = IntrospectTokenRequest()
            request.token = client.api_token
            identity = client.security.oauth_client.introspect_token(request)
            if not identity.active:
                raise ValueError("Inactive account token")
            owner = identity.username
        for job in JOBS:
            ref = push_one(repo, api, metadata, owner, job)
            share_owned(
                api,
                metadata,
                principals,
                "kernels",
                ref,
                owner,
                repo / "outputs/kaggle" / job / "launch/sharing-kernel.json",
            )
            print(json.dumps({"job": job, "submitted": True}), flush=True)
        return
    observations = [collect(repo, job, api=api) for job in JOBS]
    quota = quota_seconds(api.quota_view().gpu_quota)
    with (bus / "v25D-probe-status.jsonl").open("a") as stream:
        for row in observations:
            row["quota_seconds"] = quota
            stream.write(json.dumps(row) + "\n")
            print(json.dumps({k: row[k] for k in ("job", "time", "remote_status")}))
    if args.mode == "observe":
        return
    if any(row["remote_status"] != "COMPLETE" for row in observations):
        raise ValueError("Collect or diagnose the unfinished probes before concluding")
    records = []
    for job in JOBS:
        collected = repo / "outputs/kaggle" / job / "collected"
        records.append(
            {k: load(collected / ("probe-" + k + ".json")) for k in ("start", "end")}
        )
    overlap = measured_overlap(records)
    before = load(repo / "outputs/kaggle" / JOBS[0] / "launch/inventory.json")
    receipt = {
        "gpu_batch_concurrent": 2 if overlap > 0 else 1,
        "measured_at": datetime.now().astimezone().isoformat(),
        "quota_before": before["quota"],
        "quota_before_remaining_hours": before["gpu_hours_remaining"],
        "quota_after": quota,
        "quota_note": "Use numeric total seconds and remaining hours. Historical SDK duration JSON omits whole days; admission already uses total_seconds().",
        "gpu_overlap_seconds": overlap,
        "evidence": {
            "jobs": list(JOBS),
            "execution_receipts": records,
            "status_history": "outputs/handoff/v22/v25D-probe-status.jsonl",
            "status_history_sha256": sha(bus / "v25D-probe-status.jsonl"),
            "pushes": [
                {
                    "job": j,
                    "sha256": sha(
                        repo / "outputs/kaggle" / j / "launch/push-result.json"
                    ),
                }
                for j in JOBS
            ],
        },
        "scope": "Two private GPU batch notebooks on one released account; no training data.",
    }
    path = repo / "outputs/handoff/kaggle-concurrency.json"
    if path.exists():
        raise ValueError("Preserve the published concurrency measurement")
    atomic_json(path, receipt)
    print(
        json.dumps(
            {
                "gpu_batch_concurrent": receipt["gpu_batch_concurrent"],
                "overlap_seconds": overlap,
            }
        )
    )


if __name__ == "__main__":
    main()
