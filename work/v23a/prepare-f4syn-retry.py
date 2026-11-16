"""Prepare the one authorized new-batch F4syn retry; never launch a GPU."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from lifemate.run_io import atomic_json
from v22_jobs import digest, seal
from v23_pilot import configure
from v23_synth_prepare import prepare

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--account", required=True)
args = parser.parse_args()
bus = Path("outputs/handoff/v22")
load = lambda path: json.loads(Path(path).read_text())
amendment = load(bus / "v23A-F4syn-gate-amendment.json")
assert amendment["status"] == "USER_APPROVED"
assert amendment["synth_hold_minimum"] == 91.8
manifest_path = bus / "v234-pilot-inputs.json"
manifest = load(manifest_path)
original = manifest["arms"]["P-F4syn"]
assert original["job"] == "v234a-p-f4syn-01"
decision = load(bus / "v234-pilot-verdicts.json")["decisions"]["P-F4syn"]
assert decision["job"] == original["job"]
assert decision["status"] == "COMPLETE" and decision["value"] == "fail"
assert decision["checks"]["audio"] is False
allocation = load(bus / "v23A-A2-plan.json")
assert allocation["F4syn"]["retry_attempts_remaining"] == 1
assert args.account in allocation["F4syn"]["pilot_account_candidates"]
assert args.account not in allocation["eval_pool_accounts"] + allocation["excluded_accounts"]
first = load(Path("kaggle/jobs") / original["job"] / "plan.local.json")
assert digest((Path("kaggle/jobs") / original["job"] / "plan.local.json").read_bytes()) == original["control_sha256"]
batches = load(bus / "datasets.json")["synth_batches"]
old_batches = {r["batch"] for r in first["config"]["synth_batch_snapshot"]}
new_batches = [r["batch"] for r in batches if r["batch"] not in old_batches]
assert new_batches and all(r["status"] == "AS1_PASS" for r in batches)
job = "v234a-p-f4syn-r02"
out = Path("kaggle/jobs") / job
base = Path("work/v23a/pilots/synth-retry-base")
assert not out.exists() and not base.exists(), "Preserve the frozen retry"
assert not any(c["job"] == job for c in load("outputs/handoff/kaggle-claims.json")["claims"])
shared = Path(original["asr_shared_assets"])
selected = load(bus / "B2A.json")["asr_final"]
asr_path = Path("work/v23a/pilots/retry-asr.json")
atomic_json(asr_path, selected)
prepare(
    Path.cwd(), Path.home() / "Downloads/train+public_test",
    Path("kaggle/jobs/v22a-f4-fri-seg01/plan.local.json"),
    Path("outputs/kaggle/v22a-f4-fri-seg01/collected"),
    base, shared, asr_path, Path(selected["metadata_path"]),
)
plan = configure(load(base / "plan.local.json"), sources=120, seconds=5400, synth_hold=True)
plan["job"] = plan["config"]["job"] = job
plan["pilot"]["variant"] = "P-F4syn"
plan["pilot"]["criterion"] = {
    "synth_hold_minimum": 91.8,
    "A152_control_margin": -1.0,
    "empty_control_allowance": 2,
    "authority": "Explicit user amendment recorded in v23A-F4syn-gate-amendment.json",
}
plan["retry"] = {
    "attempt": 2, "previous_job": original["job"],
    "reason": "First pilot failed the unchanged A152 gate; one next-batch retry is authorized by section8.",
    "new_batches": new_batches,
}
assert plan["resume"] == first["resume"]
for key in ("planned_updates", "synth_hold_manifest_sha256", "evaluation_spec"):
    assert plan["config"][key] == first["config"][key], key
assert plan["config"]["arm"] == first["config"]["arm"]
assert plan["config"]["synth_batch_snapshot"] == batches
assert plan["config"]["pool_pins"]["SYNTH"] != first["config"]["pool_pins"]["SYNTH"]
for name, pin in first["config"]["pool_pins"].items():
    if name != "SYNTH":
        assert plan["config"]["pool_pins"][name] == pin
report = seal(plan, Path("scripts/v22_worker.py").read_bytes(), out)
report.update(passed=True, pilot=plan["pilot"], retry=plan["retry"],
              planned_updates=plan["config"]["planned_updates"], resume=plan["resume"],
              asr=plan["config"]["asr_name"], exact_continuation_after_pass=True,
              weights_downloaded=False)
atomic_json(out / "cpu-preflight.json", report)
manifest.setdefault("attempt_history", {}).setdefault("P-F4syn", []).append({
    "record": original, "verdict": decision,
    "archived_at": datetime.now().astimezone().isoformat(),
})
manifest["arms"]["P-F4syn"] = {
    "job": job, "account": args.account, "status": "LOCAL_PREPARED",
    "control_sha256": report["plan_sha256"], "asr_shared_assets": str(shared),
    "dataset_sources": [], "segment_index": 1, "resume": plan["resume"],
    "pilot": plan["pilot"], "retry": plan["retry"],
}
atomic_json(manifest_path, manifest)
print(json.dumps({"status": "LOCAL_PREPARED", "job": job, "account": args.account,
                  "batches": len(batches), "new_batches": new_batches,
                  "gpu_jobs_launched": 0}))
