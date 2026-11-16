"""Build a private context/ASR2 comparison without labels or merged model uploads."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from asr_cuda_eval import verified_adapter
from kaggle_preflight import preflight, setup_cell
from prepare_asr_hf import digest
from prepare_kaggle_v5_train import cell
from research_asr_context import verify_input

from lifemate.asr import audio_references
from lifemate.data import read_jsonl
from lifemate.environment_context import environment_entities
from lifemate.run_io import atomic_json


def prepare(job_id, root, smoke=False):
    if Path(job_id).name != job_id:
        raise ValueError("Use a direct job ID")
    output = Path("outputs/kaggle") / job_id
    tracked = Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh job, preserve all prior outputs")
    training = Path("outputs/kaggle/k5-asr-lora-v5-01/training-data")
    data_manifest = json.loads((training / "manifest.json").read_text())
    original = json.loads(Path("outputs/splits.json").read_text())
    if data_manifest["original_manifest_sha256"] != digest("outputs/splits.json"):
        raise ValueError("Original split hash differs")
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original source dataset differs")
    parts = json.loads((training / "source-partitions.json").read_text())
    source_ids = set(parts["train-heldout"])
    if source_ids & set(parts["train"]) or not source_ids <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("ASR heldout sources overlap training or leave train1081")
    # These are the original 350 unique byte-hashed audio files, not a new split.
    heldout = read_jsonl_audio(training / "train-heldout.jsonl")
    if len(heldout) != 350:
        raise ValueError("Require original ASR heldout350")
    if set(heldout) & set(read_jsonl_audio(training / "train.jsonl")):
        raise ValueError("ASR audio train/heldout overlap")
    rows = sorted(
        (r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in source_ids),
        key=lambda r: r["id"],
    )
    requests = {}
    for row in rows:
        environment = json.loads(
            (root / "train/train_environment" / row["id"] / "state.json").read_text()
        )
        entities = environment_entities(environment, row["context"]["installed_apps"])
        for ref in audio_references(row):
            key = "audio/" + digest(root / "train" / ref) + ".wav"
            if key not in heldout:
                raise ValueError("Heldout source audio not found in frozen350")
            requests.setdefault(
                key, {"audio": key, "source_id": row["id"], "entities": entities}
            )
    if set(requests) != set(heldout):
        raise ValueError(
            "Could not map every heldout audio to its own source environment"
        )
    prior = Path("outputs/kaggle/v7-b-asr2-epoch-01/results/asr-lora-result")
    run = json.loads((prior / "run.json").read_text())
    verified_adapter(
        prior,
        run["provenance"]["model_manifest_sha256"],
        digest(training / "manifest.json"),
    )
    payload = output / "payload"
    (payload / "audio").mkdir(parents=True)
    for key in heldout:
        if digest(training / key) != Path(key).stem:
            raise ValueError("Frozen audio bytes differ")
        shutil.copy2(training / key, payload / key)
    for folder in ("scripts", "src/lifemate"):
        (payload / folder).mkdir(parents=True)
        for source in Path(folder).glob("*.py"):
            shutil.copy2(source, payload / folder / source.name)
    shutil.copy2("configs/models.json", payload / "models.json")
    (payload / "training-result").mkdir()
    for name in ("run.json", "summary.json"):
        shutil.copy2(prior / name, payload / "training-result" / name)
    shutil.copytree(prior / "adapter", payload / "training-result/adapter")
    atomic_json(payload / "requests.json", [requests[k] for k in sorted(requests)])
    atomic_json(
        payload / "config.json",
        {
            "job_id": job_id,
            "partition": "train-heldout",
            "samples": 350,
            "training_manifest_sha256": digest(training / "manifest.json"),
            "heldout_sha256": digest(training / "train-heldout.jsonl"),
            "original_manifest_sha256": digest("outputs/splits.json"),
            "context_source": "Only text entities from this sample's initial environment; input available at test per v8, not labels/final_state.",
            "shared_audio_policy": "Choose lexicographically first heldout source containing exact audio, fixed before model evaluation.",
        },
    )
    (payload / "requirements.txt").write_text(
        "torch==2.11.0\ntransformers==5.13.0\npeft==0.18.1\naccelerate==1.12.0\n"
        "safetensors==0.8.0\nhuggingface-hub==1.10.1\nlibrosa==0.11.0\n"
    )
    verify_input(payload)
    atomic_json(
        payload / "research-manifest.json",
        {
            "kind": "v8-research-asr-context",
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    old = json.loads(Path("kaggle/jobs/k5-asr-s5-v51-01/notebook.ipynb").read_text())
    install = "".join(old["cells"][1]["source"])
    install = install.replace(
        "runtime_header(INPUT)\nstarted", "runtime_header(INPUT)\nstarted", 1
    )
    install = install.replace(
        "import torch\nfrom huggingface_hub",
        'subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"], check=True, stdout=subprocess.DEVNULL)\nimport torch\nfrom huggingface_hub',
    )
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": old["metadata"],
        "cells": [
            setup_cell(
                "research-asr",
                job_id,
                f"\nimport os\nimport subprocess\nimport time\nSMOKE = {smoke!r}\n",
            ),
            cell(install),
            cell("""env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false", PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"))
command = [sys.executable, str(BUNDLE / "scripts/research_asr_context.py"), "--bundle", str(BUNDLE), "--model", str(NATIVE), "--output", str(WORK / "asr-context"), "--asr-context-from-env"]
if SMOKE: command.append("--smoke")
with (WORK / "inference.log").open("x") as log:
    result = run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT)
assert result.returncode == 0, "Preserve failed artifacts"
record = json.loads((WORK / "asr-context/run.json").read_text())
assert record["status"] == "complete" and record["completed"] == (2 if SMOKE else 350)
print({k: record[k] for k in ["status", "samples", "completed", "elapsed_seconds"]})
"""),
        ],
    }
    tracked.mkdir(parents=True)
    atomic_json(tracked / "notebook.ipynb", notebook)
    atomic_json(
        tracked / "kernel-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
            "title": "[Notebook]ZAIC26_" + job_id.replace("-", "_"),
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}"],
            "kernel_sources": [],
            "competition_sources": [],
        },
    )
    atomic_json(
        tracked / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}",
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    shutil.copytree(tracked, output / "kernel")
    report = preflight(output / "kernel/notebook.ipynb", upload)
    atomic_json(output / "preflight.json", report)
    return {
        "job": job_id,
        "preflight_layouts": len(report["layouts"]),
        "smoke": smoke,
        "audio": 350,
    }


def read_jsonl_audio(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    result = {row["audio"]: row["text"] for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate frozen audio")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job-id", required=True)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    print(json.dumps(prepare(a.job_id, a.root, a.smoke)))
