"""Preserve the public-winning W-PL schedule across an all-train pilot."""

import datetime
import json
import math
from pathlib import Path

from v22_asr_resume import digest, read_parent


def validate_stage(args):
    stage = getattr(args, "wpl_all_stage", None)
    if stage is None:
        return
    if stage not in {"initial", "continuation", "low_lr"}:
        raise ValueError("Unknown W-PL all-train stage")
    required = {"candidate": "W-PL", "mode": "final", "batch_size": 1,
                "world_size": 1, "lr_multiplier": 0.5 if stage == "low_lr" else 1.0,
                "save_resume": True}
    if any(getattr(args, key, None) != value for key, value in required.items()):
        raise ValueError("W-PL all-train requires the original single-GPU batch1 recipe")
    if args.epochs != {"initial": 8, "continuation": 4, "low_lr": 6}[stage]:
        raise ValueError("Keep the registered W-PL stage epoch target")
    if getattr(args, "augmentation_profile", None):
        raise ValueError("Do not change the public-winning W-PL augmentation")
    if stage != "initial" and not args.resume_checkpoint:
        raise ValueError("W-PL continuation requires its completed parent stage")


def parent(checkpoint, manifest, revision, stage):
    record = read_parent(checkpoint, "W-PL", manifest, mode="final")
    identity = record["identity"]
    previous = identity.get("wpl_all_stage")
    required = {"revision": revision, "batch_size": 1, "effective_batch": 16,
                "world_size": 1,
                "learning_rate": 5e-6 if previous == "low_lr" else 1e-5}
    if any(identity.get(k) != v for k, v in required.items()):
        raise ValueError("W-PL parent recipe changed")
    if stage == previous:
        if identity["epochs"] != {"initial": 8, "continuation": 4, "low_lr": 6}[stage]:
            raise ValueError("W-PL exact-resume schedule changed")
        return record
    if previous == "continuation" and stage == "low_lr":
        complete = json.loads((Path(checkpoint).parent / "complete.json").read_text())
        if (record["epoch"] != 5 or record["cursor"] != 0
                or identity["epochs"] != 4 or complete.get("epochs") != 4
                or not complete.get("smoke_passed")):
            raise ValueError("W-PL low LR must follow completed all-train epoch four")
        return {**record, "resume_mode": "wpl-epoch4-weights-fresh-optimizer",
                "best_cer": float("inf"), "shuffled": False,
                "parent_resume_sha256": digest(Path(checkpoint) / "resume.json")}
    if previous != "initial" or stage != "continuation":
        raise ValueError("Invalid W-PL stage transition")
    complete = json.loads((Path(checkpoint).parent / "stage-complete.json").read_text())
    if (record["epoch"] != 2 or record["cursor"] != 0
            or identity["epochs"] != 8 or complete.get("epoch") != 1
            or not complete.get("smoke_passed")):
        raise ValueError("W-PL continuation must follow the completed original first epoch")
    return {**record, "resume_mode": "wpl-epoch1-weights-fresh-optimizer",
            "best_cer": float("inf"), "shuffled": False,
            "parent_resume_sha256": digest(Path(checkpoint) / "resume.json")}


def pilot_verdict(progress, smoke, resume, *, now):
    """Project all four epochs with a 25% margin and one hour for evaluation."""
    losses = [float(row["loss"]) for row in progress]
    finite = bool(losses) and all(math.isfinite(x) for x in losses)
    successful = resume["step"]
    elapsed = max((float(row["elapsed"]) for row in progress), default=0)
    remaining_steps = max(0, 4 * math.ceil(5036 / 16) - successful)
    seconds_per_update = elapsed / successful if successful > 0 else math.inf
    remaining_seconds = remaining_steps * seconds_per_update * 1.25 + 3600
    eta = now + datetime.timedelta(seconds=remaining_seconds) if math.isfinite(remaining_seconds) else None
    deadline = datetime.datetime.fromisoformat("2026-11-15T12:00:00+07:00")
    nonempty = smoke.get("clips") == 20 and smoke.get("empty") == 0
    passed = finite and nonempty and eta is not None and eta <= deadline
    return {"metric": "pilot_verdict", "value": "pass" if passed else "fail",
            "finite_loss": finite, "logged_losses": len(losses), "successful_updates": successful,
            "skipped_updates": resume.get("skipped", 0), "train_smoke_clips": smoke.get("clips"),
            "train_smoke_empty": smoke.get("empty"), "seconds_per_update": seconds_per_update,
            "planned_epochs": 4, "eta": eta.isoformat() if eta else None,
            "eta_deadline": deadline.isoformat(), "eta_margin": 1.25,
            "exact_resume_saved": True, "new_training_clips": 5036,
            "public_audio_used_for_training": False}
