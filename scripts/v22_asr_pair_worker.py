"""Bootstrap the sealed B3 worker before importing its pinned project modules."""

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    plan = json.loads(args.plan.read_text())
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        content = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(content).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Sealed B3 input changed")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    with Path("/kaggle/working/install.log").open("x") as log:
        for command in (
            [
                sys.executable,
                "-m",
                "pip",
                "uninstall",
                "-y",
                "torchao",
                "causal-conv1d",
            ],
            [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
            + [key + "==" + value for key, value in plan["packages"].items()],
        ):
            subprocess.run(
                command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900
            )
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v22_asr_pair import run

    run(plan, stage, started)


if __name__ == "__main__":
    main()
