"""Supervise this turn's reset and A2 launch; no recurring scheduler is created."""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def stamp():
    return datetime.now().astimezone()


def wait_until(target):
    print(json.dumps({"event": "WAIT_UNTIL", "time": stamp().isoformat(), "target": target.isoformat()}), flush=True)
    while stamp() < target:
        time.sleep(min(15, max(0, (target - stamp()).total_seconds())))


def run(command, log):
    print(json.dumps({"event": "START", "time": stamp().isoformat(), "command": command, "log": str(log)}), flush=True)
    with log.open("a") as stream:
        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
    print(json.dumps({"event": "FINISH", "time": stamp().isoformat(), "exit_code": result.returncode, "log": str(log)}), flush=True)
    return result.returncode


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--execute", action="store_true")
args = parser.parse_args()
plan_path = Path("outputs/handoff/v22/v23A-A2-plan.json")
plan = json.loads(plan_path.read_text())
assert not Path("outputs/handoff/v22/v23A-A2.done").exists()
assert plan["F4syn"]["pilot_verdict"] == "pass"
assert plan["F4syn"]["continuation_account"] == "acc10"
assert plan["F4syn"]["status"] == "KERNEL_PREPARED"
reset = datetime.fromisoformat(plan["live_quota_inventory_at"])
batch = datetime.fromisoformat(plan["launch_not_before"])
assert reset.date() == stamp().date()
if not args.execute:
    print(json.dumps({"status": "READY", "reset": reset.isoformat(), "batch": batch.isoformat(), "gpu_jobs_launched": 0}))
    raise SystemExit(0)
wait_until(reset)
run([sys.executable, "work/v23a/live-pilot-quotas.py"], Path("work/v23a/reset-live-quotas.log"))
run([sys.executable, "work/v23a/launch-passed-pilot.py", "push", "acc10", "F4syn"], Path("work/v23a/f4syn-reset-push.log"))
wait_until(batch)
run([sys.executable, "work/v23a/push-a2-batch.py"], Path("work/v23a/a2-batch-live.log"))
print(json.dumps({"event": "RESET_BATCH_ATTEMPTS_FINISHED", "time": stamp().isoformat(), "needs_live_verification": True}), flush=True)
