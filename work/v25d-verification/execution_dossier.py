"""Produce a compact, immutable receipt for the submitted D notebooks."""

import base64
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

from lifemate.run_io import atomic_json
from v22_assets import expand_assets
from v25_launch import sealed


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def reference(path):
    path = Path(path)
    return {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size}


bus = Path("outputs/handoff/v22")
stamp = datetime.now().astimezone()
destination = bus / ("v25D-execution-dossier-" + stamp.strftime("%Y%m%d-%H%M%S"))
destination.mkdir(exist_ok=False)
claims = [
    row
    for row in load("outputs/handoff/kaggle-claims.json")["claims"]
    if row.get("session") == "V25D" and row.get("submitted_at")
]
observations = {
    row["job"]: row
    for row in load(bus / "v25D-live-status-2203.json")["observations"]
}
active = [row for row in claims if row.get("status") in {"claimed", "running"}]
records = []
for claim in active:
    job = claim["job"]
    launch = Path("outputs/kaggle") / job / "launch"
    plan, preflight, input_files = sealed(launch)
    expanded = expand_assets(plan, launch.parent / "shared-assets")
    # Independently verify all mounted source/data bytes, then keep only pins.
    for name, encoded in expanded["files"].items():
        assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == plan["pins"][name]
    assert set(expanded["files"]) == set(plan["pins"])
    ready = load(launch / "kernel-ready.json")
    push = load(launch / "push-result.json")
    metadata = load(launch / "kernel/kernel-metadata.json")
    assert ready["plan_sha256"] == preflight["plan_sha256"]
    assert ready["notebook_sha256"] == preflight["notebook_sha256"]
    assert ready["private_input_read_verified"] is True
    assert metadata["is_private"] is True
    assert push["versionNumber"] == claim["notebook_version"]
    assert push["ref"].removeprefix("/code/") == claim["kernel_slug"] == metadata["id"]
    for name in ("v22-plan.zlib", "v22-worker.py"):
        assert sha(launch / "input-read" / name) == sha(launch / "input" / name)
    config = plan.get("config", {})
    spec = plan.get("spec", config.get("fixed_fit_spec", config.get("evaluation_spec", {})))
    source_pins = {name: pin for name, pin in plan["pins"].items() if name.startswith(("src/", "scripts/"))}
    receipts = {}
    for name in ("plan.local.json", "cpu-preflight.json", "preflight.json", "kernel-ready.json", "push-attempt.json", "push-result.json", "dataset-create.json", "dataset-readiness.json", "input-reuse.json", "privacy.json", "sharing-kernel.json", "sharing-dataset.json", "kernel/kernel-metadata.json", "kernel/notebook.ipynb"):
        if (launch / name).exists():
            receipts[name] = reference(launch / name)
    record = {
        "job": job,
        "submitted_at": claim["submitted_at"],
        "kernel_slug": claim["kernel_slug"],
        "notebook_version": claim["notebook_version"],
        "observation": observations.get(job),
        "training": plan["training"],
        "hard_wall_seconds": plan["hard_wall_seconds"],
        "packages_declared": plan["packages"],
        "model": plan["model"],
        "tool_cards": plan.get("tool_cards"),
        "seed": config.get("arm", {}).get("seed", 2026),
        "arm": config.get("arm"),
        "checkpoint_interval": config.get("checkpoint_interval"),
        "segment_sources_planned": plan.get("segment_sources"),
        "source_budget_receipt": plan.get("source_budget_receipt"),
        "pool_pins": config.get("pool_pins"),
        "task_manifest_sha256": plan.get("task_manifest_sha256"),
        "selected_tasks": preflight.get("selected_tasks"),
        "sampling_job_index": plan.get("job_index"),
        "sampling_pool": plan.get("pool"),
        "parent_spec": spec,
        "dataset_mounts": metadata["dataset_sources"],
        "dataset_mount_version_note": "Kernel metadata lists unversioned mounts. Exact downloaded input bytes and every runtime member are content-pinned; dataset revision IDs must be taken from retained remote metadata, not inferred from first creation.",
        "receipts": receipts,
        "input_files": {name: reference(path) for name, path in input_files.items()},
        "source_pins": source_pins,
        "complete_membership": {"path": str(launch / "plan.local.json"), "field": "pins", "sha256": preflight["plan_sha256"], "members": len(plan["pins"])},
        "verification": "PASS: sealed plan, worker, notebook, expanded membership, private readback and submitted notebook identity",
        "submitted_bootstrap_command": ["python", "/kaggle/working/v22-worker.py", "--plan", "/kaggle/working/v22-plan.json"],
        "command_scope": "Exact submitted notebook command. Child process commands and realized package versions require collected runtime logs.",
        "runtime_outputs": None,
        "realized_training_counts": None,
        "reward_filter_counts": None,
    }
    records.append(record)
    print(json.dumps({"job": job, "verified_members": len(plan["pins"]), "source_files": len(source_pins)}), flush=True)

