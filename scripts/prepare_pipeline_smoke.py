"""Prepare a private five-sample Kaggle check of the exact Docker entrypoint."""

import argparse
import json
import os
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from kaggle_preflight import preflight


def prepare(job, parent, release, output, model_handoff):
    parent, release, output = map(Path, (parent, release, output))
    if output.exists():
        raise ValueError("Preserve previous job artifacts; choose a fresh output")
    spec = json.loads((release / "release.json").read_text())
    models = json.loads(Path(model_handoff).read_text())
    model = next(m for m in models["models"] if m["id"] == "asr-ft-epoch2-01")
    remote = model["kaggle_source"]
    payload = output / "payload"
    shutil.copytree(parent / "payload", payload)
    for name in (
        "release.json",
        "cuda_release_entrypoint.py",
        "runtime-requirements.txt",
    ):
        shutil.copy2(release / name, payload / name)
    manifest = {
        "files_sha256": {
            str(p.relative_to(payload)): digest(p)
            for p in sorted(payload.rglob("*"))
            if p.is_file()
            and p.name != "kaggle-manifest.json"
            and "__pycache__" not in p.parts
        }
    }
    (payload / "kaggle-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    relative = "package/models/asr/model.safetensors"
    expected = remote["files_sha256"]["model.safetensors"]
    if digest(payload / relative) != expected:
        raise ValueError("Remote ASR source differs from the frozen package")
    fixture = output / "preflight-external" / remote["path"] / "model.safetensors"
    fixture.parent.mkdir(parents=True)
    os.link(payload / relative, fixture)
    dataset, kernel = output / "dataset", output / "kernel"
    dataset.mkdir()
    kernel.mkdir()
    with tarfile.open(dataset / "bundle.tar.gz", "w:gz", compresslevel=3) as archive:
        for p in sorted(payload.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = str(p.relative_to(payload))
            if rel == relative:
                continue
            if p.suffix == ".safetensors":
                raise ValueError("Do not upload model weights")
            archive.add(p, arcname="payload/" + rel, recursive=False)
    external = {
        relative: {
            "source_suffix": remote["path"] + "/model.safetensors",
            "sha256": expected,
        }
    }
    setup = (
        Path(__file__).with_name("kaggle_inputs.py").read_text()
        + f"""
WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / {job!r}
prepared = prepare_input(INPUT, TEMP, "audio", external_weights={external!r})
BUNDLE, PACKAGE, DATA, SETUP = (prepared[k] for k in ("bundle", "package", "data", "setup"))
config = prepared["config"]
assert sha256_file(BUNDLE / "cuda_release_entrypoint.py") == {spec["entrypoint_sha256"]!r}
assert json.loads((BUNDLE / "release.json").read_text())["package_sha256"] == {spec["package_sha256"]!r}
"""
    )
    run = """import subprocess, time
os.environ.update(CUDA_VISIBLE_DEVICES="0", PYTHONDONTWRITEBYTECODE="1", TOKENIZERS_PARALLELISM="false")
env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(PACKAGE / "src"), str(PACKAGE / "scripts")]))
def stage(name, command, offline=False):
    with (WORK / (name + ".log")).open("x") as log:
        result = subprocess.run(command, env=dict(env, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1") if offline else env, stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    print({"stage":name,"exit":result.returncode}, flush=True)
    assert result.returncode == 0, "Stage failed; preserve outputs, never retry samples"
stage("remove-causal", [sys.executable,"-m","pip","uninstall","-y","causal-conv1d"])
stage("install", [sys.executable,"-m","pip","install","--only-binary=:all:","--extra-index-url","https://download.pytorch.org/whl/cu130","-r",str(BUNDLE / "runtime-requirements.txt")])
stage("materialize", [sys.executable,str(SETUP / "materialize_cuda_package.py"),"--package",str(PACKAGE),"--cache",str(TEMP / "downloads")])
release = json.loads((BUNDLE / "release.json").read_text())
assert sha256_file(PACKAGE / "package.json") == release["package_sha256"]
shutil.copy2(PACKAGE / "package.json", WORK / "package.json")
shutil.copy2(BUNDLE / "release.json", WORK / "release.json")
stage("smoke", [sys.executable,str(BUNDLE / "cuda_release_entrypoint.py"),"--release",str(BUNDLE / "release.json"),"--input",str(DATA / "data"),"--split","train","--dev-a-bundle",str(DATA),"--dev-a-limit","5","--output",str(WORK / "submission.jsonl")], offline=True)
summary = json.loads((WORK / "submission.summary.json").read_text())
run = json.loads((WORK / "submission.run.json").read_text())
assert run["status"] == "complete" and summary["samples"] == 5
assert summary["execution_errors"] == 0 and summary["uncertain_tool_calls"] == 0
assert summary["validation"]["unknown_state_hashes"] == 0
import re, importlib.metadata, torch
assert torch.cuda.get_device_name(0) == "Tesla T4"
assert summary["dtype"] == "float16"
rows = [json.loads(line) for line in (WORK / "submission.jsonl").read_text().splitlines()]
assert len(rows) == 5 and len({r["id"] for r in rows}) == 5
for row in rows:
    assert set(row) == {"id","tool_calls","state_hash"}
    assert isinstance(row["tool_calls"], list) and re.fullmatch("[0-9a-f]{64}", row["state_hash"])
    for call in row["tool_calls"]:
        assert set(call) == {"name","arguments"} and isinstance(call["name"],str) and isinstance(call["arguments"],dict)
versions = {}
for line in (BUNDLE / "runtime-requirements.txt").read_text().splitlines():
    name, expected = line.split("==")
    versions[name] = importlib.metadata.version(name)
    assert versions[name] == expected, "Docker/Kaggle pip version differs"
with (WORK / "runtime-freeze.txt").open("x") as f:
    subprocess.run([sys.executable,"-m","pip","freeze"],stdout=f,check=True)
verification = {"samples":5,"format":"PASS","entrypoint_sha256":sha256_file(BUNDLE / "cuda_release_entrypoint.py"),"package_sha256":release["package_sha256"],"runtime_versions":versions,"timeouts":summary["timeouts"],"execution_errors":0,"gate_passed":False,"platform":"kaggle","gpu":"Tesla T4","dtype":"float16"}
(WORK / "verification.json").write_text(json.dumps(verification,indent=2)+"\\n")
print({"smoke5":"PASS","timeouts":summary["timeouts"],"gate_passed":False})
"""
    cells = [
        {
            "cell_type": "code",
            "metadata": {"tags": ["lifemate-preflight"]} if i == 0 else {},
            "execution_count": None,
            "outputs": [],
            "source": s.splitlines(keepends=True),
        }
        for i, s in enumerate([setup, run])
    ]
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    (kernel / "notebook.ipynb").write_text(json.dumps(notebook, indent=2) + "\n")
    meta = json.loads((parent / "kernel/kernel-metadata.json").read_text())
    owner = remote["ref"].split("/")[0]
    meta.update(
        id=owner + "/notebook-zaic26-" + job,
        title="[Notebook]ZAIC26_" + job,
        code_file="notebook.ipynb",
        is_private="true",
        enable_gpu="true",
        enable_internet="true",
        dataset_sources=[owner + "/lifemate-" + job],
        kernel_sources=[remote["ref"]],
    )
    (kernel / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    dm = {
        "id": meta["dataset_sources"][0],
        "title": "LifeMate " + job,
        "licenses": [{"name": "other"}],
        "description": "Private dev-A input/audio/environment and frozen source. No labels, final states or weights. Pipeline format smoke only.",
    }
    (dataset / "dataset-metadata.json").write_text(json.dumps(dm, indent=2) + "\n")
    report = preflight(
        kernel / "notebook.ipynb", dataset, [output / "preflight-external"]
    )
    (output / "preflight-final.json").write_text(json.dumps(report, indent=2) + "\n")
    record = {
        "id": job,
        "status": "PREPARED-NOT-PUSHED",
        "best_snapshot": json.loads(Path("outputs/BEST.json").read_text()),
        "release": str(release),
        "entrypoint_sha256": spec["entrypoint_sha256"],
        "package_sha256": spec["package_sha256"],
        "notebook_sha256": report["notebook_sha256"],
        "archive_sha256": digest(dataset / "bundle.tar.gz"),
        "preflight_layouts": report["layouts"],
        "gpu_hours_estimate": 0.5,
        "samples": 5,
        "platform": "kaggle",
        "gpu": "Tesla T4",
        "dtype": "float16",
        "gate_passed": False,
    }
    (output / "run.json").write_text(json.dumps(record, indent=2) + "\n")
    return {"job": job, "preflight4": "PASS", "weights_uploaded": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("job", "parent", "release", "output", "model-handoff"):
        parser.add_argument("--" + name, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
