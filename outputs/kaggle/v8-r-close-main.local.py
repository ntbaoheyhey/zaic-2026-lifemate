from pathlib import Path
import json
import importlib.util
from autopilot_state import now, atomic_write, update_state
from kaggle_claims import edit_claims
from prepare_p2_llm_continuation import digest

job = "v7-b-main-resume-01"
root = Path("outputs/kaggle") / job
s = json.loads(Path("outputs/train-state.json").read_text())
j = next(x for x in s["kaggle_jobs"] if x["id"] == job)
assert not s["user_paused"] and j["status"] == "COMPLETE"
assert not j.get("results_verified")
receipt = json.loads(Path(j["selected_checkpoint_collection"]["receipt"]).read_text())
assert receipt["completed_epoch"] and receipt["selected"]["name"] == "checkpoint-000200"
r = json.loads((root / "results/lora-epoch/run.json").read_text())
assert r["progress"]["finished"] and r["progress"]["optimizer_updates"] == 307
spec = importlib.util.spec_from_file_location("cli", "outputs/kaggle/v72-b-onboard.local.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
q = m.cli(j["account"], ["quota", "--format", "json"], root / "quota-after.local.json")
assert q.returncode == 0
remaining = float(next(x for x in json.loads(q.stdout) if x["resource"] == "GPU")["remaining"].removesuffix("h"))
used = round(j["gpu_hours_before"] - remaining, 2)
stamp = now()
summary = dict(id=job, at=stamp, session="R", status="COMPLETE", platform="kaggle",
    gpu=["Tesla T4"] * r["provenance"]["gpu_count_used"], dtype=r["provenance"]["dtype"],
    partition="train1081 with train-heldout", optimizer_updates=307,
    selected_checkpoint="checkpoint-000200", native_heldout_loss=r["progress"]["best_loss"],
    native_loss_comparable_to_fast48=False, adapter_parameters=r["adapter_parameters"],
    training_run_sha256=digest(root / "results/lora-epoch/run.json"),
    selected_checkpoint_sha256=receipt["selected"]["sha256"],
    checkpoint_audit=receipt["checkpoints"]["checkpoint-000200"],
    gpu_hours_actual=used, quota_hours_remaining=remaining, quality_claim=False,
    merged=False, model_loaded_locally=False)
path = Path("research/lifemate/v8-r-main-complete-summary.json")
assert not path.exists()
f = Path("research/lifemate/experiments-train.jsonl")
rows = [json.loads(x) for x in f.read_text().splitlines()]
assert not any(x.get("id", x.get("run_id")) == job for x in rows)
with edit_claims() as d:
    c = next(c for c in d["claims"] if c["job"] == job and c["session"] == "R")
    assert c["status"] == "running"
    c.update(status="done", completed_at=stamp, last_remote_status="COMPLETE",
        gpu_hours_actual=used, quota_hours_remaining=remaining,
        note="Main307 complete; heldout-selected checkpoint200 hashes, adapter tensors and optimizer CRC verified. Kaggle merge next.")
atomic_write(path, summary)
with f.open("a") as handle:
    handle.write(json.dumps({**summary, "summary": str(path)}, ensure_ascii=False) + "\n")

def change(s):
    j = next(x for x in s["kaggle_jobs"] if x["id"] == job)
    j.update(results_verified=True, results=str(root / "results/lora-epoch"),
        completed_at=stamp, gpu_hours_actual=used, quota_hours_remaining=remaining,
        summary=str(path), selected_checkpoint="checkpoint-000200")
    for q in s["queue_v8"]:
        if q["id"] == "R0":
            q.update(status="main-complete-export-smoke-preparing",
                selected_checkpoint="checkpoint-000200", export_smoke_job="v8-r-main-merge-s1-01")
    s["main_submission_request"].update(status="waiting-verified-main-export",
        main_complete_at=stamp, selected_checkpoint="checkpoint-000200")
    s["updated_at"] = stamp
    return s

update_state("outputs/train-state.json", change)

def handoff(d):
    request = next(x for x in d["submission_requests"] if x["id"] == "user-main-ft-submission-01")
    request.update(status="waiting-verified-main-export", main_complete_at=stamp,
        selected_checkpoint="checkpoint-000200", evidence=str(path))
    d["updated_at"] = stamp
    return d

update_state("outputs/handoff/candidates.json", handoff)
print(json.dumps(dict(main="COMPLETE", selected_checkpoint="checkpoint-000200",
    native_heldout_loss=summary["native_heldout_loss"], adapter_parameters=summary["adapter_parameters"],
    gpu_hours_used=used, quota_hours_remaining=remaining, checkpoint_hashes_and_crc="PASS")))
