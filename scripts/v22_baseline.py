"""Prepare the retained C2 baseline with two independent 50-second panels."""

import argparse
import base64
import json
import tempfile
from pathlib import Path

from v20_g1_evaluate import evaluation_rows
from v22_jobs import digest, seal
from v208_g1_eval_worker import stage_files


def prepare(parent_plan, code, output):
    code, output = Path(code), Path(output)
    plan = json.loads(Path(parent_plan).read_text())
    plan.update(
        job=output.name,
        authorization="USER-APPROVED v22-A",
        panels={"A152": 152, "H150": 150},
        hard_wall_seconds=7200,
        watchdog_seconds=50,
        audio_only=False,
    )
    for name in list(plan["files"]):
        if name.startswith(("scripts/", "src/")):
            content = (code / name).read_bytes()
            plan["files"][name] = base64.b64encode(content).decode()
            plan["pins"][name] = digest(content)
    for name, value in plan["files"].items():
        if name.endswith(".py"):
            compile(base64.b64decode(value), name, "exec")
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        stage_files(plan, stage)
        spec = json.loads((stage / "spec.json").read_text())
        counts = {
            mode: len(evaluation_rows(stage / "g1-evaluation", mode, spec)[0])
            for mode in ("audio", "gold")
        }
    report = seal(plan, (code / "scripts/v22_baseline_worker.py").read_bytes(), output)
    (output / "cpu-preflight.json").write_text(
        json.dumps({"passed": True, "panels": counts, **report}, indent=2) + "\n"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent-plan", "code", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.parent_plan, args.code, args.output)))


if __name__ == "__main__":
    main()
