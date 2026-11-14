"""Collect only lane D evidence; retain every model and optimizer on Kaggle."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_claims import edit_claims, observe_remote_status
from v22_collect import TERMINAL

from lifemate.run_io import atomic_json

PANEL = r"(?:A152|H20|SYNTH_HOLD)"
ARTIFACT = r"(?:[.](?:traces|run))?[.]jsonl?|[.]log|[.]result[.]json"
LIGHT_PATTERN = (
    r"^(?:input-provenance|wall-result|probe-start|probe-end)[.]json$"
    r"|^(?:install(?:-[01])?|on|off|nvidia-smi|r-p[0-3]|kp1-(?:on|off))[.]log$"
    rf"|^kp1-(?:on|off)(?:{ARTIFACT})$"
    rf"|^predictions/(?:on|off)/{PANEL}(?:{ARTIFACT})$"
    r"|^fit/(?:latest|training-finished|input-provenance)[.]json$"
    r"|^fit/(?:segment-from-[0-9]+[.]json|training-from-[0-9]+[.]jsonl)$"
    r"|^fit/checkpoints/c[0-9]+/(?:training|resume-receipt|input-provenance)[.]json$"
    rf"|^fit/predictions/c[0-9]+/(?:on|off)/{PANEL}(?:{ARTIFACT})$"
    r"|^fit/(?:training|evaluation|monitor)(?:-[a-z0-9-]+)?[.]log$"
    rf"|^r-p[0-3]/rollout-[0-3](?:{ARTIFACT})$"
    r"|^r-p[0-3]/coverage[.]json$"
    rf"|^p[01]/public(?:{ARTIFACT})$"
    r"|^(?:training|evaluation-(?:on|off))[.]log$"
    r"|^parent-off-(?:audio|gold)[.]log$"
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def owned_claim(document, job):
    matches = [c for c in document["claims"] if c.get("job") == job]
    if (
        not re.fullmatch(r"v25d-[a-z0-9-]+", job)
        or len(matches) != 1
        or matches[0].get("session") != "V25D"
    ):
        raise ValueError("Only uniquely owned lane D jobs may be collected")
    return matches[0]


def allowed_output(name, kernel):
    """Use the same evidence policy for downloaded and cached receipts."""
    notebook_log = kernel.split("/")[1] + ".log"
    return name == notebook_log or re.fullmatch(LIGHT_PATTERN, name) is not None


def light_output(api, kernel, destination):
    destination = Path(destination).resolve()
    # Kaggle always appends the notebook log outside file_pattern filtering.
    # Accept only this exact notebook's root log, retaining all other guards.
    paths, token, seen = set(), None, set()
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
        for item in files:
            path = Path(item).resolve()
            if not path.is_relative_to(destination):
                raise ValueError("Output escaped the lane D evidence allowlist")
            relative = str(path.relative_to(destination))
            if not allowed_output(relative, kernel):
                raise ValueError("Output escaped the lane D evidence allowlist")
            paths.add(path)
        if not token:
            return sorted(paths)
        if token in seen:
            raise ValueError("Output pagination repeated its cursor")
        seen.add(token)


def authenticate(repo, account):
    mapping = json.loads((repo / "kaggle/accounts.local.json").read_text())
    folder = Path(mapping[account]).expanduser()
    os.environ["KAGGLE_CONFIG_DIR"] = str(folder)
    os.environ["KAGGLE_API_TOKEN"] = (folder / "access_token").read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    return api


def record_terminal(entry, row):
    entry.update(
        status="done" if row["remote_status"] == "COMPLETE" else "failed",
        collected_at=row["time"],
        gpu_hours_actual=row["gpu_hours_actual"],
        quota_remaining_after=row["quota_remaining_after"],
        note="D light evidence collected; tensors retained remotely; not scored",
    )


def collect(repo, job, *, api=None, at=None):
    repo = Path(repo).resolve()
    path = repo / "outputs/handoff/kaggle-claims.json"
    claim = owned_claim(json.loads(path.read_text()), job)
    destination = (repo / "outputs/kaggle" / job / "collected").resolve()
    receipt = destination / "collection.json"
    if receipt.exists():
        result = json.loads(receipt.read_text())
        if (
            result.get("job") != job
            or result.get("kernel_slug") != claim["kernel_slug"]
            or result.get("notebook_version") != claim["notebook_version"]
            or result.get("weights_downloaded") is not False
            or result.get("remote_status") not in TERMINAL
        ):
            raise ValueError("Existing collection receipt belongs to another run")
        for name, pin in result["files_sha256"].items():
            artifact = (destination / name).resolve()
            if (
                not allowed_output(name, claim["kernel_slug"])
                or not artifact.is_relative_to(destination)
                or sha(artifact) != pin
            ):
                raise ValueError("Collected evidence changed")
        if claim["status"] in {"claimed", "running"}:
            with edit_claims(
                path, timeout=30, handoff=str(repo / "outputs/handoff/v22/D-NOW.md")
            ) as document:
                entry = owned_claim(document, job)
                if (
                    entry["kernel_slug"] != result["kernel_slug"]
                    or entry["notebook_version"] != result["notebook_version"]
                ):
                    raise ValueError("Claim changed after collection")
                record_terminal(entry, result)
        return result
    stamp = at or datetime.now().astimezone()
    if stamp.tzinfo is None:
        raise ValueError("Observation timestamp must include its timezone")
    api = api or authenticate(repo, claim["account"])
    status = str(api.kernels_status(claim["kernel_slug"]).status).split(".")[-1]
    row = {
        "job": job,
        "account": claim["account"],
        "kernel_slug": claim["kernel_slug"],
        "notebook_version": claim["notebook_version"],
        "time": stamp.isoformat(),
        "remote_status": status,
        "scored": False,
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
            quota_remaining_after=remaining,
            quota_basis="Exclusive-account delta only; unknown for concurrent sessions",
            cap_hours=claim["gpu_hours_estimate"],
            cap_pass=actual <= claim["gpu_hours_estimate"]
            if actual is not None
            else None,
            files_sha256={str(p.relative_to(destination)): sha(p) for p in paths},
            weights_downloaded=False,
        )
    with edit_claims(
        path, timeout=30, handoff=str(repo / "outputs/handoff/v22/D-NOW.md")
    ) as document:
        entry = owned_claim(document, job)
        if (entry["kernel_slug"], entry["notebook_version"]) != (
            claim["kernel_slug"],
            claim["notebook_version"],
        ):
            raise ValueError("Claim changed while collecting evidence")
        observe_remote_status(entry, status, at=stamp)
        if status in TERMINAL:
            # The receipt is durable before the account is made reusable.
            atomic_json(receipt, row)
            record_terminal(entry, row)
        else:
            entry["next_status_after"] = (stamp + timedelta(minutes=15)).isoformat()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("job", nargs="+")
    args = parser.parse_args()
    for job in args.job:
        result = collect(args.repo, job)
        print(json.dumps({k: v for k, v in result.items() if k != "files_sha256"}))


if __name__ == "__main__":
    main()
