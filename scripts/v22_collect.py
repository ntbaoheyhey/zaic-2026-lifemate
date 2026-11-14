"""Poll owned v22 jobs and collect light evidence while retaining tensors remotely."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_claims import edit_claims

from lifemate.run_io import atomic_json

TERMINAL = {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}
LIGHT_PATTERN = (
    r"^(input-provenance|wall-result|g1-spec|smoke)[.]json$"
    r"|^mining-p[01]([.](traces|run))?[.]jsonl?$|^mining-p[01][.]log$"
    r"|^(A152|H150|public)([.](traces|run))?[.]jsonl?$"
    r"|^p[01]/public([.](traces|run))?[.]jsonl?$|^p[01]/public[.]log$"
    r"|^(A152|H150|public|install|evaluation|training-[0-9]+)[.]log$"
    r"|^teacher[.]log$|^teacher/(reasons[.]jsonl|(progress|summary)[.]json)$"
    r"|^fit/(latest|training-finished|evaluation-monitor|input-provenance|pilot-verdict)[.]json$"
    r"|^fit/parent-evaluation/(H20|A152|SYNTH_HOLD)[.]summary[.]json$"
    r"|^fit/parent-evaluation/failed[.]json$"
    r"|^fit/parent-evaluation/(H20|A152|SYNTH_HOLD)-attempt-[1-3]/"
    r"((summary|score)[.]json|process[.]log|(H20|A152|SYNTH_HOLD)([.](traces|run))?[.]jsonl?)$"
    r"|^fit/(segment-from-[0-9]+[.]json|training-from-[0-9]+[.]jsonl)$"
    r"|^fit/checkpoints/c[0-9]+/(training|resume-receipt|input-provenance)[.]json$"
    r"|^fit/evaluation-queue/c[0-9]+[.]json$"
    r"|^fit/evaluation/c[0-9]+/(H20|A152|H150|SYNTH_HOLD)[.](summary|failed)[.]json$"
    r"|^fit/evaluation/c[0-9]+/(H20|A152|H150|SYNTH_HOLD)-attempt-[1-3]/"
    r"((summary|score|infrastructure-error)[.]json|process[.]log|"
    r"(H20|A152|H150|SYNTH_HOLD)([.](traces|run))?[.]jsonl?)$"
)


def light_output(api, kernel, destination):
    """Follow all pages; no broad output download can include a model checkpoint."""
    paths, token, seen = [], None, set()
    while True:
        files, token = api.kernels_output(
            kernel,
            str(destination),
            file_pattern=LIGHT_PATTERN,
            quiet=True,
            force=False,
            page_size=100,
            page_token=token,
        )
        paths.extend(Path(p) for p in files)
        if not token:
            return sorted(set(paths))
        if token in seen:
            raise ValueError("Output pagination repeated its cursor")
        seen.add(token)


def collect(repo, job):
    repo = Path(repo).resolve()
    claims_path = repo / "outputs/handoff/kaggle-claims.json"
    claims = json.loads(claims_path.read_text())["claims"]
    claim = next(c for c in claims if c["job"] == job)
    if claim["session"] not in {"V22A", "V23A", "V24A"} or Path(job).name != job:
        raise ValueError("Only this session's jobs can be collected")
    destination = repo / "outputs/kaggle" / job / "collected"
    receipt = destination / "collection.json"
    if receipt.exists():
        return json.loads(receipt.read_text())
    stamp = datetime.now().astimezone()
    due = claim.get("next_status_after")
    if due and stamp < datetime.fromisoformat(due):
        return {"job": job, "status": "WAIT_UNTIL_DUE", "next_status_after": due}
    accounts = json.loads((repo / "kaggle/accounts.local.json").read_text())
    folder = Path(accounts[claim["account"]]).expanduser()
    os.environ["KAGGLE_CONFIG_DIR"] = str(folder)
    os.environ["KAGGLE_API_TOKEN"] = (folder / "access_token").read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    status = str(api.kernels_status(claim["kernel_slug"]).status).split(".")[-1]
    row = {
        "job": job,
        "account": claim["account"],
        "time": stamp.isoformat(),
        "remote_status": status,
    }
    if status in TERMINAL:
        destination.mkdir(parents=True, exist_ok=True)
        paths = light_output(
            api,
            claim["kernel_slug"] + "/" + str(claim["notebook_version"]),
            destination,
        )
        quota = api.quota_view().gpu_quota
        remaining = (
            quota.total_time_allowed - quota.time_used - quota.time_reserved
        ).total_seconds() / 3600
        delta = claim["quota_at_claim"] - remaining
        actual = (
            delta
            if delta >= 0
            and not quota.time_reserved.total_seconds()
            and not claim.get("quota_shared")
            else None
        )
        row.update(
            gpu_hours_actual=actual,
            physical_gpu_hours=2 * actual if actual is not None else None,
            quota_remaining_after=remaining,
            quota_basis="exclusive-account quota delta; null if reset, reserved or shared",
            cap_hours=claim["gpu_hours_estimate"],
            cap_pass=actual <= claim["gpu_hours_estimate"]
            if actual is not None
            else None,
            files_sha256={
                str(path.relative_to(destination)): hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
                for path in paths
            },
            weights_downloaded=False,
        )
    with edit_claims(
        claims_path, timeout=30, handoff=str(repo / "outputs/handoff/v22/A-NOW.md")
    ) as document:
        entry = next(c for c in document["claims"] if c["job"] == job)
        entry.update(last_verified_at=stamp.isoformat(), last_remote_status=status)
        if status in TERMINAL:
            entry.update(
                status="done" if status == "COMPLETE" else "failed",
                collected_at=stamp.isoformat(),
                gpu_hours_actual=row["gpu_hours_actual"],
                quota_remaining_after=row["quota_remaining_after"],
                note="v22 light evidence collected; tensors retained on Kaggle",
            )
        else:
            entry["next_status_after"] = (stamp + timedelta(minutes=15)).isoformat()
    if status in TERMINAL:
        atomic_json(receipt, row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("job", nargs="+")
    args = parser.parse_args()
    for job in args.job:
        row = collect(args.repo, job)
        print(
            json.dumps({k: v for k, v in row.items() if k != "files_sha256"}),
            flush=True,
        )


if __name__ == "__main__":
    main()
