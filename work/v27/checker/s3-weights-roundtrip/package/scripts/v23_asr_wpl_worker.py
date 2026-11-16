"""One-hour B8 pilot and exact-resume W-PL all-train continuation worker."""

import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from v23_asr_inputs import digest, pinned_asr_data
from v23_asr_wpl import pilot_verdict

from lifemate.run_io import atomic_json


def run(plan, stage):
    started = time.monotonic()
    work = Path("/kaggle/working")
    stage = Path(stage)
    pilot = plan["pilot"]
    assert plan["authorization"] == "USER-APPROVED v23.4-AB"
    assert 0 < plan["wall_seconds"] <= (3600 if pilot else 21600)
    deadline = started + plan["wall_seconds"] - 90
    manifests = sorted({p.resolve() for p in Path("/kaggle/input").rglob("clips.jsonl")
                        if digest(p) == plan["clips_sha256"]})
    assert manifests, "Missing original pinned ASR input"
    rows = [json.loads(line) for line in manifests[0].read_text().splitlines()]
    assert len(rows) == 5036
    receipts = {}
    data = None
    for split, count in [("ASR_TRAIN", 4502), ("ASR_DEV", 534)]:
        selection = [{k: r[k] for k in ["clip", "source_id", "turn"]}
                     for r in rows if r["split"] == split]
        assert len(selection) == count
        root, _, receipts[split] = pinned_asr_data(
            "/kaggle/input", plan["clips_sha256"], selection, split, stage / "unpack")
        assert data is None or data == root
        data = root
    assert digest(data / "manifest.json") == plan["manifest_sha256"]
    parent = None
    phase = "initial"
    if not pilot:
        parents = [p for p in Path("/kaggle/input").rglob("resume.json")
                   if digest(p) == plan["parent_resume_sha256"]]
        assert len(parents) == 1
        parent = parents[0].parent
        if plan.get("pilot_verdict_sha256"):
            verdicts = [p for p in Path("/kaggle/input").rglob("pilot-verdict.json")
                        if digest(p) == plan["pilot_verdict_sha256"]]
            assert len(verdicts) == 1 and json.loads(verdicts[0].read_text())["value"] == "pass"
        else:
            assert plan["previous_pilot_pass"] is True
        phase = json.loads(parents[0].read_text())["identity"]["wpl_all_stage"]
        if (parent.parent / "stage-complete.json").exists():
            phase = "continuation"
    atomic_json(work / "wpl-provenance.json", {**plan, "input_receipts": receipts})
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
    while True:
        output = work / ("wpl-initial" if phase == "initial" else "wpl-continuation")
        command = [sys.executable, "-u", str(stage / "scripts/v22_asr_train.py"),
                   "--data", str(data), "--output", str(output), "--candidate", "W-PL",
                   "--revision", plan["revision"], "--mode", "final", "--batch-size", "1",
                   "--epochs", "8" if phase == "initial" else "4", "--wpl-all-stage", phase,
                   "--save-resume", "--max-seconds", str(max(1, deadline - time.monotonic() - 150))]
        if parent:
            command += ["--resume-checkpoint", str(parent)]
        logfile = work / (phase + "-training.log")
        with logfile.open("x") as log:
            process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
            try:
                while process.poll() is None:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("W-PL job wall limit")
                    for name in ["smoke.json", "progress.json", "stage-complete.json", "complete.json"]:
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
            raise RuntimeError("W-PL training failed; preserve outputs")
        if pilot:
            progress = []
            for line in logfile.read_text().splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and "loss" in row and "step" in row:
                    progress.append(row)
            receipt = output / "latest/resume.json"
            resume = json.loads(receipt.read_text())
            smoke = json.loads((output / "smoke.json").read_text())
            verdict = pilot_verdict(progress, smoke, resume, now=datetime.datetime.now(datetime.timezone.utc))
            verdict.update(job=plan["job"], elapsed_seconds=time.monotonic() - started,
                           resume_sha256=digest(receipt), checkpoint_path=str(receipt.parent.relative_to(work)))
            atomic_json(work / "pilot-verdict.json", verdict)
            print("PILOT", json.dumps(verdict), flush=True)
            return
        if phase == "initial" and (output / "stage-complete.json").exists():
            phase, parent = "continuation", output / "latest"
            if deadline - time.monotonic() > 300:
                continue
        atomic_json(work / "wpl-result.json", {"phase": phase, "elapsed": time.monotonic() - started,
                                              "completed": (output / "complete.json").exists()})
        return
