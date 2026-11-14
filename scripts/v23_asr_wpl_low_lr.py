"""Bounded all-train W-PL continuation; the pilot is resumable training work."""

import argparse
import datetime
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from v23_asr_inputs import digest, pinned_asr_data

from lifemate.run_io import atomic_json


def verdict(progress, smoke, metric, resume, plan, now):
    losses = [float(row["loss"]) for row in progress]
    updates = resume["step"] - plan["parent_step"]
    elapsed = max((float(row["elapsed"]) for row in progress), default=0)
    speed = elapsed / updates if updates > 0 else math.inf
    remaining = max(0, 6 * math.ceil(5036 / 16) - resume["step"])
    eta = (now + datetime.timedelta(seconds=remaining * speed * 1.25 + 3600)
           if math.isfinite(speed) else None)
    finite = bool(losses) and all(math.isfinite(x) for x in losses)
    skips = resume.get("skipped", 0) - plan["parent_skipped"]
    nonempty = smoke.get("passed") is True and smoke.get("clips") == 20 and smoke.get("empty") == 0
    dev_pass = (metric.get("clips") == 534 and math.isfinite(metric.get("cer", math.inf))
                and metric["cer"] < plan["cer_limit"] and metric.get("empty") == 0)
    passed = (finite and updates > 0 and skips == 0 and nonempty and dev_pass
              and eta is not None and eta <= datetime.datetime.fromisoformat(plan["eta_deadline"]))
    return {"metric": "pilot_verdict", "value": "pass" if passed else "fail",
            "finite_loss": finite, "new_updates": updates, "new_skipped_updates": skips,
            "train20_nonempty": nonempty, "seen_dev_pass": dev_pass,
            "seen_dev": metric, "heldout": False, "seconds_per_update": speed,
            "eta": eta.isoformat() if eta else None, "target_epoch": 6,
            "exact_resume_saved": True, "public_audio_used_for_training": False}


def evaluate_checkpoint(data, checkpoint, output):
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    from v22_asr_train import Collator, evaluate, select_records

    assert torch.cuda.is_available() and torch.cuda.device_count() == 1
    torch.set_num_threads(2)
    rows = [json.loads(line) for line in (data / "clips.jsonl").read_text().splitlines()]
    _, dev = select_records(rows, "final", None)
    processor = WhisperProcessor.from_pretrained(checkpoint, local_files_only=True)
    model = WhisperForConditionalGeneration.from_pretrained(
        checkpoint, local_files_only=True, torch_dtype=torch.float32,
        attn_implementation="sdpa").to("cuda")
    collate = Collator(processor, data, False, model.config.decoder_start_token_id)
    metric = evaluate(model, processor, collate, dev, output / "seen-dev-transcripts.jsonl", False)
    atomic_json(output / "seen-dev.json", {**metric, "heldout": False})


