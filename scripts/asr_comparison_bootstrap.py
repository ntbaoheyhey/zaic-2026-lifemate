"""Provision pinned Kaggle environments without modifying the kernel Python."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path


def command(args, **kwargs):
    print(json.dumps({"stage": "setup", "command": args[:5]}), flush=True)
    subprocess.run(args, check=True, **kwargs)


def launch(bundle, model_key, mode, resume=""):
    bundle = Path(bundle).resolve()
    config_file = bundle / "asr-comparison.json"
    config = json.loads(config_file.read_text())
    spec = config["models"][model_key]
    work = Path("/kaggle/working/asr-comparison")
    temporary = Path("/kaggle/temp/asr-comparison")
    work.mkdir(parents=True, exist_ok=True)
    temporary.mkdir(parents=True, exist_ok=True)
    assert mode in {"preflight", "full"}
    manifest = json.loads((bundle / "asr-comparison-package.json").read_text())
    for name, expected in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if (
            not path.is_relative_to(bundle)
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError("Comparison code/config package checksum mismatch")
    matches = [
        path.parent
        for path in Path("/kaggle/input").rglob("manifest.json")
        if hashlib.sha256(path.read_bytes()).hexdigest()
        == config["data_manifest_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Attach exactly one copy of the frozen ASR2 training dataset")
    data = matches[0]
    environment = {
        **os.environ,
        "CUDA_VISIBLE_DEVICES": "0",
        "TOKENIZERS_PARALLELISM": "false",
        "HF_HOME": str(temporary / "hf"),
        "WANDB_DISABLED": "true",
        "PYTHONUNBUFFERED": "1",
        "OMP_NUM_THREADS": "2",
    }
    python = sys.executable
    icefall = temporary / "icefall"
    if spec["family"] == "gipformer":
        # Official k2/kaldifeat CUDA wheels are cp311 and torch2.8-specific.
        # The normal Kaggle Python remains untouched for the other pipelines.
        command([python, "-m", "pip", "install", "uv==0.9.7"])
        venv = temporary / "gipformer-venv"
        command(
            [
                python,
                "-m",
                "uv",
                "venv",
                "--python",
                "3.11.14",
                "--managed-python",
                str(venv),
            ]
        )
        python = str(venv / "bin/python")
        uv = [sys.executable, "-m", "uv", "pip", "install", "--python", python]
        command(
            uv
            + [
                "torch==2.8.0",
                "torchaudio==2.8.0",
                "--index-url",
                "https://download.pytorch.org/whl/cu128",
            ]
        )
        wheels = json.loads((bundle / "gipformer-wheels.json").read_text())
        command(uv + ["--no-deps", wheels["k2"], wheels["kaldifeat"]])
        command(
            uv
            + [
                "numpy==1.26.4",
                "lhotse==1.32.0",
                "sentencepiece==0.2.1",
                "tensorboard==2.20.0",
                "kaldialign==0.12.0",
                "pypinyin==0.50.0",
                "huggingface-hub==1.10.1",
                "graphviz==0.21",
                "soundfile==0.13.1",
                "librosa==0.11.0",
            ]
        )
        with tarfile.open(bundle / "icefall-source.tgz.bin") as archive:
            for member in archive.getmembers():
                path = (temporary / member.name).resolve()
                if (
                    not path.is_relative_to(temporary)
                    or member.issym()
                    or member.islnk()
                ):
                    raise ValueError("Unsafe vendored icefall source archive")
            archive.extractall(temporary, filter="data")
    else:
        command(
            [
                python,
                "-m",
                "pip",
                "install",
                "transformers==5.13.0",
                "peft==0.18.1",
                "accelerate==1.12.0",
                "huggingface-hub==1.10.1",
                "safetensors==0.8.0",
                "librosa==0.11.0",
            ]
        )
    # Downloads run in the same interpreter as the trainer. No credentials are
    # needed for these public, revision-pinned upstream checkpoints.
    model = temporary / model_key
    download = temporary / "download_model.py"
    download.write_text(
        "from huggingface_hub import snapshot_download\n"
        + "snapshot_download(repo_id="
        + repr(spec["repo_id"])
        + ", revision="
        + repr(spec["revision"])
        + ", local_dir="
        + repr(str(model))
        + ", allow_patterns=['*.json','*.txt','*.jinja','*.safetensors','*.bin','model.pt','bpe.model','README.md','LICENSE*'])\n"
    )
    command([python, str(download)], env=environment)
    freeze = (
        [python, "-m", "pip", "freeze"]
        if spec["family"] != "gipformer"
        else [sys.executable, "-m", "uv", "pip", "freeze", "--python", python]
    )
    with (work / "requirements-measured.txt").open("w") as handle:
        command(freeze, stdout=handle, env=environment)
    environment.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    args = [
        python,
        str(bundle / "train_asr_comparison.py"),
        "--model-key",
        model_key,
        "--config",
        str(config_file),
        "--data",
        str(data),
        "--model",
        str(model),
        "--output",
        str(work),
        "--scratch",
        str(temporary / "trainer"),
        "--mode",
        mode,
        "--budget-hours",
        "9",
    ]
    if spec["family"] == "gipformer":
        args += ["--icefall", str(icefall)]
    if resume:
        args += ["--resume", str(resume)]
    with (work / "training.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=environment,
        )
        for line in process.stdout:
            log.write(line)
            log.flush()
            print(line, end="", flush=True)
        return_code = process.wait()
    if return_code:
        raise RuntimeError(
            f"ASR comparison failed ({return_code}); inspect asr-comparison/training.log"
        )
    print((work / "summary.json").read_text(), flush=True)
