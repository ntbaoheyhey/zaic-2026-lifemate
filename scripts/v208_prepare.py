"""Seal authorized v20.8 inputs without rebuilding the frozen manifests."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import zlib
from pathlib import Path

from v208_fit import AUTHORIZATION, approved_recipe


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(repo, arm, output, *, lora_input_autocast=False):
    repo, output = Path(repo), Path(output)
    if output.exists():
        raise ValueError("Never overwrite prepared or launched inputs")
    old = json.loads((repo / "kaggle/jobs/v20-g0-b-03/plan.local.json").read_text())
    cfg = json.loads(base64.b64decode(old["files"]["bundle/config.json"]))
    cap = {"F1": 21600, "F2": 14400, "G1-B": 43200}[arm]
    cfg.update(
        job=output.name,
        authorization=AUTHORIZATION,
        fit_arm=arm,
        parallelism="single",
        supervision="all",
        compact_json=False,
        epochs={"F1": 10, "F2": 5, "G1-B": 3}[arm],
        learning_rate=4e-4 if arm == "F2" else 2e-4,
        hard_wall_seconds=cap,
    )
    if lora_input_autocast:
        cfg["lora_input_autocast"] = True
    files = {name: base64.b64decode(value) for name, value in old["files"].items()}
    # Existing source tree is the reviewed implementation; retain all input pins.
    for name in list(files):
        if name.startswith(("scripts/", "src/")):
            files[name] = (repo / name).read_bytes()
    for name in ("v208_fit.py", "v20_g1_evaluate.py", "v20_prepare_g1_eval_spec.py"):
        files["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    if arm == "G1-B":
        evaluation_sources = json.loads(
            (repo / "kaggle/jobs/v20-g0-r-03/plan.local.json").read_text()
        )["files"]
        for name in evaluation_sources:
            if name.startswith(("scripts/", "src/")):
                files[name] = (repo / name).read_bytes()
    g1 = repo / "outputs/handoff/v20/g1-manifest-01"
    manifest = json.loads((g1 / "manifest.json").read_text())
    if arm == "G1-B":
        cfg.update(
            variant="G1",
            epoch_one_gate={
                "h150_minimum": 45,
                "a152_execution_errors_maximum": 0,
                "scoring": "local-only",
                "stop_after_epoch": 1,
            },
        )
        messages = (g1 / "messages.jsonl").read_bytes()
        if digest(messages) != manifest["messages_sha256"]:
            raise ValueError("Frozen G1 manifest changed")
        files["bundle/messages.jsonl"] = messages
        for name in list(files):
            if name.startswith("bundle/evaluation/"):
                del files[name]
        evaluation = repo / "outputs/handoff/v20/g1-evaluation-input-01"
        evaluation_manifest = json.loads((evaluation / "manifest.json").read_text())
        for name, expected in evaluation_manifest["files_sha256"].items():
            data = (evaluation / name).read_bytes()
            if digest(data) != expected:
                raise ValueError("Prepared held-out visible inputs changed")
            files["g1-evaluation/" + name] = data
        files["g1-evaluation/manifest.json"] = (
            evaluation / "manifest.json"
        ).read_bytes()
        asr = repo / "models/v7-b-asr2-fp16-01"
        files["bundle/asr-manifest.json"] = (asr / "run.json").read_bytes()
        for p in asr.iterdir():
            if (
                p.is_file()
                and p.suffix in (".json", ".jinja")
                and p.name not in ("run.json", "download-manifest.json")
            ):
                files["asr/" + p.name] = p.read_bytes()
    rows = [json.loads(line) for line in files["bundle/messages.jsonl"].splitlines()]
    cfg["source_ids"] = [row["id"] for row in rows]
    cfg["excluded_ancestry"] = manifest["excluded_ancestry"]
    approved_recipe(cfg, rows)
    files["bundle/config.json"] = json.dumps(cfg).encode()
    plan = {k: old[k] for k in ("model", "template_sha256", "packages")}
    plan.update(
        job=output.name,
        phase="G1" if arm == "G1-B" else "G0",
        hard_wall_seconds=cap,
        training_seconds=min(39600, cap - 3600),
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: digest(v) for k, v in files.items()},
    )
    worker = (repo / "scripts/v20_g0_worker.py").read_bytes()
    return seal(plan, worker, output, embedded=arm != "G1-B")


def seal(plan, worker, output, *, embedded=False):
    """Serialize one immutable plan and its exact bounded notebook wrapper."""
    if b"from v20_model_download import download_model" in worker:
        name = "scripts/v20_model_download.py"
        data = Path(__file__).with_name("v20_model_download.py").read_bytes()
        plan["files"][name] = base64.b64encode(data).decode()
        plan["pins"][name] = digest(data)
    output = Path(output)
    if output.exists():
        raise ValueError("Never overwrite prepared or launched inputs")
    cfg = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
    arm, cap = cfg["fit_arm"], plan["hard_wall_seconds"]
    plan_bytes = json.dumps(plan).encode()
    output.mkdir(parents=True)
    (output / "kernel").mkdir()
    (output / "input").mkdir()
    (output / "plan.local.json").write_bytes(plan_bytes)
    packed = zlib.compress(plan_bytes, 9)
    (output / "input/fit-plan.zlib").write_bytes(packed)
    (output / "input/fit-worker.py").write_bytes(worker)
    # Small F1/F2 are embedded; G1 uses the same bytes in a private input dataset.
    setup = (
        f"packed=base64.b64decode({base64.b64encode(packed).decode()!r})\n"
        f"worker_bytes=base64.b64decode({base64.b64encode(worker).decode()!r})\n"
        if embedded
        else "matches=[p for p in Path('/kaggle/input').rglob('fit-plan.zlib') "
        f"if hashlib.sha256(p.read_bytes()).hexdigest()=={digest(packed)!r}]\n"
        "if len(matches)!=1:raise ValueError('Require one pinned private fit input')\n"
        "packed=matches[0].read_bytes();worker_bytes=(matches[0].parent/'fit-worker.py').read_bytes()\n"
    )
    outer = (
        "import base64,hashlib,json,os,signal,subprocess,sys,time,zlib\nfrom pathlib import Path\nstarted=time.monotonic()\n"
        + setup
        + f"""
