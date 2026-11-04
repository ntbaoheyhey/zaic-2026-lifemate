"""Check B's existing Kaggle jobs once, preserving state and polling intervals."""

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import now, update_state

ACCOUNTS = {"acc1", "acc2", "acc3", "acc4", "acc5", "acc6", "acc7", "acc8"}
STATUSES = {
    "QUEUED",
    "RUNNING",
    "COMPLETE",
    "ERROR",
    "CANCEL_REQUESTED",
    "CANCEL_ACKNOWLEDGED",
    "CANCELLED",
    "NEW_SCRIPT",
}
TERMINAL = {"COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED", "CANCELLED"}


def parse_status(output):
    matches = re.findall(
        r"has status [\"\']?(?:KernelWorkerStatus\.)?([A-Za-z_]+)(?=[\"\'\s]|$)",
        output,
    )
    if len(matches) != 1 or matches[0].upper() not in STATUSES:
        raise ValueError("Unrecognized Kaggle status response")
    return matches[0].upper()


def query(job):
    if job["account"] not in ACCOUNTS:
        raise ValueError("Only the eight shared Kaggle accounts are allowed")
    ident = job["id"]
    if Path(ident).name != ident or ident in {"", ".", ".."}:
        raise ValueError("Invalid job ID")
    metadata = json.loads(
        (Path("outputs/kaggle") / ident / "kernel/kernel-metadata.json").read_text()
    )
    if (
        metadata["id"].split("/")[-1] != job["slug"]
        or metadata.get("is_private") is not True
    ):
        raise ValueError("Existing private kernel identity differs from state")
    accounts = json.loads(Path("kaggle/accounts.local.json").read_text())
    token = Path(accounts[job["account"]]).expanduser() / "access_token"
    env = dict(os.environ, KAGGLE_API_TOKEN=token.read_text().strip())
    return subprocess.run(
        [
            str(Path("~/.kaggle-venv/bin/kaggle").expanduser()),
            "kernels",
            "status",
            metadata["id"],
        ],
        env=env,
        check=False,
        capture_output=True,
        text=True,
        timeout=55,
    )


def poll(path, job_id, checked_at, request=query):
    timestamp = datetime.fromisoformat(checked_at)
    outcome = {"id": job_id, "queried": False}

    def change(state):
        jobs = [j for j in state["kaggle_jobs"] if j["id"] == job_id]
        if len(jobs) != 1 or jobs[0]["account"] not in ACCOUNTS:
            raise ValueError("Expected one job owned by a training account")
        job = jobs[0]
        if job["status"] in TERMINAL:
            outcome["status"] = job["status"]
            return state
        deadlines = [
            datetime.fromisoformat(job["next_status_after"])
            if job.get("next_status_after")
            else timestamp,
            datetime.fromisoformat(job["last_status_at"]) + timedelta(minutes=15)
            if job.get("last_status_at")
            else timestamp,
        ]
        if timestamp < max(deadlines):
            outcome["next_status_after"] = max(deadlines).isoformat()
            return state
        job.update(
            last_status_at=checked_at,
            next_status_after=(timestamp + timedelta(minutes=15)).isoformat(),
        )
        outcome["queried"] = True
        try:
            response = request(job)
            job["query_exit"] = response.returncode
            if response.returncode:
                raise ValueError("Kaggle status query failed")
            status = parse_status(response.stdout)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            # Never expose CLI output: it can contain account names or secrets.
            job["status_check_error"] = type(exc).__name__
            outcome["error"] = type(exc).__name__
        else:
            job.update(
                status=status,
                last_confirmed_status=status,
                last_confirmed_at=checked_at,
            )
            job.pop("status_parse_error", None)
            job.pop("status_check_error", None)
            outcome["status"] = status
        state["updated_at"] = checked_at
        return state

    update_state(path, change)
    return outcome


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", action="append", required=True)
    args = parser.parse_args()
    for ident in args.job:
        print(json.dumps(poll("outputs/train-state.json", ident, now())), flush=True)
