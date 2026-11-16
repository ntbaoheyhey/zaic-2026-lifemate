"""Package paired epoch training and input-only T100/H150 rollout evaluation."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight, setup_cell
from prepare_kaggle_v5_train import cell
from v15_candidate_panel import verify_input
from v15_panel import digest

from lifemate.run_io import atomic_json


def prepare(args):
    if args.output.exists() or args.arm not in {"mmr_quota", "none"}:
        raise ValueError("Fresh experiment directory and declared arm required")
    bundle = args.output / "payload"
    shutil.copytree(args.training / args.arm, bundle)
    evaluation = bundle / "evaluation"
    evaluation.mkdir()
    for name in ("data", "fewshot"):
        shutil.copytree(args.control / name, evaluation / name)
    shutil.copy2(args.control / "original.json", evaluation / "original.json")
    for folder in ("src/lifemate", "scripts"):
        (bundle / folder).mkdir(parents=True)
        for path in Path(folder).glob("*.py"):
            shutil.copy2(path, bundle / folder / path.name)
    shutil.copy2("configs/models.json", bundle / "models.json")
    config = json.loads((bundle / "config.json").read_text())
    control = json.loads((args.control / "config.json").read_text())
    config["evaluation"] = {
        key: control[key]
        for key in ("panels", "runtime", "bank_pin", "initial_state_hashes")
    }
    config["versions"] = {
        "torch": "2.11.0",
        "transformers": "5.13.0",
        "peft": "0.21.2",
        "accelerate": "1.12.0",
        "safetensors": "0.8.0",
        "huggingface-hub": "1.10.1",
        "flash-linear-attention": "0.6.0",
        "fla-core": "0.6.0",
        "bitsandbytes": "0.50.2",
    }
    atomic_json(bundle / "config.json", config)
    verify_input(bundle)
    atomic_json(
        bundle / "research-manifest.json",
        {
            "kind": "v15-train",
            "files_sha256": {
                str(p.relative_to(bundle)): digest(p)
                for p in sorted(bundle.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload = args.output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(bundle, arcname="payload")
    cells = [setup_cell("v15-train", args.id, "\nimport os\nimport subprocess\n")]
    cells.append(
        cell("""with (WORK / "install.log").open("x") as log:
    subprocess.run([sys.executable,"-m","pip","uninstall","-y","torchao","flash-linear-attention","fla-core","causal-conv1d"],check=True,stdout=log,stderr=subprocess.STDOUT)
    subprocess.run([sys.executable,"-m","pip","install",*[k+"=="+v for k,v in config["versions"].items()]],check=True,stdout=log,stderr=subprocess.STDOUT)
runtime_header(INPUT)
MODEL = TEMP / "base"
env = dict(os.environ,PYTHONPATH=str(BUNDLE/"src")+":"+str(BUNDLE/"scripts"),TOKENIZERS_PARALLELISM="false")
with (WORK/"download.log").open("x") as log:
    subprocess.run([sys.executable,str(BUNDLE/"scripts/download_cuda_models.py"),"--model","qwen3.5-4b","--output",str(MODEL),"--registry",str(BUNDLE/"models.json")],check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
pin_path = MODEL / "download-manifest.json"
pin = json.loads(pin_path.read_text())
pin["files_sha256"] = {p.name:sha256_file(p) for p in sorted(MODEL.iterdir()) if p.is_file() and p.name != pin_path.name}
pin_path.write_text(json.dumps(pin,indent=2))
env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
TRAIN = WORK / "training"
with (WORK/"training.log").open("x") as log:
    subprocess.run([sys.executable,str(BUNDLE/"scripts/v15_train_cuda.py"),"--bundle",str(BUNDLE),"--model",str(MODEL),"--output",str(TRAIN),"--through-epoch","1","--seconds","33000"],check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
print(json.loads((TRAIN/"run.json").read_text())["status"],flush=True)
""")
    )
    cells.append(
        cell("""record = json.loads((TRAIN/"run.json").read_text())
if record["status"] == "epoch-complete":
    MERGED = WORK / "epoch-fp16"
    with (WORK/"export.log").open("x") as log:
        subprocess.run([sys.executable,str(BUNDLE/"scripts/v15_export_epoch.py"),"--bundle",str(BUNDLE),"--base",str(MODEL),"--result",str(TRAIN),"--output",str(MERGED)],check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
    for panel in ("T100","H150"):
        with (WORK/(panel+".log")).open("x") as log:
            subprocess.run([sys.executable,str(BUNDLE/"scripts/v15_candidate_panel.py"),"--bundle",str(BUNDLE),"--model",str(MERGED),"--panel",panel,"--output",str(WORK/(panel+".jsonl"))],check=True,env={**env,"CUDA_VISIBLE_DEVICES":"0"},stdout=log,stderr=subprocess.STDOUT)
        print({"panel":panel,"status":"complete;local scoring pending"},flush=True)
else:
    print({"status":"continuation-required","checkpoint":record["checkpoint"]},flush=True)
with (WORK/"requirements.txt").open("x") as log:
    subprocess.run([sys.executable,"-m","pip","freeze"],check=True,stdout=log)
""")
    )
    kernel = args.output / "kernel"
    atomic_json(
        kernel / "notebook.ipynb",
        {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                }
            },
            "cells": cells,
        },
    )
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": "<KAGGLE_OWNER>/notebook-zaic26-" + args.id,
            "title": "[Notebook]ZAIC26_" + args.id.replace("-", "_"),
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": ["<KAGGLE_OWNER>/dataset-zaic26-" + args.id],
            "kernel_sources": [],
            "competition_sources": [],
        },
    )
    atomic_json(
        args.output / "preflight.json", preflight(kernel / "notebook.ipynb", upload)
    )
    print(
        json.dumps(
            {
                "id": args.id,
                "arm": args.arm,
                "preflight": "PASS",
                "bundle_sha256": digest(bundle / "research-manifest.json"),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("training", "control", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--arm", choices=("mmr_quota", "none"), required=True)
    prepare(parser.parse_args())
