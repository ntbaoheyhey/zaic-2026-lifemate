"""Stage one pinned train-only ASR bundle and bounded two-GPU notebook."""

import argparse
import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def notebook_source(root_hash, candidates, seconds):
    return f'''import hashlib,json,os,shutil,signal,subprocess,sys,tarfile,time
from pathlib import Path
started=time.monotonic()
deadline=started+{seconds}-60
def bounded(command):
    process=subprocess.Popen(command,start_new_session=True)
    try:
        code=process.wait(timeout=max(1,deadline-time.monotonic()))
    except subprocess.TimeoutExpired:
        os.killpg(process.pid,signal.SIGKILL);process.wait();code=124
    if code: raise RuntimeError("Bounded command failed: "+str(code))
roots=list(Path('/kaggle/input').rglob('v22-asr-root.json'))
if not roots:
    archives=list(Path('/kaggle/input').rglob('v22-asr-bundle.tar.gz'))
    if len(archives)!=1:raise ValueError('Require one private ASR input')
    unpack=Path('/kaggle/working/unpacked');unpack.mkdir()
    with tarfile.open(archives[0]) as tar:tar.extractall(unpack,filter='data')
    roots=list(unpack.rglob('v22-asr-root.json'))
roots=[p for p in roots if hashlib.sha256(p.read_bytes()).hexdigest()=={root_hash!r}]
if len(roots)!=1:raise ValueError('Require exact pinned ASR source')
source=roots[0].parent
root=Path('/kaggle/working/v22-asr-source');root.mkdir()
for p in source.rglob('*'):
    relative=p.relative_to(source);target=root/relative
    if p.is_dir():target.mkdir(exist_ok=True)
    elif p.is_file():shutil.copyfile(p,target)
os.environ.update(HF_HUB_DISABLE_XET='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
bounded([sys.executable,'-m','pip','uninstall','-y','torchao'])
bounded([sys.executable,'-m','pip','install','--quiet','--disable-pip-version-check',
    'torch==2.11.0','transformers==5.13.0','peft==0.21.2','accelerate==1.12.0',
    'safetensors==0.8.0','huggingface-hub==1.10.1','tokenizers==0.22.2','numpy==2.1.3','scipy==1.16.3'])
os.environ['PYTHONPATH']=str(root/'src')+os.pathsep+str(root/'scripts')
remaining=max(1,deadline-time.monotonic()-10)
bounded([sys.executable,'-u',str(root/'scripts/v22_asr_notebook.py'),'--root',str(root),
    '--max-seconds',str(remaining)]+[x for c in {candidates!r} for x in ['--candidate',c]])
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{seconds}}}))
'''


def prepare(repo, data, pins, job, candidates, seconds=10800):
    repo, data, job = map(Path, (repo, data, job))
    if job.exists():
        raise ValueError("Do not rebuild an existing ASR job")
    if not 1 <= len(candidates) <= 2 or len(set(candidates)) != len(candidates):
        raise ValueError("Require one or two distinct candidates")
    from v22_asr_train import RECIPES

    if set(candidates) - RECIPES.keys() or not 900 <= seconds <= 14400:
        raise ValueError("Unknown candidate or unsupported wall budget")
    bundle = job / "bundle"
    bundle.mkdir(parents=True)
    shutil.copytree(data, bundle / "data", copy_function=os.link)
    for name in [
        "scripts/v22_asr_train.py",
        "scripts/v22_asr_parallel.py",
        "scripts/v22_asr_notebook.py",
        "scripts/train_asr_lora_cuda.py",
        "scripts/export_completed_asr_lora.py",
    ]:
        target = bundle / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
    shutil.copytree(repo / "src/lifemate", bundle / "src/lifemate",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(pins, bundle / "pins.json")
    if "Q-X" in candidates:
        source = repo / "models/v7-b-asr2-fp16-01"
        (bundle / "asr2").mkdir()
        for path in source.iterdir():
            if path.suffix in {".json", ".jinja"}:
                shutil.copyfile(path, bundle / "asr2" / path.name)
    paths = sorted(p for p in bundle.rglob("*") if p.is_file())
    hashes = {str(p.relative_to(bundle)): digest(p) for p in paths}
    root = bundle / "v22-asr-root.json"
    root.write_text(json.dumps({"files_sha256": hashes}, indent=2) + "\n")
    inputs, kernel = job / "input", job / "kernel"
    inputs.mkdir()
    kernel.mkdir()
    with tarfile.open(inputs / "v22-asr-bundle.tar.gz", "w:gz", compresslevel=1) as tar:
        tar.add(bundle, arcname="v22-asr-bundle")
    shutil.copyfile(root, inputs / "asr-source-receipt.json")
    if "Q-X" in candidates:
        source = repo / "models/v7-b-asr2-fp16-01/model.safetensors"
        if digest(source) != "301ea95a2011dbf68e61e7cb5d41502c22294a279cd2eb3577a60ee94ca555bf":
            raise ValueError("ASR2 tensor source changed")
        os.link(source, inputs / "v22-asr2-301ea95a.safetensors")
    code = notebook_source(digest(root), candidates, seconds)
    compile(code, "notebook", "exec")
    notebook = {"cells": [{"cell_type": "code", "metadata": {}, "outputs": [],
                           "execution_count": None, "source": code.splitlines(True)}],
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
                "nbformat": 4, "nbformat_minor": 5}
    path = kernel / "notebook.ipynb"
    path.write_text(json.dumps(notebook, indent=2) + "\n")
    receipt = {"authorization": "USER-APPROVED v22-B", "candidates": candidates,
               "hard_wall_seconds": seconds, "estimate_hours": seconds / 3600,
               "physical_gpu_hour_cap": seconds * 2 / 3600,
               "notebook_sha256": digest(path), "source_sha256": digest(root),
               "data_manifest_sha256": digest(data / "manifest.json"),
               "train_clips": 4502, "dev_clips": 534, "training": True,
               "public_or_private_test_included": False}
    (job / "preflight.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--candidate", action="append", required=True)
    parser.add_argument("--seconds", type=int, default=10800)
    args = parser.parse_args()
    print(json.dumps(prepare(args.repo, args.data, args.pins, args.job, args.candidate, args.seconds)))
