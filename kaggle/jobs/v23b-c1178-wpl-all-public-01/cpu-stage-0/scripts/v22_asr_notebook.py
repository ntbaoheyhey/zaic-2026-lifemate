"""Run two independent ASR candidates on the two T4s of one private notebook."""

import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ASR2_SHA256 = "301ea95a2011dbf68e61e7cb5d41502c22294a279cd2eb3577a60ee94ca555bf"


def mounted_asr2(inputs):
    """Accept the same pinned tensors from a dataset or the original notebook."""
    matches = []
    for name in ("v22-asr2-301ea95a.safetensors", "model.safetensors"):
        for path in Path(inputs).rglob(name):
            with path.open("rb") as handle:
                actual = hashlib.file_digest(handle, "sha256").hexdigest()
            if actual == ASR2_SHA256:
                matches.append(path)
    if len(matches) != 1:
        raise ValueError("Require one exact pinned ASR2 checkpoint")
    return matches[0]


def candidate_command(root, candidate, pins, gpu, output, seconds):
    from v22_asr_train import RECIPES

    repo = RECIPES[candidate][0]
    revision = pins[repo]["revision"] if candidate != "Q-X" else "ASR2-checkpoint-792"
    command = [
        sys.executable,
        "-u",
        str(root / "scripts/v22_asr_train.py"),
        "--data",
        str(root / "data"),
        "--output",
        str(output / candidate),
        "--candidate",
        candidate,
        "--revision",
        revision,
        "--max-seconds",
        str(seconds),
        "--smoke-seconds",
        "600",
    ]
    if candidate == "Q-X":
        command += ["--qwen-model", str(root / "asr2")]
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES=str(gpu),
        PYTHONPATH=os.pathsep.join([str(root / "src"), str(root / "scripts")]),
        TOKENIZERS_PARALLELISM="false",
        OMP_NUM_THREADS="2",
        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
    )
    return command, env


def run(root, candidates, max_seconds=14000):
    if not 1 <= len(candidates) <= 2 or len(set(candidates)) != len(candidates):
        raise ValueError("One or two distinct candidates per two-GPU notebook")
    root = Path(root).resolve()
    pins = json.loads((root / "pins.json").read_text())
    # Verify data and source before any CUDA process; no environment/labels bundled.
    expected = json.loads((root / "v22-asr-root.json").read_text())["files_sha256"]
    for name, digest in expected.items():
        path = root / name
        if not path.resolve().is_relative_to(root):
            raise ValueError("Input path escapes bundle")
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != digest:
                raise ValueError(f"Bundle hash mismatch: {name}")
    if "Q-X" in candidates:
        (root / "asr2/model.safetensors").symlink_to(mounted_asr2("/kaggle/input"))
    output = Path("/kaggle/working/asr-screen")
    output.mkdir(exist_ok=True)
    running = []
    deadline = time.monotonic() + max_seconds
    for gpu, candidate in enumerate(candidates):
        command, env = candidate_command(
            root, candidate, pins, gpu, output, max_seconds - 300
        )
        log = (output / f"{candidate}.log").open("w")
        process = subprocess.Popen(
            command,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        running.append((candidate, process, log))
    while any(p.poll() is None for _, p, _ in running):
        if time.monotonic() >= deadline:
            for _, process, _ in running:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
            break
        for candidate, _, _ in running:
            for name in ["smoke.json", "progress.json", "best.json"]:
                path = output / candidate / name
                if path.exists():
                    print(candidate, name, path.read_text(), flush=True)
        time.sleep(30)
    codes = {}
    for candidate, process, log in running:
        codes[candidate] = process.wait()
        log.close()
        print(
            candidate,
            "exit",
            codes[candidate],
            (output / f"{candidate}.log").read_text()[-6000:],
            flush=True,
        )
    (output / "processes.json").write_text(json.dumps(codes, indent=2))
    if any(codes.values()):
        raise RuntimeError(
            "One or more ASR candidates failed; inspect per-candidate log"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--candidate", action="append", required=True)
    parser.add_argument("--max-seconds", type=float, default=14000)
    args = parser.parse_args()
    run(args.root, args.candidate, args.max_seconds)
