"""Bound one P Mac experiment to the shared lock and a wall-time budget."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import signal
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lifemate.run_io import atomic_json, timestamp


def run(job, command, output, seconds=6900, handoff=Path("outputs/handoff")):
    if not command or not math.isfinite(seconds) or not 0 < seconds <= 6900:
        raise ValueError("A P Mac screen needs a command and at most6900seconds")
    if output.exists() or output.is_absolute():
        raise ValueError("Use a fresh relative supervisor directory")
    if shutil.disk_usage(".").free < 120 * 2**30:
        raise RuntimeError("Mac job requires120GiB free")
    lock = handoff / "mac-model.lockdir"
    lock.mkdir()
    child = None
    record = {
        "job": job,
        "session": "P",
        "pid": os.getpid(),
        "started_at": timestamp(),
        "deadline": (
            datetime.now(timezone.utc) + timedelta(seconds=seconds)
        ).isoformat(),
        "command": command,
        "status": "starting",
    }
    try:
        atomic_json(lock / "owner.json", record)
        if (handoff / "disk-cleanup.lockdir").exists():
            raise RuntimeError("Cleanup owns Mac resources")
        output.mkdir(parents=True)
        with (output / "worker.log").open("x") as log:
            child = subprocess.Popen(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            record.update(worker_pid=child.pid, status="running")
            for path in [
                lock / "owner.json",
                handoff / "mac-model.json",
                output / "run.json",
            ]:
                atomic_json(path, record)
            started = time.monotonic()
            while child.poll() is None:
                remaining = seconds - (time.monotonic() - started)
                if remaining <= 0:
                    raise TimeoutError("P Mac wall budget exhausted")
                if shutil.disk_usage(".").free < 60 * 2**30:
                    raise RuntimeError("Disk below60GiB; stop own Mac job")
                try:
                    child.wait(timeout=min(30, remaining))
                except subprocess.TimeoutExpired:
                    pass
            record.update(returncode=child.returncode)
            if child.returncode:
                raise RuntimeError(f"P worker exited {child.returncode}")
        record["status"] = "complete"
    except BaseException as exc:
        record.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        record["finished_at"] = timestamp()
        if output.exists():
            atomic_json(output / "run.json", record)
        owner = json.loads((lock / "owner.json").read_text())
        if owner.get("pid") != os.getpid() or owner.get("job") != job:
            raise RuntimeError("Mac ownership changed; refuse to release another owner")
        atomic_json(handoff / "mac-model.json", {**record, "status": "released"})
        (lock / "owner.json").unlink()
        lock.rmdir()
    return record


def main():
    def stop(signum, frame):
        raise KeyboardInterrupt()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=6900)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    print(json.dumps(run(args.job, command, args.output, args.seconds)), flush=True)


if __name__ == "__main__":
    main()
