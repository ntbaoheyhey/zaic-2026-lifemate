"""Read one bounded live log from B's existing main continuation."""

import ast
import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import now, update_state
from kaggle_claims import edit_claims

JOB = "v7-b-main-resume-01"
state = json.loads(Path("outputs/train-state.json").read_text())
assert state["user_paused"] is False
job = next(row for row in state["kaggle_jobs"] if row["id"] == JOB)
assert job["last_confirmed_status"] == "RUNNING"
if job.get("log_checked_at"):
    due = datetime.fromisoformat(job["log_checked_at"]) + timedelta(minutes=15)
    if datetime.fromisoformat(now()) < due:
        print(json.dumps({"job": JOB, "log_skipped_until": due.isoformat()}))
        raise SystemExit(0)
root = Path("outputs/kaggle") / JOB
metadata = json.loads((root / "kernel/kernel-metadata.json").read_text())
assert metadata["is_private"] is True
accounts = json.loads(Path("kaggle/accounts.local.json").read_text())
token = Path(accounts[job["account"]]).expanduser() / "access_token"
env = dict(os.environ, KAGGLE_API_TOKEN=token.read_text().strip())
log = Path("outputs/logs") / (
    "v7-b-main-resume-live-" + now()[11:19].replace(":", "") + ".log"
)
with log.open("xb") as handle:
    try:
        process = subprocess.run(
            [
                str(Path("~/.kaggle-venv/bin/kaggle").expanduser()),
                "kernels",
                "logs",
                metadata["id"],
                "--follow",
            ],
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            timeout=45,
            check=False,
        )
        code = process.returncode
    except subprocess.TimeoutExpired:
        code = 124
records = []
for line in log.read_text(errors="replace").splitlines():
    if not line.startswith("{'training_progress':"):
        continue
    row = ast.literal_eval(line)["training_progress"]
    records.append(row)
stamp = now()


def change(document):
    current = next(row for row in document["kaggle_jobs"] if row["id"] == JOB)
    current.update(
        log_checked_at=stamp,
        log_query_exit=code,
        log_kind="bounded-live-stream",
        log_raw_local=str(log),
    )
    if records:
        current.update(last_progress=records[-1], progress_observed_at=stamp)
    document["last_update"] = stamp
    return document


update_state("outputs/train-state.json", change)
with edit_claims() as document:
    claim = next(
        row
        for row in document["claims"]
        if row["session"] == "R" and row["job"] == JOB and row["status"] == "running"
    )
    claim.update(
        last_verified_at=job["last_confirmed_at"], last_remote_status="RUNNING"
    )
print(
    json.dumps(
        {
            "job": JOB,
            "log_exit": code,
            "last_progress": records[-1] if records else None,
            "at": stamp,
            "next_status_after": job["next_status_after"],
        }
    )
)
