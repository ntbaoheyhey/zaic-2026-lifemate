"""Set up the private, bounded G2 teacher for v22 rationalisation."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def run(plan):
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    output = Path("/kaggle/working")
    for name, value in plan["files"].items():
        content = base64.b64decode(value, validate=True)
        path = (stage / name).resolve()
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(content).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Teacher input changed or escaped staging")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    with (output / "install.log").open("x") as log:
        for command in [
            [sys.executable, "-m", "pip", "uninstall", "-y", "torchao"],
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "vllm==" + plan["model"]["vllm_version"],
            ],
        ]:
            subprocess.run(
                command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900
            )
    from huggingface_hub import snapshot_download

    model = stage / "model"
    snapshot_download(
        plan["model"]["repo_id"],
        revision=plan["model"]["revision"],
        local_dir=model,
        allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt"],
    )
    (output / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "model": plan["model"],
                "pins": plan["pins"],
                "final_all_data": True,
                "training_test_rows": 0,
                "final_states_uploaded": False,
            },
            indent=2,
        )
        + "\n"
    )
    env = dict(
        os.environ,
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PYTHONPATH=str(stage / "scripts"),
        VLLM_WORKER_MULTIPROC_METHOD="spawn",
    )
    with (output / "teacher.log").open("x") as log:
        subprocess.run(
            [
                sys.executable,
                str(stage / "scripts/v22_rationale.py"),
                "--sources",
                str(stage / "bundle/sources.jsonl"),
                "--config",
                str(stage / "bundle/teacher.json"),
                "--model",
                str(model),
                "--output",
                str(output / "teacher"),
                "--seconds",
                str(max(1, deadline - time.monotonic() - 120)),
            ],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=max(1, deadline - time.monotonic()),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    run(json.loads(args.plan.read_text()))
