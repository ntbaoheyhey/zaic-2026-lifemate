"""Stage S1 from the immutable old context and transport only a source overlay."""

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import zlib
from pathlib import Path

from submission_entrypoint import runtime_config
from v20_g1_evaluate import verify_files
from v22_release_entrypoint import configuration
from v22_release_guideline import TOOLING, write_files
from v24_release_qualification import panel_contract


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe_name(name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Source path escapes the frozen context")
    return name


def prepare(repo, baseline, output, contract, rows):
    """Called after the user's build start; it never copies old model tensors."""
    repo, baseline, output = (Path(p).resolve() for p in (repo, baseline, output))
    if output.exists() or output == baseline or output.is_relative_to(baseline):
        raise ValueError("Never overwrite a release or its sealed baseline")
    old = json.loads((baseline / "release.json").read_text())
    if old["status"] != "sealed":
        raise ValueError("Start from the immutable sealed baseline")
    verify_files(baseline, old["source_sha256"])
    # The scored reference uses 50 seconds. Validate that measured contract,
    # then stage production defaults; P50 explicitly overrides them later.
    measured = runtime_config(contract["controller"], measurement_budget=True)
    controller = configuration({**measured, "timeout": 30})
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "scripts", "src"], cwd=repo, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    names = subprocess.check_output(
        ["git", "ls-files", "scripts/*.py", "src/*.py"], cwd=repo, text=True
    ).splitlines()
    if "scripts/v24_release_worker.py" not in names:
        raise ValueError("The packaging worker must be committed before source freeze")
    panel = panel_contract(rows)
    # Keep the baseline Docker recipe; replace source and all model-specific metadata.
    shutil.copytree(baseline, output, ignore=shutil.ignore_patterns(
        "models", "training_code", "qualification", "release.json", "__pycache__", "*.pyc"
    ))
    for directory in (output / "package/scripts", output / "package/src"):
        if directory.exists():
            shutil.rmtree(directory)
    for name in names:
        target = output / "package" / safe_name(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
    required = write_files(output)
    packages = {key: value for key, value in contract["packages"].items()
                if key not in {"flash-linear-attention", "fla-core"}}
    (output / "runtime-requirements.txt").write_text(
        "".join(f"{key}=={value}\n" for key, value in sorted({**packages, **TOOLING}.items()))
    )
    source_pins = {"package/" + name: digest(output / "package" / name) for name in names}
    source_pins.update({name: digest(output / name)
                        for name in [*required, "Dockerfile", "runtime-requirements.txt"]})
    release = {
        "format": "v22-offline", "status": "source-only", "source_commit": commit,
        "base_model": "Qwen/Qwen3-4B-Instruct-2507", "watchdog_seconds": 30,
        "internal_seconds": 27, "context_limit": 16384,
        "clock_assumption": "model initialization before sample dispatch",
        "controller": controller,
        "packages": packages, "tooling_packages": TOOLING,
        "checkpoint_spec_sha256": contract["spec_sha256"],
        "reference_public_sha256": contract["public_result"]["public_sha256"],
        "qualification_panel": panel, "source_sha256": source_pins,
        "training_reproduction": "pending-frozen-selection",
    }
    (output / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    return release


def overlay(context, baseline_plan, packed_sha256):
    """Reuse pinned source already mounted in a private dataset; transmit no data."""
    context = Path(context)
    packed = Path(baseline_plan).read_bytes()
    if hashlib.sha256(packed).hexdigest() != packed_sha256:
        raise ValueError("Baseline source plan changed")
    original = json.loads(zlib.decompress(packed))
    release = json.loads((context / "release.json").read_text())
    verify_files(context, release["source_sha256"])
    overrides = {}
    for name, pin in release["source_sha256"].items():
        safe_name(name)
        source_key = name.removeprefix("package/")
        encoded = original["files"].get(source_key)
        if encoded is not None:
            raw = base64.b64decode(encoded, validate=True)
            if hashlib.sha256(raw).hexdigest() != original["pins"][source_key]:
                raise ValueError("Baseline embedded source changed")
            if hashlib.sha256(raw).hexdigest() == pin:
                continue
        overrides[name] = (context / name).read_text()
    return {
        "baseline_plan_name": Path(baseline_plan).name,
        "baseline_plan_sha256": packed_sha256,
        "release": (context / "release.json").read_text(),
        "overrides": overrides,
    }


def restore(payload, baseline_plan, destination):
    packed = Path(baseline_plan).read_bytes()
    if hashlib.sha256(packed).hexdigest() != payload["baseline_plan_sha256"]:
        raise ValueError("Baseline source plan changed")
    original = json.loads(zlib.decompress(packed))
    release = json.loads(payload["release"])
    destination = Path(destination)
    if destination.exists():
        raise ValueError("Never overwrite staged source")
    files = {}
    for name, pin in release["source_sha256"].items():
        safe_name(name)
        if name in payload["overrides"]:
            raw = payload["overrides"][name].encode()
        else:
            key = name.removeprefix("package/")
            raw = base64.b64decode(original["files"][key], validate=True)
            if hashlib.sha256(raw).hexdigest() != original["pins"][key]:
                raise ValueError("Baseline embedded source changed")
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("Transport differs from the frozen inference source")
        files[name] = raw
    for name, raw in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        if target.suffix == ".sh":
            target.chmod(0o755)
    (destination / "release.json").write_text(payload["release"])
    return release


def notebook(payload, plan):
    """The remote supervisor kills its own process group at the registered wall cap."""
    transport = base64.b64encode(zlib.compress(json.dumps(payload).encode(), 9)).decode()
    # Bootstrap has no project imports until every frozen source hash is checked.
    code = f'''import base64,hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
payload=json.loads(zlib.decompress(base64.b64decode({transport!r})))
plan={plan!r}
inputs=Path('/kaggle/input')
matches=[p for p in inputs.rglob(payload['baseline_plan_name']) if hashlib.sha256(p.read_bytes()).hexdigest()==payload['baseline_plan_sha256']]
if len(matches)!=1:raise ValueError('Require one pinned existing private source input')
base=json.loads(zlib.decompress(matches[0].read_bytes()))
release=json.loads(payload['release'])
root=Path('/kaggle/temp')/(plan['job']+'-source')
root.mkdir(parents=True,exist_ok=False)
for name,pin in release['source_sha256'].items():
 target=root/name
 if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe source path')
 if name in payload['overrides']:raw=payload['overrides'][name].encode()
 else:
  key=name.removeprefix('package/')
  raw=base64.b64decode(base['files'][key],validate=True)
  if hashlib.sha256(raw).hexdigest()!=base['pins'][key]:raise ValueError('Baseline source changed')
 if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('Frozen source changed')
 target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 if target.suffix=='.sh':target.chmod(0o755)
(root/'release.json').write_text(payload['release'])
work=Path('/kaggle/working')
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao','causal-conv1d'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
 packages={{**release['packages'],**release['tooling_packages']}}
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:']+[k+'=='+v for k,v in packages.items()],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
plan['worker_seconds']=max(1,int(plan['hard_wall_seconds']-90-(time.monotonic()-started)))
path=Path('/kaggle/temp')/(plan['job']+'-plan.json');path.write_text(json.dumps(plan))
env=dict(os.environ,CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED='2026',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(root/'package/scripts')+os.pathsep+str(root/'package/src'))
process=subprocess.Popen([sys.executable,str(root/'package/scripts/v24_release_worker.py'),'--plan',str(path),'--source',str(root)],env=env,start_new_session=True)
try:code=process.wait(timeout=max(1,plan['hard_wall_seconds']-60-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGKILL);process.wait();code=124
(work/'wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_wall_seconds':plan['hard_wall_seconds'],'physical_gpu_hour_cap':plan['physical_gpu_hour_cap']}}))
if code:raise RuntimeError('Packaging phase failed; retain evidence and diagnose')
'''
    compile(code, "v24-packaging-notebook", "exec")
    result = {"nbformat": 4, "nbformat_minor": 5,
              "metadata": {"kernelspec": {"name": "python3", "language": "python", "display_name": "Python 3"}},
              "cells": [{"cell_type": "code", "id": "frozen-release-phase", "metadata": {},
                         "outputs": [], "execution_count": None, "source": code.splitlines(True)}]}
    if len(json.dumps(result).encode()) >= 1_000_000:
        raise ValueError("Kaggle notebook exceeds the source size limit")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "baseline", "output", "contract", "data-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    from v21_release import visible_rows

    layout = {"input": args.data_root / "public_test/public_test.jsonl", "split": "public_test"}
    rows = visible_rows(layout, args.data_root, release_input=True)
    result = prepare(args.repo, args.baseline, args.output, json.loads(args.contract.read_text()), rows)
    print(json.dumps({"status": result["status"], "source_commit": result["source_commit"],
                      "source_files": len(result["source_sha256"]), "weights_copied": False}))


if __name__ == "__main__":
    main()
