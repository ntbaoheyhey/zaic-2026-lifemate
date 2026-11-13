"""Save exact ASR continuation state; distinguish legacy weights-only restarts."""

import hashlib
import json
import random
import shutil
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_parent(checkpoint, candidate, manifest, allow_weights_only=False, *, mode="screen"):
    checkpoint = Path(checkpoint)
    receipt = checkpoint / "resume.json"
    if receipt.exists():
        record = json.loads(receipt.read_text())
        for name, expected in record["files_sha256"].items():
            path = (checkpoint / name).resolve()
            if not path.is_relative_to(checkpoint.resolve()) or digest(path) != expected:
                raise ValueError("Exact resume artifact changed")
        identity = record["identity"]
        resume_mode = "exact"
    else:
        if not allow_weights_only or mode != "screen":
            raise ValueError("Legacy checkpoint has no exact resume state")
        identity = json.loads((checkpoint.parent / "best.json").read_text())
        record = {"identity": identity, "epoch": identity["epoch"] + 1,
                  "cursor": 0, "step": identity["step"], "best_cer": identity["cer"]}
        resume_mode = "legacy-best-weights-fresh-optimizer"
    expected_clips = {"screen": 4502, "final": 5036}.get(mode)
    if (not expected_clips or identity["candidate"] != candidate or identity["mode"] != mode
            or identity["manifest_sha256"] != manifest or identity["train_clips"] != expected_clips):
        raise ValueError("Resume candidate or train/dev manifest changed")
    return {**record, "resume_mode": resume_mode}


def read_final_stage(checkpoint, manifest, revision):
    """Start the approved all-train epochs 5-6 with a fresh optimizer.

    This is a new schedule after a completed four-epoch fit, not an exact
    optimizer resume. Verify the saved state even though only its weights
    initialize the next stage. Final-fit evaluation never selects an epoch.
    """
    checkpoint = Path(checkpoint)
    record = json.loads((checkpoint / "resume.json").read_text())
    identity = record["identity"]
    required = {
        "candidate": "W-PM",
        "mode": "final",
        "revision": revision,
        "manifest_sha256": manifest,
        "train_clips": 5036,
        "dev_clips": 534,
        "epochs": 4,
        "effective_batch": 16,
        "learning_rate": 2e-5,
        "world_size": 1,
        "resume_mode": None,
    }
    if any(identity.get(k) != v for k, v in required.items()):
        raise ValueError("Require the original four-epoch all-train W-PM fit")
    if record.get("epoch") != 5 or record.get("cursor") != 0:
        raise ValueError("Final stage must start after completed epoch four")
    complete = json.loads((checkpoint.parent / "complete.json").read_text())
    if complete.get("epochs") != 4 or complete.get("smoke_passed") is not True:
        raise ValueError("Final stage parent did not complete its smoke and epochs")
    pins = record["files_sha256"]
    if "model.safetensors" not in pins or "train-state.pt" not in pins:
        raise ValueError("Require the complete pinned final stage state")
    for name, expected in pins.items():
        path = (checkpoint / name).resolve()
        if not path.is_relative_to(checkpoint.resolve()) or digest(path) != expected:
            raise ValueError("Final stage artifact changed")
    return {
        **record,
        "resume_mode": "final-epoch4-weights-fresh-optimizer",
        "best_cer": float("inf"),
        "shuffled": False,
        "parent_resume_sha256": digest(checkpoint / "resume.json"),
    }


def save(checkpoint, model, processor, optimizer, scheduler, scaler, identity,
         *, epoch, cursor, step, best, skipped, order, smoke_done, coverage,
         shuffled=False, augmentation_state=None):
    import numpy as np
    import torch

    checkpoint = Path(checkpoint)
    staging = checkpoint.with_name(checkpoint.name + ".saving")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    model.save_pretrained(staging, safe_serialization=True, max_shard_size="4GB")
    processor.save_pretrained(staging)
    state = {"optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(),
             "scaler": scaler.state_dict(), "python_rng": random.getstate(),
             "numpy_rng": np.random.get_state(), "torch_rng": torch.get_rng_state(),
             "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
             "order": [r["clip"] for r in order], "smoke_done": smoke_done,
             "coverage": coverage}
    if augmentation_state is not None:
        state["augmentation_state"] = augmentation_state
    torch.save(state, staging / "train-state.pt")
    record = {"format": "v22-asr-exact-resume", "identity": identity,
              "epoch": epoch, "cursor": cursor, "step": step, "best_cer": best,
              "skipped": skipped, "shuffled": shuffled,
              "files_sha256": {p.name: digest(p) for p in staging.iterdir() if p.is_file()}}
    (staging / "resume.json").write_text(json.dumps(record, indent=2) + "\n")
    previous = checkpoint.with_name(checkpoint.name + ".previous")
    if previous.exists():
        shutil.rmtree(previous)
    if checkpoint.exists():
        checkpoint.rename(previous)
    staging.rename(checkpoint)
    if previous.exists():
        shutil.rmtree(previous)
    return record


def restore(checkpoint, optimizer, scheduler, scaler, rows):
    import numpy as np
    import torch

    # Only load a local training state after read_parent verified its pinned hash.
    state = torch.load(Path(checkpoint) / "train-state.pt", map_location="cpu", weights_only=False)
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    scaler.load_state_dict(state["scaler"])
    indexed = {r["clip"]: r for r in rows}
    if len(state["order"]) != len(indexed) or set(state["order"]) != set(indexed):
        raise ValueError("Exact resume training order changed")
    random.setstate(state["python_rng"])
    np.random.set_state(state["numpy_rng"])
    torch.set_rng_state(state["torch_rng"])
    if state["cuda_rng"]:
        torch.cuda.set_rng_state_all(state["cuda_rng"])
    return [indexed[key] for key in state["order"]], state
