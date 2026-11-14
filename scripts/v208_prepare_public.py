"""Seal a private G1 public inference job only after its actual local gate."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import tarfile
import zlib
from pathlib import Path

from v208_public import prepare_input, require_reference, sha
from v208_public_worker import ASR_METADATA_NAMES, asr_metadata, validate_plan


def freeze_source(eval_plan, repo, output):
    """Restore the measured snapshot even when later training work has advanced."""
    repo, output = Path(repo), Path(output)
    plan = json.loads(Path(eval_plan).read_text())
    if output.exists():
        raise ValueError("Never overwrite the measured public source snapshot")
    sources = {}
    for name, expected in plan["pins"].items():
        if not name.startswith(("scripts/", "src/")):
            continue
        path = Path(name)
        content = base64.b64decode(plan["files"][name], validate=True)
        if ".." in path.parts or hashlib.sha256(content).hexdigest() != expected:
            raise ValueError("Measured evaluation source changed")
        sources[name] = content
    if "scripts/v20_g1_evaluate.py" not in sources:
        raise ValueError("Missing measured G1 source snapshot")
    sources.update(asr_metadata(plan))
    for name in (
        "v208_public.py",
        "v208_public_worker.py",
        "v208_g1_eval_worker.py",
        "v20_score_g1.py",
        "v20_score_g0.py",
        "v2010_f1.py",
        "v2010_stable.py",
        "v2010_g3.py",
        "v2010_epoch.py",
        "v2010_g3_public.py",
        "v2010_i15.py",
        "v20_model_download.py",
    ):
        relative = "scripts/" + name
        content = (repo / relative).read_bytes()
        sources.setdefault(relative, content)
    output.mkdir(parents=True)
    for name, content in sources.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return {
        name: hashlib.sha256(content).hexdigest() for name, content in sources.items()
    }


def seal(plan, worker, output):
    validate_plan(plan)
    output = Path(output)
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    digest = lambda value: hashlib.sha256(value).hexdigest()
    cap = plan["hard_wall_seconds"]
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('public-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={digest(packed)!r}]
if len(matches)!=1:raise ValueError('Require one pinned private public job')
raw=zlib.decompress(matches[0].read_bytes());worker_bytes=(matches[0].parent/'public-worker.py').read_bytes()
if hashlib.sha256(raw).hexdigest()!={digest(raw)!r}:raise ValueError('Public plan changed')
if hashlib.sha256(worker_bytes).hexdigest()!={digest(worker)!r}:raise ValueError('Public worker changed')
plan=Path('/kaggle/working/public-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/public-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,{cap - 40}-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap}}}))
if code:raise RuntimeError('Preserve partial public evidence without retrying samples')
"""
    compile(code, "public-notebook", "exec")
    compile(worker, "public-worker", "exec")
    (output / "input").mkdir(parents=True, exist_ok=True)
    (output / "kernel").mkdir()
    (output / "input/public-plan.zlib").write_bytes(packed)
    (output / "input/public-worker.py").write_bytes(worker)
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
        "training": False,
        "promotion": False,
        "samples": 634 if "paired_shard" in plan else 317,
        "index": plan["index"],
        "hard_wall_seconds": cap,
        "estimate_hours": cap / 3600,
        "plan_sha256": digest(raw),
        "worker_sha256": digest(worker),
        "notebook_sha256": sha(notebook_path),
        "file_pins": len(plan["pins"]),
        "single_gpu_per_process": True,
        "gpu_shards": 2 if "paired_shard" in plan else 1,
        "state": "PREPARED_REQUIRES_PRIVATE_ACCESS_QUOTA_AND_IDLE_ACCOUNT_CLAIM",
    }
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def prepare(root, reference_path, spec_path, repo, output, index, cap=14400):
    repo, output = Path(repo), Path(output)
    reference = json.loads(Path(reference_path).read_text())
    require_reference(reference, spec_path, repo)
    if reference.get("final_training") == "G3":
        from v2010_g3_public import require_shard_budget

        require_shard_budget(reference, index, cap)
    if output.exists():
        raise ValueError("Never overwrite a prepared public job")
    if type(cap) is not int or not 0 < cap <= 14400:
        raise ValueError("Public inference must remain within four GPU hours per shard")
    files = {name: (repo / name).read_bytes() for name in reference["source_sha256"]}
    for name in (
        "v208_public.py",
        "v208_g1_eval_worker.py",
        "v20_score_g1.py",
        "v20_score_g0.py",
        "v2010_f1.py",
        "v2010_stable.py",
        "v2010_g3.py",
        "v2010_epoch.py",
        "v2010_g3_public.py",
        "v2010_i15.py",
        "v20_model_download.py",
    ):
        files["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    files["reference.json"] = Path(reference_path).read_bytes()
    files["spec.json"] = Path(spec_path).read_bytes()
    spec = json.loads(files["spec.json"])
    for name, expected in spec.get("asr_sha256", {}).items():
        if name in ASR_METADATA_NAMES:
            content = (repo / "asr" / name).read_bytes()
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError("Frozen ASR metadata differs from measured ASR2")
            files["asr/" + name] = content
    worker = (repo / "scripts/v208_public_worker.py").read_bytes()
    prepare_input(root, reference_path, spec_path, repo, output / "public-input", index)
    archive = output / "input/public-input.tar.gz"
    archive.parent.mkdir()
    with tarfile.open(archive, "w:gz") as stream:
        for path in sorted((output / "public-input").rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                stream.add(
                    path,
                    arcname=str(path.relative_to(output / "public-input")),
                    recursive=False,
                )
    plan = {
        "job": output.name,
        "authorization": "USER-APPROVED v22-A"
        if reference.get("measurement_policy") == "v22-public-measurement"
        else "USER-APPROVED v21"
        if reference.get("measurement_policy") == "v21-audio-public"
        else "USER-APPROVED v20.8",
        "training": False,
        "promotion": False,
        "mode": "public-audio",
        "index": index,
        "samples": 317,
        "hard_wall_seconds": cap,
        "model": reference["model"],
        "packages": reference["packages"],
        "files": {
            name: base64.b64encode(content).decode() for name, content in files.items()
        },
        "pins": {
            name: hashlib.sha256(content).hexdigest() for name, content in files.items()
        },
        "input_archive_sha256": sha(archive),
        "input_manifest_sha256": sha(output / "public-input/manifest.json"),
    }
    return seal(plan, worker, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "spec", "repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--index", type=int, choices=(0, 1), required=True)
    parser.add_argument("--hard-wall-seconds", type=int, default=14400)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.root,
                args.reference,
                args.spec,
                args.repo,
                args.output,
                args.index,
                args.hard_wall_seconds,
            )
        )
    )


if __name__ == "__main__":
    main()
