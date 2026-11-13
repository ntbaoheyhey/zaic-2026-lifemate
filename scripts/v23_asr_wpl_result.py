"""Validate metadata before resuming or exporting the fixed W-PL all-train fit."""

import hashlib
import json
import math
from pathlib import Path

from v22_asr_export import validate_final
from v22_asr_resume import digest


def fixed_selection(selected):
    """Bind all four epochs to the already adopted held-out public checkpoint."""
    if (selected.get("name") != "W-PL" or selected.get("epoch") != 4
            or selected.get("public_score", -1) < selected.get("adoption_threshold", math.inf)
            or not selected.get("public_sha256")):
        raise ValueError("Require the public-adopted W-PL epoch-four recipe")
    decision = {key: selected[key] for key in
                ("name", "epoch", "revision", "sha256", "public_score", "public_sha256")}
    return {"candidate": "W-PL", "epochs": 4, "promoted": True,
            "revision": selected["revision"], "screen_cer": selected["cer"],
            "decision_sha256": hashlib.sha256(
                json.dumps(decision, sort_keys=True).encode()).hexdigest(),
            "eligibility": {key: selected[key] for key in
                            ("repo", "revision", "licence", "release_date")}}


def inspect_training(root, plan):
    """Inspect collected metadata without downloading or loading model tensors."""
    root = Path(root)
    provenance = json.loads((root / "wpl-provenance.json").read_text())
    for key in ("job", "pilot", "revision", "source_sha256", "clips_sha256",
                "manifest_sha256", "parent_resume_sha256"):
        if provenance.get(key) != plan.get(key):
            raise ValueError("Collected W-PL provenance differs from the launched plan")
    if provenance.get("pilot") is not False:
        raise ValueError("Collect the one-hour pilot through its pilot verdict")
    stages = [p for p in (root / "wpl-initial", root / "wpl-continuation")
              if (p / "latest/resume.json").exists()]
    if not stages:
        raise ValueError("W-PL result has no exact-resume checkpoint")
    stage = stages[-1]
    resume_path = stage / "latest/resume.json"
    resume = json.loads(resume_path.read_text())
    identity = resume["identity"]
    phase = "initial" if stage.name == "wpl-initial" else "continuation"
    required = {"candidate": "W-PL", "mode": "final", "fold": None,
                "train_clips": 5036, "dev_clips": 534, "revision": plan["revision"],
                "manifest_sha256": plan["clips_sha256"], "wpl_all_stage": phase,
                "epochs": 8 if phase == "initial" else 4,
                "learning_rate": 1e-5, "batch_size": 1, "effective_batch": 16,
                "world_size": 1, "scheduler": "linear-10pct-warmup",
                "schedule_total_updates": 2520 if phase == "initial" else 945}
    if any(identity.get(key) != value for key, value in required.items()):
        raise ValueError("W-PL result changed the fixed all-train schedule or data")
    pins = resume["files_sha256"]
    if ("train-state.pt" not in pins or not any(p.endswith(".safetensors") for p in pins)
            or any(Path(name).name != name for name in pins)):
        raise ValueError("Require model and optimizer state in the remote checkpoint")
    complete = (stage / "complete.json").exists()
    if complete and (phase != "continuation" or resume["epoch"] != 5 or resume["cursor"] != 0):
        raise ValueError("The fixed fourth epoch is not complete")
    if not complete and not ((stage / "budget-stop.json").exists()
                             or (stage / "stage-complete.json").exists()):
        raise ValueError("No clean training stop; diagnose before continuation")
    return {"status": "TRAINING_COMPLETE" if complete else "EXACT_RESUME_READY",
            "phase": phase, "epoch": resume["epoch"], "cursor": resume["cursor"],
            "step": resume["step"], "skipped": resume.get("skipped", 0),
            "checkpoint_path": str(resume_path.parent.relative_to(root)),
            "resume_path": str(resume_path), "resume_sha256": digest(resume_path),
            "checkpoint_sha256": pins, "weights_downloaded": False}


def completed_selection(final, selected, manifest_sha256):
    """Require the last fixed epoch, not an earlier in-sample best checkpoint."""
    final = Path(final)
    selection = fixed_selection(selected)
    receipts = {name: json.loads((final / (name + ".json")).read_text())
                for name in ("identity", "complete", "best")}
    validate_final(**receipts, selection=selection)
    identity = receipts["identity"]
    if (identity.get("manifest_sha256") != manifest_sha256
            or identity.get("wpl_all_stage") != "continuation"
            or identity.get("schedule_total_updates") != 945):
        raise ValueError("Final W-PL metadata does not match its all-train continuation")
    latest = json.loads((final / "latest/resume.json").read_text())
    best = json.loads((final / "best/resume.json").read_text())
    if (latest["epoch"] != 5 or latest["cursor"] != 0
            or best["files_sha256"] != latest["files_sha256"]):
        raise ValueError("Export must use the exact completed fourth epoch")
    return selection
