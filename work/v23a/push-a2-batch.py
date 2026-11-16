"""Run the already-prepared A2 launchers in registered order after 07:05."""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from autopilot_state import locked
from lifemate.run_io import atomic_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    bus = Path("outputs/handoff/v22")
    path = bus / "v23A-A2-plan.json"
    load = lambda p: json.loads(Path(p).read_text())
    plan = load(path)
    checks = load(bus / plan["full_test_receipt"])
    assert checks["full_suite"]["passed"] and checks["ruff"]["passed"]
    assert (bus / "v23A-A1.done").is_file()
    queue = [r for r in plan["batch"] if r["status"] in {"KERNEL_PREPARED", "RUNNING"}]
    assert [r["arm"] for r in queue] == [
        "F4", "D4", "F3", "D3", "F5", "F4s", "D1", "D2", "D5", "F4-lr-half"
    ]
    assert len({r["account"] for r in queue}) == len(queue)
    forbidden = set(plan["eval_pool_accounts"] + plan["B_accounts"] + plan["excluded_accounts"])
    assert not forbidden.intersection(r["account"] for r in queue)
    if args.check_only:
        print(json.dumps({"status": "QUEUE_CHECK_PASS", "arms": len(queue), "gpu_jobs_launched": 0}), flush=True)
        return
    assert datetime.now().astimezone() >= datetime.fromisoformat(plan["launch_not_before"])
    assert not (bus / "v23A-A2.done").exists(), "Never repeat a completed batch"
    failures = []
    for row in queue:
        claims = load("outputs/handoff/kaggle-claims.json")["claims"]
        existing = [c for c in claims if c["job"] == row["job"]]
        if existing:
            assert len(existing) == 1 and existing[0]["session"] in {"V22A", "V23A"}
            assert existing[0]["account"] == row["account"]
            print(json.dumps({"event": "PRESERVED_EXISTING_CLAIM", "job": row["job"], "status": existing[0]["status"]}), flush=True)
            continue
        launcher = (
            "work/v22/launch-friday.py"
            if row["mode"] == "same_account_exact_segment2"
            else "work/v23a/launch-passed-pilot.py"
        )
        log = Path("work/v23a") / (row["job"] + "-a2-push.log")
        print(json.dumps({"event": "PUSH_START", "job": row["job"], "account": row["account"]}), flush=True)
        with log.open("a") as stream:
            result = subprocess.run(
                [sys.executable, launcher, "push", row["account"], row["arm"]],
                stdout=stream, stderr=subprocess.STDOUT, check=False,
            )
        with locked(path):
            current = load(path)
            target = next(r for r in current["batch"] if r["job"] == row["job"])
            claims = load("outputs/handoff/kaggle-claims.json")["claims"]
            claim = next((c for c in claims if c["job"] == row["job"]), None)
            if result.returncode == 0:
                assert claim and claim["status"] == "running"
                privacy = load(Path("outputs/kaggle") / row["job"] / "launch/privacy.json")
                assert privacy["verified_private"] and privacy["group_editor_verified"]
                target.update(status="RUNNING", submitted_at=claim["submitted_at"], expected_end=claim["expected_end"])
            else:
                target["last_push_attempt"] = {"exit_code": result.returncode, "log": str(log), "claim_status": claim["status"] if claim else None}
                failures.append(row["job"])
            current["updated_at"] = datetime.now().astimezone().isoformat()
            current["gpu_pushes"] = sum(r["status"] == "RUNNING" for r in current["batch"])
            atomic_json(path, current)
        print(json.dumps({"event": "PUSH_RESULT", "job": row["job"], "exit_code": result.returncode, "log": str(log)}), flush=True)
    print(json.dumps({"event": "BATCH_ATTEMPTS_FINISHED", "failed_jobs": failures, "needs_live_running_and_C_release_verification": True}), flush=True)


if __name__ == "__main__":
    main()
