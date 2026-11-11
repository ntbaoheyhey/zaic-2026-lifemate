"""Prepare a private G1 run only from a passed G0 and measured throughput."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path

from v20_train_core import fit_recipe


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare(
    repo,
    pilot_job,
    verdict,
    projection,
    manifest_dir,
    output,
    *,
    hard_wall_seconds=43200,
):
    repo, pilot_job, manifest_dir, output = map(
        Path, (repo, pilot_job, manifest_dir, output)
    )
    if output.exists():
        raise ValueError("Never overwrite an existing run preparation")
    if type(hard_wall_seconds) is not int or not 3600 < hard_wall_seconds <= 43200:
        raise ValueError("G1 cap must leave setup time and remain at most 12 hours")
    training_seconds = min(39600, hard_wall_seconds - 3600)
    load = lambda p: json.loads(Path(p).read_text())
    old = load(pilot_job / "plan.local.json")
    old_config = json.loads(base64.b64decode(old["files"]["bundle/config.json"]))
    arm = old_config["variant"]
    if arm not in {"G0-A", "G0-B"}:
        raise ValueError("G1 needs an overfit pilot, not an R2 evaluation")
    if verdict["job"] != old["job"] or projection["job"] != old["job"]:
        raise ValueError("Pilot verdict and throughput must refer to the same run")
    if verdict["plan_sha256"] != sha((pilot_job / "plan.local.json").read_bytes()):
        raise ValueError("G0 verdict does not bind this pilot input")
    if projection["arm"] != arm:
        raise ValueError("Throughput belongs to the other base")
    parallelism = old_config.get("parallelism", "layer-sharded")
    if parallelism not in {"layer-sharded", "ddp2"}:
        raise ValueError("Unknown pilot parallelism")
    if projection.get("parallelism", "layer-sharded") != parallelism:
        raise ValueError("Throughput must use the selected pilot parallelism")
    if old_config.get("supervision", "all") != "all" or old_config.get(
        "compact_json", False
    ):
        raise ValueError("Changed pilot objective/template needs explicit G1 support")
    if parallelism == "ddp2" and arm != "G0-B":
        raise ValueError("Two-replica fitting supports only the dense Qwen3 pilot")
    epochs = next(
        (
            n
            for n in (3, 2)
            if projection["projected_train_seconds"].get(str(n)) is not None
            and 0 < projection["projected_train_seconds"][str(n)] <= training_seconds
        ),
        None,
    )
    if epochs is None:
        raise ValueError(
            "Neither two nor three full epochs fits the 11-hour gate and capped budget"
        )
    manifest = load(manifest_dir / "manifest.json")
    render_report = load(manifest_dir / "report.json")
    messages = (manifest_dir / "messages.jsonl").read_bytes()
    if sha(messages) != manifest["messages_sha256"]:
        raise ValueError("Frozen G1 messages changed")
    if (
        not render_report["render_pass"]
        or render_report["templates"][arm]["chat_template_sha256"]
        != old["template_sha256"]
    ):
        raise ValueError("G1 rendering does not match the selected pilot template")
    rows = [json.loads(line) for line in messages.splitlines()]
    if len(rows) != manifest["sources"]:
        raise ValueError("G1 manifest coverage changed")
    job = output.name
    config = {
        "variant": "G1",
        "job": job,
        "controller": old_config["controller"],
        "epochs": epochs,
        "projected_train_seconds": projection["projected_train_seconds"][str(epochs)],
        "hard_wall_seconds": hard_wall_seconds,
        "parallelism": parallelism,
        "global_batch_size": 2 if parallelism == "ddp2" else 1,
        "supervision": "all",
        "compact_json": False,
        "source_ids": [row["id"] for row in rows],
        "excluded_ancestry": manifest["excluded_ancestry"],
        "pilot_verdict": {
            k: verdict[k] for k in ("job", "status", "teacher_forced", "panels")
        },
    }
    # Only aggregate gate evidence travels; never send evaluation labels/states.
    config["pilot_verdict"]["teacher_forced"] = {
        k: verdict["teacher_forced"][k]
        for k in ("complete_sources", "exact_action_percent")
    }
    config["pilot_verdict"]["panels"] = {
        "train100": {k: verdict["panels"]["train100"][k] for k in ("complete", "score")}
    }
    fit_recipe(config, rows)
    files = {
        k: v for k, v in old["files"].items() if k.startswith(("scripts/", "src/"))
    }
    for name in (
        "scripts/v20_train_core.py",
        "scripts/v20_g0_cuda.py",
    ) + (("scripts/v20_ddp_cuda.py",) if parallelism == "ddp2" else ()):
        files[name] = base64.b64encode((repo / name).read_bytes()).decode()
    files["bundle/messages.jsonl"] = base64.b64encode(messages).decode()
    files["bundle/config.json"] = base64.b64encode(json.dumps(config).encode()).decode()
    plan = {k: old[k] for k in ("model", "template_sha256", "packages")}
    plan.update(
        job=job,
        phase="G1",
        hard_wall_seconds=hard_wall_seconds,
        training_seconds=training_seconds,
        files=files,
        pins={k: sha(base64.b64decode(v)) for k, v in files.items()},
    )
    plan_bytes = json.dumps(plan).encode()
    worker = (repo / "scripts/v20_g0_worker.py").read_bytes()
    compile(worker, "g1-worker", "exec")
    outer = f"""import hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('g1-plan.json') if hashlib.sha256(p.read_bytes()).hexdigest()=={sha(plan_bytes)!r}]
