"""Detached job supervisor: one model job, persistent PID identity, bounded logs."""

import argparse
import fcntl
import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

from autopilot_state import now, reserve_run, update_state


def process_identity(pid):
    if not isinstance(pid, int) or pid <= 0:
        return None
    result = subprocess.run(
        ["ps", "-p", str(pid), "-o", "lstart=", "-o", "command="],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def active(job):
    return any(
        job.get(key)
        and job.get(identity)
        and process_identity(job[key]) == job[identity]
        for key, identity in (("pid", "identity"), ("worker_pid", "worker_identity"))
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", default="outputs/autopilot-state.json")
    p.add_argument("--id", required=True)
    p.add_argument("--partition", required=True)
    p.add_argument("--purpose", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("command", nargs=argparse.REMAINDER)
    args = p.parse_args()
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        p.error("Provide a command after --")
    state_path = Path(args.state)
    lock_path = state_path.with_name("model-job.lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = json.loads(state_path.read_text())
        if any(active(job) for job in previous.get("running_jobs", [])):
            raise RuntimeError(
                "A recorded model process is still alive; do not launch another"
            )
        sources = {
            str(f): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(Path("src/lifemate").glob("*.py"))
        }
        sources.update(
            {
                value: hashlib.sha256(Path(value).read_bytes()).hexdigest()
                for value in cmd
                if value.endswith(".py") and Path(value).is_file()
            }
        )
        identity = {"cmd": [x for x in cmd if x != "--resume"], "source": sources}
        fingerprint = hashlib.sha256(
            json.dumps(identity, sort_keys=True).encode()
        ).hexdigest()
        reserve_run(args.state, args.id, args.partition, args.purpose, fingerprint)
        log = Path(args.log)
        log.parent.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        result = 130
        child = None

        def stop(signum, frame):
            raise KeyboardInterrupt()

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        try:
            with log.open("a") as handle:
                child = subprocess.Popen(
                    cmd,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
                job = {
                    "id": args.id,
                    "pid": os.getpid(),
                    "identity": process_identity(os.getpid()),
                    "worker_pid": child.pid,
                    "worker_identity": process_identity(child.pid),
                    "cmd": cmd,
                    "log": str(log),
                    "output": args.output,
                    "started": now(),
                    "estimate": "unknown until measured",
                    "partition": args.partition,
                }
                update_state(args.state, lambda old: {**old, "running_jobs": [job]})
                print(
                    json.dumps(
                        {
                            "started": args.id,
                            "pid": os.getpid(),
                            "worker_pid": child.pid,
                        }
                    ),
                    flush=True,
                )
                result = child.wait()
        except KeyboardInterrupt:
            if child and child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
        finally:
            if child:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                if child.poll() is None:
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait()
            update_state(
                args.state,
                lambda old: {
                    **old,
                    "running_jobs": [],
                    "last_job": {
                        "id": args.id,
                        "returncode": result,
                        "ended": now(),
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "log": str(log),
                        "output": args.output,
                    },
                },
            )
        print(json.dumps({"finished": args.id, "returncode": result}), flush=True)
        raise SystemExit(result)


if __name__ == "__main__":
    main()
