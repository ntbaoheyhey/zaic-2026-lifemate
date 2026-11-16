"""Check retained low-LR receipts before accepting a resumable or finished fit."""

import json
import re
from pathlib import Path

from v22_asr_resume import digest


def inspect_training(root, plan):
    """Validate metadata only; model and optimizer tensors stay on Kaggle."""
    root = Path(root)
    provenance = json.loads((root / "provenance.json").read_text())
    for key in ("job", "pilot", "revision", "source_sha256", "clips_sha256",
                "manifest_sha256", "parent_resume_sha256", "parent_step",
                "parent_skipped", "target_epoch", "learning_rate", "public_audio_training"):
        if provenance.get(key) != plan.get(key):
            raise ValueError("Low-LR provenance differs from the launched plan")
    if (plan.get("public_audio_training") is not False
            or plan.get("target_epoch") != 6 or plan.get("learning_rate") != 5e-6):
        raise ValueError("Require the registered train-only low-LR experiment")
    for split, count in (("ASR_TRAIN", 4502), ("ASR_DEV", 534)):
        receipt = provenance.get("input_receipts", {}).get(split, {})
        if (receipt.get("split") != split or receipt.get("verified_audio_clips") != count
                or receipt.get("manifest_sha256") != plan["clips_sha256"]):
            raise ValueError("Training audio was not verified against the pinned manifest")
    stage = root / "wpl-low-lr"
    resume_path = stage / "latest/resume.json"
    resume = json.loads(resume_path.read_text())
    identity = resume["identity"]
    required = {"candidate": "W-PL", "mode": "final", "fold": None,
                "revision": plan["revision"], "train_clips": 5036, "dev_clips": 534,
                "manifest_sha256": plan["clips_sha256"], "wpl_all_stage": "low_lr",
                "epochs": 6, "learning_rate": 5e-6, "batch_size": 1,
                "effective_batch": 16, "world_size": 1,
                "optimizer": "Adafactor fixed LR; factored states fit full FP32 parameters on T4",
                "scheduler": "linear-10pct-warmup", "schedule_total_updates": 630,
                "resume_mode": ("wpl-epoch4-weights-fresh-optimizer"
                                if plan["pilot"] else "exact")}
    if any(identity.get(key) != value for key, value in required.items()):
        raise ValueError("Low-LR checkpoint changed its data, optimizer or schedule")
    if json.loads((stage / "identity.json").read_text()) != identity:
        raise ValueError("Checkpoint identity differs from the training receipt")
    pins = resume.get("files_sha256", {})
    if (resume.get("format") != "v22-asr-exact-resume" or "train-state.pt" not in pins
            or not any(name.endswith(".safetensors") for name in pins)
            or any(Path(name).name != name or not re.fullmatch(r"[0-9a-f]{64}", value)
                   for name, value in pins.items())):
        raise ValueError("Require pinned model, optimizer and RNG state")
    epoch, cursor, step, skipped = (resume.get(key) for key in
                                  ("epoch", "cursor", "step", "skipped"))
    if (any(type(value) is not int or value < 0 for value in (epoch, cursor, step, skipped))
            or epoch not in (5, 6, 7) or cursor >= 5036 or cursor % 16
            or (epoch == 7 and cursor != 0)
            or step + skipped != (epoch - 1) * 315 + cursor // 16
            or step < plan["parent_step"] or skipped < plan["parent_skipped"]):
        raise ValueError("Checkpoint progress is inconsistent with its saved data cursor")
    complete_path = stage / "complete.json"
    complete = complete_path.exists()
    if complete:
        finished = json.loads(complete_path.read_text())
        if (finished.get("epochs") != 6 or finished.get("smoke_passed") is not True
                or (epoch, cursor) != (7, 0)):
            raise ValueError("The fixed sixth epoch is not complete")
    else:
        stop_path = stage / "budget-stop.json"
        stop = json.loads(stop_path.read_text()) if stop_path.exists() else {}
        if (stop.get("epoch"), stop.get("step")) != (epoch, step) or epoch == 7:
            raise ValueError("Require a clean budget stop before exact continuation")
    result_path = root / ("pilot-verdict.json" if plan["pilot"] else "result.json")
    result = json.loads(result_path.read_text())
    if result.get("resume_sha256") != digest(resume_path):
        raise ValueError("Result is bound to a different checkpoint")
    if not plan["pilot"] and (result.get("completed") is not complete
                              or (result.get("epoch"), result.get("step")) != (epoch, step)):
        raise ValueError("Completion report differs from the saved checkpoint")
    return {"status": "TRAINING_COMPLETE" if complete else "EXACT_RESUME_READY",
            "epoch": epoch, "cursor": cursor, "step": step, "skipped": skipped,
            "checkpoint_path": "wpl-low-lr/latest", "resume_path": str(resume_path),
            "resume_sha256": digest(resume_path), "checkpoint_sha256": pins,
            "training_inputs_verified": 5036, "heldout": False,
            "weights_downloaded": False}