if hashlib.sha256(worker_bytes).hexdigest()!={digest(worker)!r}:raise ValueError('Worker changed')
raw=zlib.decompress(packed)
if hashlib.sha256(raw).hexdigest()!={digest(plan_bytes)!r}:raise ValueError('Plan changed')
plan=Path('/kaggle/working/fit-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/fit-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,{cap - 40}-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap}}}))
if code:raise RuntimeError('Preserve fit checkpoints and partial evidence')
"""
    )
    compile(outer, "v208-notebook", "exec")
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": outer.splitlines(True),
            }
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    nb = (json.dumps(notebook, indent=2) + "\n").encode()
    (output / "kernel/notebook.ipynb").write_bytes(nb)
    report = {
        "authorization": cfg["authorization"],
        "job": output.name,
        "arm": arm,
        "sources": len(cfg["source_ids"]),
        "epochs": cfg["epochs"],
        "learning_rate": cfg["learning_rate"],
        "hard_wall_seconds": cap,
        "estimate_hours": cap / 3600,
        "notebook_sha256": digest(nb),
        "plan_sha256": digest(plan_bytes),
        "worker_sha256": digest(worker),
        "packed_sha256": digest(packed),
        "embedded": embedded,
        "file_pins": len(plan["files"]),
        "single_gpu_per_process": True,
        "lora_input_autocast": cfg.get("lora_input_autocast", False),
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "heldout_overlap": 0,
    }
    if arm == "G3":
        report.update(
            heldout_overlap=len(
                set(cfg["source_ids"])
                & set(cfg["g1_support"]["config"]["excluded_ancestry"])
            ),
            heldout_reused_for_final_training=True,
            clean_heldout_evaluation_available=False,
            executed_epochs=1,
            public_acceptance_pending=True,
        )
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--arm", choices=["F1", "F2", "G1-B"], required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--lora-input-autocast", action="store_true")
    a = p.parse_args()
    print(
        json.dumps(
            prepare(
                a.repo,
                a.arm,
                a.output,
                lora_input_autocast=a.lora_input_autocast,
            )
        )
    )


if __name__ == "__main__":
    main()
