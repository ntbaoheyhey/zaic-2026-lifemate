"""Bind the candidate export to the completed fixed low-LR sixth epoch."""

import hashlib
import json
from pathlib import Path

from v22_asr_export import validate_final
from v23_asr_wpl_low_lr_result import inspect_training


def completed_selection(root, plan, pilot, eligibility):
    root = Path(root)
    verified = inspect_training(root, plan)
    if verified["status"] != "TRAINING_COMPLETE" or plan["pilot"]:
        raise ValueError("Only the completed low-LR continuation may be exported")
    if (pilot.get("value") != "pass" or pilot.get("target_epoch") != 6
            or pilot.get("public_audio_used_for_training") is not False
            or pilot.get("exact_resume_saved") is not True):
        raise ValueError("Require the registered passing training-only pilot")
    stage = root / "wpl-low-lr"
    latest = json.loads((stage / "latest/resume.json").read_text())
    best = json.loads((stage / "best/resume.json").read_text())
    if (best.get("epoch") != 7 or best.get("cursor") != 0
            or best.get("identity") != latest["identity"]
            or best.get("files_sha256") != latest["files_sha256"]):
        raise ValueError("Export must use the exact completed sixth-epoch tensors")
    selection = {
        "candidate": "W-PL", "epochs": 6, "promoted": True,
        "promotion_scope": "pilot-authorized candidate export; public adoption pending",
        "revision": plan["revision"], "screen_cer": plan["cer_limit"],
        "screen_cer_scope": "registered pilot threshold; candidate dev panel is in-sample",
        "decision_sha256": hashlib.sha256(
            json.dumps({"pilot": pilot, "completed_resume": verified["resume_sha256"]},
                       sort_keys=True).encode()).hexdigest(),
        "eligibility": eligibility,
    }
    receipts = {name: json.loads((stage / (name + ".json")).read_text())
                for name in ("identity", "complete", "best")}
    validate_final(**receipts, selection=selection)
    return selection
