"""Continue one approved Whisper arm from the immutable screen checkpoint."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    assert plan["authorization"] == "USER-APPROVED v22.3-B"
    assert plan["candidate"] in {"W-PM", "W-PL"} and plan["training"]
    assert plan["resume_mode"] == "legacy-best-weights-fresh-optimizer"
    assert plan["user_delegated_resume_decision"] is True
    started = time.monotonic()
    deadline = started + min(plan["hard_wall_seconds"], plan["stop_unix"] - time.time()) - 180
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        target = (stage / name).resolve()
        data = base64.b64decode(encoded, validate=True)
        assert target.is_relative_to(stage) and hashlib.sha256(data).hexdigest() == plan["pins"][name]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v22_asr_pair import digest, locate_candidate

    source = locate_candidate("/kaggle/input", plan["selected"])
    manifests = [p for p in Path("/kaggle/input").rglob("manifest.json")
                 if digest(p) == plan["manifest_sha256"]]
    assert len(manifests) == 1
    data = manifests[0].parent
    identity = json.loads((source.parent / "best.json").read_text())
    assert identity["revision"] == plan["selected"]["revision"]
    work = Path("/kaggle/working")
    with (work / "install.log").open("x") as log:
        for command in ([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"],
                        [sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                         *[key + "==" + value for key, value in plan["packages"].items()]]):
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True,
                           timeout=min(900, max(1, deadline - time.monotonic())))
    command = [sys.executable, "-u", str(stage / "scripts/v22_asr_train.py"),
               "--data", str(data), "--output", str(work / "asr-screen" / plan["candidate"]),
               "--candidate", plan["candidate"], "--revision", identity["revision"],
               "--epochs", str(plan["target_epoch"]), "--lr-multiplier", str(plan["lr_multiplier"]),
               "--resume-checkpoint", str(source), "--allow-weights-only", "--save-resume",
               "--max-seconds", str(max(1, deadline - time.monotonic() - 120))]
    environment = dict(os.environ, CUDA_VISIBLE_DEVICES="0", HF_HUB_OFFLINE="1",
                       TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                       PYTHONPATH=os.pathsep.join([str(stage / "scripts"), str(stage / "src")]),
                       PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", OMP_NUM_THREADS="2")
    provenance = {key: value for key, value in plan.items() if key not in {"files", "pins"}}
    provenance["source_checkpoint_sha256"] = {p.name: digest(p) for p in source.iterdir() if p.is_file()}
    (work / "continuation-provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    with (work / "training.log").open("x") as log:
        process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Overnight continuation deadline")
                for name in ("progress.json", "best.json", "complete.json"):
                    path = work / "asr-screen" / plan["candidate"] / name
                    if path.exists():
                        print(plan["candidate"], name, path.read_text(), flush=True)
                time.sleep(30)
            if process.returncode:
                print((work / "training.log").read_text()[-8000:], flush=True)
                raise RuntimeError("Continuation failed; preserve logs and checkpoints")
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


if __name__ == "__main__":
    main()
