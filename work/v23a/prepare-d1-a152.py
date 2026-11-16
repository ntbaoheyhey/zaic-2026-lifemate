"""Prepare the once-only best-D A152 measurement after B's ASR change."""
import base64
import hashlib
import json
import runpy
import sys
import tempfile
import zlib
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src", "work/v22"]
from friday_public_asr import resolve
from lifemate.run_io import atomic_json
from v20_g1_evaluate import evaluation_rows
from v208_g1_eval_worker import stage_files
from v22_evaluate import checkpoint_spec
from v22_jobs import digest, seal

load = lambda p: json.loads(Path(p).read_text())
bus = Path("outputs/handoff/v22")
intent_path = bus / "v23A-D-best-current-asr-a152-plan.json"
intent = load(intent_path)
job = intent["job"]
parent = intent["selection"]["job"]
assert job == "v23a-d1-c120-wplall-a152-01" and parent == "v234a-p-d1-01"
assert intent["account"] == "acc6"
assert load(bus / "B2A.json")["asr_final"]["sha256"] == intent["asr_selected_record"]["sha256"]
assert not any(c["job"] == job for c in load("outputs/handoff/kaggle-claims.json")["claims"])
asr = resolve({"asr_final": intent["asr_selected_record"]})
source = load(Path("kaggle/jobs") / parent / "plan.local.json")
checkpoint = "c00000120"
folder = Path("outputs/kaggle") / parent / "collected/fit/checkpoints" / checkpoint
collection = load(Path("outputs/kaggle") / parent / "collected/collection.json")
for name in ("training.json", "input-provenance.json"):
    assert digest((folder / name).read_bytes()) == collection["files_sha256"][f"fit/checkpoints/{checkpoint}/{name}"]
spec = checkpoint_spec(source["config"], folder)
spec["asr_sha256"] = asr["pins"]
assert load(folder / "training.json")["state"]["sources_seen"] == 120

# Reuse the proven label-free panel bundle; use the pilot's exact inference code.
plan = load("kaggle/jobs/v22a-c2-baseline-01/plan.local.json")
plan.update(job=job, parent_job=parent, authorization="USER-APPROVED v23-A",
            panels={"A152": 152}, hard_wall_seconds=7200, watchdog_seconds=50,
            audio_only=True, training=False, evaluation_labels_uploaded=False,
            final_states_uploaded=False)
plan["model"] = source["model"]
plan["packages"] = source["packages"]
for name in list(plan["files"]):
    if name.startswith(("scripts/", "src/", "asr/")) or name == "spec.json":
        del plan["files"][name]
        del plan["pins"][name]
asset = next(a for a in source["external_assets"] if a["name"].startswith("v22-assets-code-"))
matches = list(Path("work/v22/wave1/upload-staging").glob("*/" + asset["name"]))
assert len(matches) == 1 and digest(matches[0].read_bytes()) == asset["sha256"]
code = json.loads(zlib.decompress(matches[0].read_bytes()))
for name, encoded in code.items():
    assert name.startswith(("scripts/", "src/"))
    assert digest(base64.b64decode(encoded)) == source["pins"][name]
    plan["files"][name] = encoded
    plan["pins"][name] = source["pins"][name]

def put(name, content):
    plan["files"][name] = base64.b64encode(content).decode()
    plan["pins"][name] = digest(content)

# Only checkpoint transport uses the already-tested flattened-source loader.
put("scripts/v208_g1_eval_worker.py", Path("scripts/v208_g1_eval_worker.py").read_bytes())
put("spec.json", (json.dumps(spec, indent=2) + "\n").encode())
for name, content in asr["metadata"].items():
    put("asr/" + name, content)
assert not any(name.endswith("messages.jsonl") or "scoring-rows" in name for name in plan["files"])
for name, value in plan["files"].items():
    if name.endswith(".py"):
        compile(base64.b64decode(value), name, "exec")
with tempfile.TemporaryDirectory(prefix="v23a-d1-a152-") as temporary:
    stage = Path(temporary)
    stage_files(plan, stage)
    rows, manifest = evaluation_rows(stage / "g1-evaluation", "audio", spec)
    assert len(rows) == 152 and len({r["id"] for r in rows}) == 152
    commands = runpy.run_path("work/v23a/d1-a152-worker.py")["commands"]
    calls = commands(stage, stage / "training", stage / "base", stage / "asr", stage / "output")
    assert len(calls) == 1 and calls[0][:2] == ("0", "A152")
    assert "--asr-kind" in calls[0][2] and "whisper" in calls[0][2]
out = Path("kaggle/jobs") / job
report = seal(plan, Path("work/v23a/d1-a152-worker.py").read_bytes(), out)
report.update(arm="D1-A152", required_quota_hours=2.0)
atomic_json(out / "preflight.json", report)
atomic_json(out / "cpu-preflight.json", {
    **report, "passed": True, "samples": 152, "checkpoint": checkpoint,
    "frozen_pilot_code_asset_sha256": asset["sha256"],
    "transport_only_override": "scripts/v208_g1_eval_worker.py",
    "no_evaluation_labels_or_final_states": True,
    "single_gpu_per_process": True, "watchdog_seconds": 50,
})
intent.update(status="CPU_PREPARED", prepared_at=datetime.now().astimezone().isoformat(),
              checkpoint=checkpoint, asr_source=asr["source"], source_job=parent,
              plan_sha256=report["plan_sha256"], preflight=str(out / "cpu-preflight.json"))
atomic_json(intent_path, intent)
print(json.dumps({"job": job, "status": "CPU_PREPARED", "samples": 152,
                  "gpu_jobs_launched": 0, "source": "exact pilot inference plus tested transport loader"}))