def run(plan, stage):
    started = time.monotonic()
    pilot = plan["pilot"]
    assert plan["authorization"] == "USER-APPROVED v23-B09:30"
    assert 0 < plan["wall_seconds"] <= (3600 if pilot else 21600)
    deadline = started + plan["wall_seconds"] - 60
    work = Path("/kaggle/working")
    stage = Path(stage)
    parents = [p for p in Path("/kaggle/input").rglob("resume.json")
               if p.as_posix().endswith("/" + plan["checkpoint_path"] + "/resume.json")
               and digest(p) == plan["parent_resume_sha256"]]
    assert len(parents) == 1, "Require the exact pinned parent state"
    parent = parents[0].parent
    if not pilot:
        pilots = [p for p in Path("/kaggle/input").rglob("pilot-verdict.json")
                  if digest(p) == plan["pilot_verdict_sha256"]]
        assert len(pilots) == 1 and json.loads(pilots[0].read_text())["value"] == "pass"
    manifests = sorted({p.resolve() for p in Path("/kaggle/input").rglob("clips.jsonl")
                        if digest(p) == plan["clips_sha256"]})
    assert manifests
    rows = [json.loads(line) for line in manifests[0].read_text().splitlines()]
    assert len(rows) == 5036 and {r["split"] for r in rows} == {"ASR_TRAIN", "ASR_DEV"}
    data, receipts = None, {}
    for split, count in [("ASR_TRAIN", 4502), ("ASR_DEV", 534)]:
        selection = [{k: r[k] for k in ["clip", "source_id", "turn"]}
                     for r in rows if r["split"] == split]
        assert len(selection) == count
        root, _, receipts[split] = pinned_asr_data(
            "/kaggle/input", plan["clips_sha256"], selection, split, stage / "unpack")
        assert data is None or data == root
        data = root
    assert digest(data / "manifest.json") == plan["manifest_sha256"]
    atomic_json(work / "provenance.json", {**plan, "input_receipts": receipts})
    with (work / "install.log").open("x") as log:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"],
                       stdout=log, stderr=subprocess.STDOUT, check=False, timeout=120)
        subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                        "torch==2.11.0", "transformers==5.13.0", "accelerate==1.12.0",
                        "safetensors==0.8.0", "huggingface-hub==1.10.1",
                        "tokenizers==0.22.2", "numpy==2.1.3"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    environment = dict(os.environ, CUDA_VISIBLE_DEVICES="0", OMP_NUM_THREADS="2",
                       HF_HUB_DISABLE_XET="1", HF_HUB_DISABLE_TELEMETRY="1",
                       TOKENIZERS_PARALLELISM="false",
                       PYTHONPATH=os.pathsep.join([str(stage / "scripts"), str(stage / "src")]),
                       PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    output = work / "wpl-low-lr"
    seconds = min(2100, deadline - time.monotonic() - 750) if pilot else deadline - time.monotonic() - 150
    assert seconds > 600, "Insufficient time for a useful resumable pilot"
    command = [sys.executable, "-u", str(stage / "scripts/v22_asr_train.py"),
               "--data", str(data), "--output", str(output), "--candidate", "W-PL",
               "--revision", plan["revision"], "--mode", "final", "--batch-size", "1",
               "--epochs", "6", "--wpl-all-stage", "low_lr", "--lr-multiplier", "0.5",
               "--resume-checkpoint", str(parent), "--save-resume", "--max-seconds", str(seconds)]
    logfile = work / "training.log"
    with logfile.open("x") as log:
        process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("W-PL low-LR job wall limit")
                for name in ["smoke.json", "progress.json", "complete.json"]:
                    path = output / name
                    if path.exists():
                        print("W-PL", name, path.read_text(), flush=True)
                time.sleep(20)
            code = process.returncode
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
    if code:
        print(logfile.read_text()[-6000:], flush=True)
        raise RuntimeError("W-PL low-LR training failed; preserve outputs")
    receipt = output / "latest/resume.json"
    resume = json.loads(receipt.read_text())
    if pilot:
        with (work / "evaluation.log").open("x") as log:
            subprocess.run([sys.executable, str(stage / "scripts/v23_asr_wpl_low_lr.py"),
                            "--evaluate", "--data", str(data), "--checkpoint", str(receipt.parent),
                            "--output", str(output)], env=environment, stdout=log,
                           stderr=subprocess.STDOUT, check=True,
                           timeout=max(1, deadline - time.monotonic()))
        progress = []
        for line in logfile.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and "loss" in row and "step" in row:
                progress.append(row)
        result = verdict(progress, json.loads((output / "smoke.json").read_text()),
                         json.loads((output / "seen-dev.json").read_text()), resume, plan,
                         datetime.datetime.now(datetime.timezone.utc))
        result.update(job=plan["job"], elapsed_seconds=time.monotonic() - started,
                      resume_sha256=digest(receipt), checkpoint_path=str(receipt.parent.relative_to(work)))
        atomic_json(work / "pilot-verdict.json", result)
        print("PILOT", json.dumps(result), flush=True)
    else:
        atomic_json(work / "result.json", {"completed": (output / "complete.json").exists(),
                    "resume_sha256": digest(receipt), "epoch": resume["epoch"],
                    "step": resume["step"], "elapsed": time.monotonic() - started})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate", action="store_true", required=True)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    evaluate_checkpoint(args.data, args.checkpoint, args.output)