if len(matches)!=1:raise ValueError('Require one exact private G1 input')
plan=matches[0];worker=plan.parent/'g1-worker.py'
if hashlib.sha256(worker.read_bytes()).hexdigest()!={sha(worker)!r}:raise ValueError('G1 worker changed')
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,{hard_wall_seconds - 40}-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{hard_wall_seconds}}}))
if code:raise RuntimeError('Preserve every completed epoch and partial checkpoint')
"""
    compile(outer, "g1-notebook", "exec")
    (output / "input").mkdir(parents=True)
    (output / "kernel").mkdir()
    (output / "input/g1-plan.json").write_bytes(plan_bytes)
    (output / "input/g1-worker.py").write_bytes(worker)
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
    notebook_bytes = (json.dumps(notebook, indent=2) + "\n").encode()
    (output / "kernel/notebook.ipynb").write_bytes(notebook_bytes)
    report = {
        "job": job,
        "state": "PREPARED_REQUIRES_PRIVATE_INPUT_UPLOAD_AND_ACCOUNT_CLAIM",
        "pilot_job": old["job"],
        "arm": arm,
        "sources": len(rows),
        "epochs": epochs,
        "parallelism": parallelism,
        "global_batch_size": config["global_batch_size"],
        "projected_train_seconds": config["projected_train_seconds"],
        "estimate_hours": hard_wall_seconds / 3600,
        "hard_wall_seconds": hard_wall_seconds,
        "training_seconds": training_seconds,
        "setup_reserve_seconds": hard_wall_seconds - training_seconds,
        "messages_sha256": manifest["messages_sha256"],
        "plan_sha256": sha(plan_bytes),
        "worker_sha256": sha(worker),
        "notebook_sha256": sha(notebook_bytes),
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "epoch_evaluation_pending": True,
        "g1_gate_passed": False,
    }
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path("."))
    for name in ("pilot-job", "verdict", "projection", "manifest-dir", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--hard-wall-seconds", type=int, default=43200)
    a = p.parse_args()
    print(
        json.dumps(
            prepare(
                a.repo,
                a.pilot_job,
                json.loads(a.verdict.read_text()),
                json.loads(a.projection.read_text()),
                a.manifest_dir,
                a.output,
                hard_wall_seconds=a.hard_wall_seconds,
            )
        )
    )


if __name__ == "__main__":
    main()
