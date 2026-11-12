"""Seal full held-out inference after actual G1 checkpoint receipts arrive."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import tempfile
import zlib
from pathlib import Path

from v20_g1_evaluate import evaluation_rows, sha
from v20_prepare_g1_eval_spec import prepare as prepare_spec
from v208_g1_eval_worker import validate_plan


def digest(data):
    return hashlib.sha256(data).hexdigest()


def seal(plan, worker, output):
    """The notebook must bind and bound exactly the reviewed input bytes."""
    if b"from v20_model_download import download_model" in worker:
        name = "scripts/v20_model_download.py"
        data = Path(__file__).with_name("v20_model_download.py").read_bytes()
        plan["files"][name] = base64.b64encode(data).decode()
        plan["pins"][name] = digest(data)
    validate_plan(plan)
    output = Path(output)
    if output.exists():
        raise ValueError("Never overwrite an evaluation preparation")
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    cap = plan["hard_wall_seconds"]
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('eval-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={digest(packed)!r}]
if len(matches)!=1:raise ValueError('Require exactly one pinned private evaluation input')
raw=zlib.decompress(matches[0].read_bytes());worker_bytes=(matches[0].parent/'eval-worker.py').read_bytes()
if hashlib.sha256(raw).hexdigest()!={digest(raw)!r}:raise ValueError('Evaluation plan changed')
if hashlib.sha256(worker_bytes).hexdigest()!={digest(worker)!r}:raise ValueError('Evaluation worker changed')
plan=Path('/kaggle/working/eval-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/eval-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,{cap - 40}-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap}}}))
if code:raise RuntimeError('Preserve partial held-out evaluation evidence')
"""
    compile(code, "g1-evaluation-notebook", "exec")
    compile(worker, "g1-evaluation-worker", "exec")
    (output / "input").mkdir(parents=True)
    (output / "kernel").mkdir()
    (output / "input/eval-plan.zlib").write_bytes(packed)
    (output / "input/eval-worker.py").write_bytes(worker)
    (output / "plan.local.json").write_bytes(raw)
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": code.splitlines(True),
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
    notebook_path = output / "kernel/notebook.ipynb"
    notebook_path.write_text(json.dumps(notebook, indent=2) + "\n")
    report = {
        "job": plan["job"],
        "parent_job": plan["parent_job"],
        "authorization": plan["authorization"],
        "training": False,
        "panels": plan["panels"],
        "hard_wall_seconds": cap,
        "estimate_hours": cap / 3600,
        "plan_sha256": digest(raw),
        "worker_sha256": digest(worker),
        "notebook_sha256": sha(notebook_path),
        "file_pins": len(plan["pins"]),
        "single_gpu_per_process": True,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "state": "PREPARED_REQUIRES_PRIVATE_INPUT_ACCESS_AND_IDLE_ACCOUNT_CLAIM",
    }
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def prepare(
    repo,
    parent_plan,
    collected,
    checkpoint,
    alpha,
    transform,
    output,
    *,
    hard_wall_seconds=10800,
    evaluation_bundle=None,
    epoch_guard=None,
):
    repo, parent_plan, collected, output = map(
        Path, (repo, parent_plan, collected, output)
    )
    if output.exists():
        raise ValueError("Never overwrite an evaluation preparation")
    parent = json.loads(parent_plan.read_text())
    v21 = parent.get("authorization") == "USER-APPROVED v21"
    if v21 and epoch_guard is not None:
        raise ValueError("v21 audio evaluation does not reuse gold predictions")
    bundle = (
        Path(evaluation_bundle)
        if evaluation_bundle is not None
        else repo / "outputs/handoff/v20/g1-evaluation-input-01"
    )
    with tempfile.TemporaryDirectory() as temporary:
        spec_path = Path(temporary) / "spec.json"
        spec = prepare_spec(
            collected,
            parent_plan,
            checkpoint,
            bundle,
            repo / "models/v7-b-asr2-fp16-01/run.json",
            alpha,
            spec_path,
            inference_transform=transform,
        )
        if epoch_guard is not None:
            from v2010_epoch_reuse import contract

            spec["epoch_guard_reuse"] = contract(
                parent_plan, collected, epoch_guard, bundle, spec
            )
            spec_path.write_text(json.dumps(spec, indent=2) + "\n")
        spec_bytes = spec_path.read_bytes()
    for mode in ("audio",) if v21 else ("gold", "audio"):
        evaluation_rows(bundle, mode, spec)
    files = {
        name: base64.b64decode(parent["files"][name])
        if epoch_guard is not None
        else (repo / name).read_bytes()
        for name in parent["files"]
        if name.startswith(("scripts/", "src/"))
    }
    refreshed = (
        ("v20_g1_evaluate.py", "v2010_epoch_reuse.py")
        if epoch_guard is not None
        else ("v20_g1_evaluate.py", "v208_merge_probe.py")
    )
    for name in refreshed:
        files["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    manifest = json.loads((bundle / "manifest.json").read_text())
    for name, expected in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or sha(path) != expected:
            raise ValueError("Fixed held-out input changed")
        files["g1-evaluation/" + name] = path.read_bytes()
    files["g1-evaluation/manifest.json"] = (bundle / "manifest.json").read_bytes()
    files["spec.json"] = spec_bytes
    for name, encoded in parent["files"].items():
        if name.startswith("asr/"):
            files[name] = base64.b64decode(encoded)
    # Guarded S arms intentionally stage only H20 during training.
    # Restore ASR2 configs from the same hash-pinned local export for full audio.
    for name, expected in spec["asr_sha256"].items():
        if Path(name).suffix in {".json", ".jinja"}:
            path = repo / "models/v7-b-asr2-fp16-01" / name
            if sha(path) != expected:
                raise ValueError("Pinned ASR2 configuration changed")
            files["asr/" + name] = path.read_bytes()
    plan = {key: parent[key] for key in ("model", "packages", "template_sha256")}
    plan.update(
        job=output.name,
        parent_job=parent["job"],
        authorization=(
            "USER-APPROVED v21"
            if v21
            else "USER-APPROVED v20.10"
            if parent.get("stability_segment") is True
            else "USER-APPROVED v20.8"
        ),
        training=False,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        panels={"A152": 152} if v21 else {"H150": 150, "A152": 152},
        hard_wall_seconds=hard_wall_seconds,
        files={name: base64.b64encode(value).decode() for name, value in files.items()},
        pins={name: digest(value) for name, value in files.items()},
    )
    if v21:
        plan["audio_only"] = True
    if epoch_guard is not None:
        plan.update(epoch_guard_reuse=True, panels={"H150": 130, "A152": 152})
    return seal(plan, (repo / "scripts/v208_g1_eval_worker.py").read_bytes(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    for name in ("parent-plan", "collected", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--alpha", type=float, choices=(0.5, 0.75, 1.0), required=True)
    parser.add_argument(
        "--transform",
        choices=("unmerged", "untied-merge-i08", "untied-merge-cache-i10"),
        required=True,
    )
    parser.add_argument("--hard-wall-seconds", type=int, default=10800)
    parser.add_argument("--evaluation-bundle", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.repo,
                args.parent_plan,
                args.collected,
                args.checkpoint,
                args.alpha,
                args.transform,
                args.output,
                hard_wall_seconds=args.hard_wall_seconds,
                evaluation_bundle=args.evaluation_bundle,
            )
        )
    )


if __name__ == "__main__":
    main()
