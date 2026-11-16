"""Start a nohup supervisor in its own session and verify its state handshake."""

import argparse
import json
import os
import signal
import subprocess
import time
from pathlib import Path

from autopilot_state import session_state
from launch_job import active


def detach(command, log, state_path, run_id, timeout=10, lane="model"):
    state_path, log = Path(state_path), Path(log)
    state = json.loads(state_path.read_text())
    if lane not in {"model", "cpu-asr"}:
        raise ValueError("Unknown execution lane")
    if lane == "cpu-asr" and (
        len(command) < 4
        or command[1] != "scripts/asr_eval_cpu.py"
        or "--id" not in command
        or command[command.index("--id") + 1] != run_id
    ):
        raise ValueError("CPU lane only accepts the audited ASR evaluator")
    jobs_key = "running_jobs" if lane == "model" else "cpu_jobs"
    last_key = "last_job" if lane == "model" else "last_cpu_job"
    if any(active(job) for job in state.get(jobs_key, [])):
        raise RuntimeError("A recorded model job is active")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as handle:
        process = subprocess.Popen(
            ["nohup", *command],
            stdout=handle,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        current = json.loads(state_path.read_text())
        jobs = current.get(jobs_key, [])
        if any(
            j.get("id") == run_id and j.get("pid") == process.pid and active(j)
            for j in jobs
        ):
            return {
                "id": run_id,
                "pid": process.pid,
                "status": "running",
                "supervisor_log": str(log),
            }
        if process.poll() is not None:
            if (
                process.returncode == 0
                and session_state(current).get(last_key, {}).get("id") == run_id
            ):
                return {
                    "id": run_id,
                    "pid": process.pid,
                    "status": "completed",
                    "supervisor_log": str(log),
                }
            raise RuntimeError(f"Supervisor exited {process.returncode}; inspect {log}")
        time.sleep(0.05)
    # Do not leave a supervisor running without a verified checkpoint record.
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    raise TimeoutError(f"Supervisor did not register its PID; inspect {log}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", default="outputs/autopilot-state.json")
    p.add_argument("--id", required=True)
    p.add_argument("--supervisor-log", required=True)
    p.add_argument("--lane", choices=["model", "cpu-asr"], default="model")
    p.add_argument("command", nargs=argparse.REMAINDER)
    args = p.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        p.error("Provide a supervisor command after --")
    print(
        json.dumps(
            detach(command, args.supervisor_log, args.state, args.id, lane=args.lane)
        )
    )


if __name__ == "__main__":
    main()
