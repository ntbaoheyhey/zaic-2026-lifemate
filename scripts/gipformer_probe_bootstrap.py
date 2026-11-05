"""Provision the audited native ASR ABI, then run the inference-only parity gate."""

import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path


def provision(bundle, temporary):
    """Use the G0-validated ABI without importing it into the LLM interpreter."""
    bundle = Path(bundle).resolve()
    temporary = Path(temporary)
    temporary.mkdir(parents=True, exist_ok=False)

    def run(args, **kwargs):
        subprocess.run(args, check=True, timeout=900, **kwargs)

    run([sys.executable, "-m", "pip", "install", "uv==0.9.7"])
    venv = temporary / "native"
    run(
        [
            sys.executable,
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
    run(
        uv
        + [
            "torch==2.8.0",
            "torchaudio==2.8.0",
            "--index-url",
            "https://download.pytorch.org/whl/cu128",
        ]
    )
    wheels = json.loads((bundle / "gipformer-wheels.json").read_text())
    run(uv + ["--no-deps", wheels["k2"], wheels["kaldifeat"]])
    run(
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
            target = (temporary / member.name).resolve()
            if not target.is_relative_to(temporary) or not (
                member.isfile() or member.isdir()
            ):
                raise ValueError("Unsafe icefall source archive")
        archive.extractall(temporary, filter="data")
    return {"python": python, "icefall": str(temporary / "icefall")}


def launch(bundle, mode):
    if mode not in {"preflight", "full"}:
        raise ValueError("MODE must be preflight or full")
    bundle = Path(bundle).resolve()
    sys.path.insert(0, str(bundle / "src"))
    from lifemate.gipformer_runtime import digest

    pins = json.loads((bundle / "probe-pins.json").read_text())
    for name, expected in json.loads((bundle / "probe-package.json").read_text())[
        "files_sha256"
    ].items():
        target = (bundle / name).resolve()
        if not target.is_relative_to(bundle) or digest(target) != expected:
            raise ValueError("Runtime probe package changed")
    runtime = [
        p
        for p in Path("/kaggle/input").rglob("ASR_RUNTIME.json")
        if digest(p) == pins["runtime_manifest_sha256"]
    ]
    data = [
        p
        for p in Path("/kaggle/input").rglob("manifest.json")
        if digest(p) == pins["data_manifest_sha256"]
    ]
    if len(runtime) != 1 or len(data) != 1:
        raise ValueError("Attach exactly the frozen v3 model and ASR training bundle")
    native = provision(bundle, "/kaggle/temp/gipformer-runtime")
    python = native["python"]

    def run(args, **kwargs):
        subprocess.run(args, check=True, timeout=900, **kwargs)

    output = Path("/kaggle/working/gipformer-runtime-probe")
    environment = {
        **os.environ,
        "PYTHONPATH": str(bundle / "src"),
        "CUDA_VISIBLE_DEVICES": "0",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "OMP_NUM_THREADS": "2",
    }
    # Parent deliberately uses the original interpreter, like the LLM process.
    # Only the isolated child imports Torch2.8/k2/kaldifeat.
    run(
        [
            sys.executable,
            str(bundle / "scripts/gipformer_runtime_probe.py"),
            "--model",
            str(runtime[0].parent),
            "--data",
            str(data[0].parent),
            "--python",
            python,
            "--icefall",
            native["icefall"],
            "--pins",
            str(bundle / "probe-pins.json"),
            "--output",
            str(output),
            "--mode",
            mode,
        ],
        env=environment,
    )
    with (output / "native-requirements.txt").open("x") as handle:
        run(
            [sys.executable, "-m", "uv", "pip", "freeze", "--python", python],
            stdout=handle,
        )
    print((output / "summary.json").read_text(), flush=True)
