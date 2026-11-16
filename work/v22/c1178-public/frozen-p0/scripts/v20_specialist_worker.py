"""Stage a pinned specialist and run two bounded, offline H50 shards."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(plan, stage):
    if set(plan["files"]) != set(plan["pins"]):
        raise ValueError("Input pin inventory differs")
    for name, encoded in plan["files"].items():
        content = base64.b64decode(encoded)
        target = (stage / name).resolve()
        if not target.is_relative_to(stage.resolve()):
            raise ValueError("Input path escapes staging")
        if hashlib.sha256(content).hexdigest() != plan["pins"][name]:
            raise ValueError("Input changed")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if not 0 < plan["hard_wall_seconds"] <= 2700:
        raise ValueError("Probe exceeds its registered total cap")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    work = Path("/kaggle/working")
    unpack(plan, stage)
    with (work / "install.log").open("x") as log:
        for command, limit in (
            (
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "uninstall",
                    "-y",
                    "torchao",
                    "causal-conv1d",
                ],
                120,
            ),
            (
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--only-binary=:all:",
                    *[k + "==" + v for k, v in plan["packages"].items()],
                ],
                900,
            ),
        ):
            subprocess.run(
                command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=limit
            )
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer

    base = stage / "base"
    snapshot_download(
        plan["model"]["base_model"],
        revision=plan["model"]["base_revision"],
        local_dir=base,
        allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt"],
    )
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("Native template differs from CPU preparation")
    for name, expected in plan["tokenizer_pins"].items():
        if hashlib.sha256((base / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Specialist tokenizer/config changed")
    receipt = {
        "job": plan["job"],
        "model": plan["model"],
        "file_pins": plan["pins"],
        "plan_sha256": hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        "base_pins": {p.name: sha(p) for p in base.iterdir() if p.is_file()},
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "training": False,
        "extra_thinking_prefix": False,
        "empty_think_suffix": bool(plan.get("suppress_reasoning")),
        "use_cache": True,
    }
    (work / "input-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    processes, logs = [], []
    try:
        if deadline - time.monotonic() < 120:
            raise RuntimeError("Setup consumed the bounded probe budget")
        for shard in (0, 1):
            log = (work / f"shard-{shard}.log").open("x")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        str(stage / "scripts/v20_specialist_probe.py"),
                        "--bundle",
                        str(stage / "bundle"),
                        "--base",
                        str(base),
                        "--output",
                        str(work / f"shard-{shard}"),
                        "--shard",
                        str(shard),
                        *(
                            [
                                "--suppress-reasoning",
                                "--template-sha256",
                                plan["template_sha256"],
                            ]
                            if plan.get("suppress_reasoning")
                            else []
                        ),
                    ],
                    env=dict(env, CUDA_VISIBLE_DEVICES=str(shard)),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
        exits = [p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes]
        if any(exits):
            raise RuntimeError(
                "Specialist evaluation failed; retain every completed measurement"
            )
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
