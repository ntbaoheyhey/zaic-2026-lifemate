"""Report disk-policy violations; remove only recoverable, explicitly selected copies."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

GIB = 2**30
MIN_HEAVY = 2**20
CLOSED = {"done", "rejected", "discarded", "abandoned", "failed", "released"}
REJECTED = {"rejected", "discarded", "abandoned"}
SUFFIXES = (
    ".safetensors",
    ".bin",
    ".pt",
    ".pth",
    ".gguf",
    ".npz",
    ".tar",
    ".tar.gz",
    ".zip",
)
BEST_BASES = (
    # v18.1 retains every adapter and optimizer checkpoint until final submission.
    "models/ckpt",
    "models/v7-b-asr2-8bit-01",
    "models/v7-b-asr2-fp16-01",
    "models/qwen3.5-4b-4bit",
    "models/hf-qwen3.5-4b",
    "models/hf-qwen3-asr-original",
    "outputs/release/pipeline-01",
    "outputs/e5-fewshot-bank-v4-02",
    "outputs/e5-training-bundle-v4-01",
)


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else (default or {})


def paths(value, open_only=False):
    """Inspect live records only, never archive/journal references."""
    if isinstance(value, dict):
        if open_only and str(value.get("status", "")).lower() in CLOSED:
            return
        for item in value.values():
            yield from paths(item, open_only)
    elif isinstance(value, list):
        for item in value:
            yield from paths(item, open_only)
    elif isinstance(value, str) and value.startswith(("models/", "outputs/")):
        if not any(c in value for c in "\n\r") and ".." not in Path(value).parts:
            yield value


def heavy(root):
    if not root.exists() or root.is_symlink():
        return []
    files = [root] if root.is_file() else root.rglob("*")
    return [
        p
        for p in files
        if p.is_file()
        and not p.is_symlink()
        and p.name.endswith(SUFFIXES)
        and p.stat().st_size >= MIN_HEAVY
        and not any(q.is_symlink() for q in p.parents)
    ]


def level(free_gib):
    if free_gib < 60:
        return "STOP_MAC_JOBS"
    if free_gib < 120:
        return "NO_NEW_MAC_JOB_BUILD_OR_LARGE_DOWNLOAD"
    if free_gib < 200:
        return "CLEAN_BEFORE_WRITE_OVER_5_GIB"
    return "NORMAL"


def protected(root):
    result = set(BEST_BASES)
    for name in ("outputs/BEST.json", "research/lifemate/BEST.json"):
        result.update(paths(read(root / name)))
    for name in (
        "candidates.json",
        "pipeline-requests.json",
        "public-requests.json",
        "mac-model.json",
    ):
        result.update(paths(read(root / "outputs/handoff" / name), open_only=True))
    for claim in read(root / "outputs/handoff/kaggle-claims.json").get("claims", []):
        if claim.get("status") in {"claimed", "running"}:
            result.add("outputs/kaggle/" + claim["job"])
    return [root / p for p in result]


def owner(session):
    return {"A": "P", "C": "P", "B": "R"}.get(session, session)


def inventory(root, session="P"):
    root = root.resolve()
    safe = protected(root)
    claims = read(root / "outputs/handoff/kaggle-claims.json").get("claims", [])
    jobs = {c["job"]: c for c in claims}
    candidates = read(root / "outputs/handoff/candidates.json").get("candidates", [])
    rejected = {p for c in candidates if c.get("status") in REJECTED for p in paths(c)}
    rows, violations = [], []

    def add(path, who, reason):
        for file in heavy(path):
            rel = file.relative_to(root).as_posix()
            blocks = []
            if who != session:
                blocks.append("other-session-or-unknown-owner")
            if any(p == file or p in file.parents or file in p.parents for p in safe):
                blocks.append("BEST-or-live-reference")
            if time.time() - file.stat().st_mtime < 7200:
                blocks.append("modified-within-2-hours")
            rows.append(
                {
                    "path": rel,
                    "bytes": file.stat().st_size,
                    "owner": who,
                    "reason": reason,
                    "blocked": blocks,
                    "suggested_command": ".venv/bin/python scripts/disk_guard.py --session "
                    + session
                    + " --apply --path "
                    + shlex.quote(rel)
                    + " --restore-from <retained-identical-copy>",
                }
            )

    for name, limit, who in (("models", 2, "R"), ("outputs/release", 2, "P")):
        folders = [p for p in (root / name).glob("*") if p.is_dir() and heavy(p)]
        counted = [
            p for p in folders if name != "models" or not any(p == q for q in safe)
        ]
        if len(counted) > limit:
            violations.append({"kind": name, "count": len(counted), "limit": limit})
        for folder in folders:
            rel = folder.relative_to(root).as_posix()
            if rel in rejected or len(counted) > limit:
                add(folder, who, "rejected-or-retention-limit; preserve protected BEST")
    tars = [
        p
        for p in heavy(root / "outputs/release")
        if p.name.endswith((".tar", ".tar.gz"))
    ]
    if len(tars) > 1:
        violations.append({"kind": "docker-save-tar", "count": len(tars), "limit": 1})
        for p in tars:
            add(
                p,
                "P",
                "docker-save-tar-limit; Drive eviction must be verified separately",
            )
    for job in (root / "outputs/kaggle").glob("*"):
        if not job.is_dir() or job.is_symlink():
            continue
        claim = jobs.get(job.name, {})
        run = read(job / "run.json")
        who = owner(claim.get("session", run.get("session")))
        # A claim alone is not proof that the input was successfully uploaded.
        pushed = bool(
            claim.get("submitted_at")
            or run.get("submitted_at")
            or run.get("kernel_version")
        )
        if not pushed:
            continue
        before = len(rows)
        for p in [
            job / "payload",
            job / "dataset/package",
            *job.glob("dataset/*.tar.gz"),
            *job.glob("upload/*.tar.gz"),
        ]:
            add(p, who, "post-push-staging-copy")
        if len(rows) > before:
            violations.append(
                {
                    "kind": "post-push-staging",
                    "job": job.name,
                    "files": len(rows) - before,
                }
            )
    unique = {r["path"]: r for r in rows}
    return {
        "violations": violations,
        "files": list(unique.values()),
        "docker_commands": [
            "docker system df",
            "docker image ls --filter reference=*lifemate*",
            "docker builder prune -f --keep-storage 15GB",
            "docker image prune -f",
        ],
        "docker_note": "P only; inspect BEST and candidate before pruning; maximum two LifeMate images.",
        "recovery_note": "Apply requires a retained identical copy; unique/remote-only artifacts require verified backup first.",
    }


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def docker_report(session):
    """Read-only daemon inventory; R must not operate on Docker."""
    if session != "P":
        return {"status": "owned-by-P"}
    try:
        result = subprocess.run(
            ["docker", "image", "ls", "--no-trunc", "--format", "{{json .}}"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode:
            return {"status": "unavailable-inspect-before-build"}
        images = [json.loads(line) for line in result.stdout.splitlines()]
        ids = {
            row["ID"]
            for row in images
            if any(
                word in row.get("Repository", "").lower()
                for word in ("lifemate", "zaic")
            )
        }
        return {
            "status": "checked",
            "lifemate_images": len(ids),
            "limit": 2,
            "violation": len(ids) > 2,
        }
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {"status": "unavailable-inspect-before-build"}


def relative_file(root, value):
    p = Path(value)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Use a repository-relative path without traversal")
    p = root / p
    if (
        not p.resolve().is_relative_to(root)
        or p.is_symlink()
        or any(q.is_symlink() for q in p.parents)
    ):
        raise ValueError("Symlink or path outside repository")
    if not p.is_file():
        raise ValueError("Expected an existing regular file")
    return p


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("x") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)


def apply_copy(root, session, target, restore_from):
    root = root.resolve()
    handoff = root / "outputs/handoff"
    handoff.mkdir(parents=True, exist_ok=True)
    lock = handoff / "disk-cleanup.lockdir"
    lock.mkdir()  # Never steal another session's lock.
    try:
        if (handoff / "mac-model.lockdir").exists():
            raise ValueError("Mac model lock is held")
        atomic_json(
            handoff / "disk-cleanup.json",
            {
                "by": session,
                "started": datetime.now(timezone.utc).isoformat(),
                "status": "verifying-explicit-copy",
                "path": target,
            },
        )
        file, source = relative_file(root, target), relative_file(root, restore_from)
        if source == file or os.path.samefile(source, file):
            raise ValueError("Recovery copy must be independent")
        row = next(
            (r for r in inventory(root, session)["files"] if r["path"] == target), None
        )
        if not row or row["blocked"]:
            raise ValueError("Not an eligible owned artifact: " + str(row))
        if not any(source == p or p in source.parents for p in protected(root)):
            raise ValueError("Recovery copy must belong to the retained protected set")
        tracked = (
            subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
            .decode()
            .split("\0")
        )
        if target in tracked:
            raise ValueError("Never delete tracked files")
        # Preserve any recently touched provenance alongside the heavy file too.
        if any(
            p.is_file() and time.time() - p.stat().st_mtime < 7200
            for p in file.parent.rglob("*")
        ):
            raise ValueError("Artifact directory was modified within two hours")
        opened = subprocess.run(
            ["lsof", "-nP", str(file)],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if opened.returncode != 1 or opened.stdout.strip() or opened.stderr.strip():
            raise ValueError("File is open, or lsof could not establish it is unused")
        before = file.stat()
        sha = digest(file)
        if digest(source) != sha:
            raise ValueError("Recovery copy hash mismatch")
        stat = file.stat()
        if (stat.st_size, stat.st_mtime_ns, stat.st_ino) != (
            before.st_size,
            before.st_mtime_ns,
            before.st_ino,
        ):
            raise ValueError("Artifact changed during verification")
        stamp = datetime.now(timezone.utc).isoformat()
        tombstone = file.with_name(file.name + ".DELETED.json")
        if tombstone.exists():
            raise ValueError("Preserve existing tombstone")
        record = {
            "path": target,
            "bytes": before.st_size,
            "sha256": sha,
            "deleted_at": stamp,
            "session": session,
            "reason": row["reason"],
            "restore": "cp " + shlex.quote(restore_from) + " " + shlex.quote(target),
            "required_sha256": sha,
        }
        atomic_json(tombstone, record)
        disk_before = shutil.disk_usage(root).free
        file.unlink()
        ledger = root / "outputs/cleanup/ledger.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(root).free
        with ledger.open("a") as f:
            f.write(
                json.dumps(
                    {
                        "time": stamp,
                        "session": session,
                        "freed_gib": max(0, free - disk_before) / GIB,
                        "df_after_gib": free / GIB,
                        "items": [record],
                    }
                )
                + "\n"
            )
            f.flush()
            os.fsync(f.fileno())
        return record
    finally:
        lock.rmdir()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--session", choices=("P", "R"), default="P")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", action="store_true", help="Default; does not write anything"
    )
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--path")
    parser.add_argument("--restore-from")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.apply:
        if not args.path or not args.restore_from:
            parser.error("--apply requires --path and --restore-from")
        result = apply_copy(root, args.session, args.path, args.restore_from)
    else:
        free = shutil.disk_usage(root).free / GIB
        result = {
            "mode": "dry-run",
            "free_gib": round(free, 2),
            "disk_policy": level(free),
            **inventory(root, args.session),
        }
        result["docker"] = docker_report(args.session)
        if os.uname().sysname == "Darwin":
            result["df"] = subprocess.check_output(
                ["df", "-g", "/System/Volumes/Data"], text=True
            ).strip()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