history = []
for claim in claims:
    if claim in active:
        continue
    collection = Path("outputs/kaggle") / claim["job"] / "collected/collection.json"
    history.append({
        "job": claim["job"], "status": claim["status"],
        "submitted_at": claim["submitted_at"], "notebook_version": claim["notebook_version"],
        "collection": reference(collection) if collection.exists() else None,
        "meaning": "Superseded/cancelled/bootstrap-failed attempts are not zero-reward tasks. K-P1 and concurrency measurements retain their own recorded verdicts.",
    })

report = {
    "schema_version": 1, "time": stamp.isoformat(), "session": "D",
    "status": "SUBMITTED_NOTEBOOKS_VERIFIED_RUNTIME_OUTPUTS_PENDING",
    "scope": "Candidate reproduction supplement. No training outcome, RFT-pack approval, public score or final model is inferred from RUNNING/QUEUED.",
    "source_head_at_audit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "launch_revision_basis": "Exact sealed source SHA256s per submitted plan; current HEAD is not asserted as the historical launch revision.",
    "previous_prelaunch_dossier": reference(bus / "v25D-dossier-inputs.json"),
    "observations": reference(bus / "v25D-live-status-2203.json"),
    "active_runs": records, "prior_attempts": history,
    "sampling_repair": reference(bus / "v25D-r-source-repair-preflight.json"),
    "reward_recipe": load(bus / "v25D-dossier-inputs.json")["R_recipe"],
    "card_pool_receipt": reference(bus / "v25D-card-pools-v1/report.json"),
    "cards": reference("data/tool_cards/cards-v1.json"),
    "allowed_source_scope": "Same C-approved card data, supervised pools, train-v1 sampling inputs and synthetic-v3 sampling inputs. Strict scanner failures and C's independent source-origin adjudications remain separate. No authoring-source packaging clearance is claimed.",
    "twins": {
        "KB": "Planned paired comparison K1 is unavailable because K-P1 failed and K1 was closed. Use the best eligible A no-cards file for the v25.1 shipping bar; do not call that a matched scratch/continuation experiment.",
        "R1": "F5syn-c / F5-c without cards, whichever matches the selected parent recipe; exact file will be named when R1 exists.",
    },
    "slot_policy": load(bus / "D2A.json")["slot_policy"],
    "final_candidate": None,
    "remaining": ["Collect terminal logs, trajectories, exact-state receipts and realized counts", "Score matching parent/KB panels locally", "Decide R gate from four fully observed rollouts per task", "If R passes, pin and submit the actual RFT pack to C", "Register only complete validated public files with all gates and exact twins"],
}
atomic_json(destination / "report.json", report)
atomic_json(bus / "v25D-execution-dossier-latest.json", reference(destination / "report.json"))
print(json.dumps(reference(destination / "report.json")), flush=True)
