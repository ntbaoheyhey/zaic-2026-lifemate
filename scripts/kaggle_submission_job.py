"""Run a frozen BEST package on Kaggle, then release only a valid public file."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def accept_smoke(summary, expected=2):
    if (
        summary["samples"] != expected
        or summary["execution_errors"]
        or summary["uncertain_tool_calls"]
        or summary["validation"]["unknown_state_hashes"]
    ):
        raise ValueError("Operational smoke failed; public inference is blocked")
    return "PASS_WITH_TIMEOUT_WARNINGS" if summary["timeouts"] else "PASS"


def stage(command, log, env):
    print(json.dumps({"stage": log.name, "status": "started"}), flush=True)
    with log.open("x") as handle:
        result = subprocess.run(
            command, env=env, stdout=handle, stderr=subprocess.STDOUT, check=False
        )
    if result.returncode:
        # Model/sample exceptions stay in private artifacts; no raw trace output.
        raise RuntimeError(f"Stage {log.name} failed with exit {result.returncode}")
    print(json.dumps({"stage": log.name, "status": "complete"}), flush=True)


def inference_command(package, backend):
    command = [
        sys.executable,
        str(Path(package) / backend["entrypoint"]),
        "--package",
        str(package),
        "--cuda-attention",
        backend["cuda_attention"],
    ]
    precision = backend.get("cuda_dtype")
    if precision is not None:
        if precision not in {"auto", "float16", "bfloat16"}:
            raise ValueError("Unsupported frozen CUDA dtype")
        command += ["--cuda-dtype", precision]
    if backend["entrypoint"] == "scripts/retrieval_submission_entrypoint.py":
        from retrieval_submission_entrypoint import selected_policy

        arm = backend.get("retrieval_arm")
        selected_policy(package, arm)
        command += ["--retrieval-arm", arm]
    elif "retrieval_arm" in backend:
        raise ValueError("Retrieval policy requires its measured entrypoint")
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, default=Path("/kaggle/input"))
    args = parser.parse_args()
    payload, work = args.payload.resolve(), args.work.resolve()
    package, setup, smoke = (
        payload / "package",
        payload / "setup",
        payload / "dev-a-input",
    )
    sys.path[:0] = [str(setup), str(package / "scripts"), str(package / "src")]
    from cuda_latency import digest, verify_bundle
    from kaggle_public_gate import validate_public_smoke
    from kaggle_public_shards import require_public_reference
    from submission_entrypoint import verify_package

    manifest = json.loads((payload / "kaggle-manifest.json").read_text())
    actual = {
        str(p.relative_to(payload))
        for p in payload.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and p != payload / "kaggle-manifest.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Unexpected input bundle contents")
    for name, value in manifest["files_sha256"].items():
        target = (payload / name).resolve()
        if not target.is_relative_to(payload):
            raise ValueError("Input bundle path escapes payload")
        if any(p.endswith("_environment") for p in Path(name).parts):
            continue
        if digest(target) != value:
            raise ValueError("Input bundle hash mismatch")
    verify_package(package)
    verify_bundle(smoke, audio=True)
    plan = json.loads((payload / "public-plan.json").read_text())
    gate_run = json.loads((payload / "gate-run.json").read_text())
    gate_report = json.loads((payload / "gate-report.json").read_text())
    authorization = plan.get("trial_authorization")
    if authorization is not None and authorization.get("job_id") != plan.get("job_id"):
        raise ValueError("Trial authorization belongs to a different job")
    require_public_reference(gate_run, gate_report, authorization)
    retrieval = gate_report["gate"].get("policy") == "kaggle-retrieval-v11"
    if retrieval:
        from retrieval_public_gate import (
            require_retrieval_backend,
            require_retrieval_traces,
        )

        from lifemate.data import read_jsonl

        require_retrieval_backend(plan["backend"], gate_report)
    if plan["backend"]["gate_run_fingerprint"] != gate_report["gate_run_fingerprint"]:
        raise ValueError("Public backend differs from the passed gate")
    root = payload / "public-input"
    if (
        digest(root / "public_test/public_test.jsonl")
        != plan["selection"]["dataset_sha256"]
    ):
        raise ValueError("Public shard differs from the pinned input")
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES="0",
        TOKENIZERS_PARALLELISM="false",
        PYTHONUNBUFFERED="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join([str(package / "src"), str(package / "scripts")]),
    )
    device = gate_run["config"]["device"]
    import torch

    if (
        not torch.cuda.is_available()
        or torch.cuda.device_count() != 1
        or torch.cuda.get_device_name(0) != device["gpu_name"]
        or torch.__version__ != device["torch_version"]
        or torch.version.cuda != device["cuda_version"]
        or sys.version.split()[0] != device["python_version"]
    ):
        raise ValueError("Kaggle GPU/Python/Torch differs from the passed gate")
    requirements = [
        f"{name}=={version}" for name, version in device["packages"].items()
    ]
    requirements += ["huggingface-hub==1.10.1", *plan["backend"]["requirements"]]
    stage(
        [sys.executable, "-m", "pip", "uninstall", "-y", "causal-conv1d"],
        work / "remove-causal.log",
        env,
    )
    stage(
        [sys.executable, "-m", "pip", "install", "--only-binary=:all:", *requirements],
        work / "install.log",
        env,
    )
    template = json.loads((package / "package.json").read_text())
    if "model" in template.get("merged_checkpoints", {}):
        stage(
            [
                sys.executable,
                str(package / "scripts/stage_kaggle_llm.py"),
                "--package",
                str(package),
                "--input-root",
                str(args.input_root),
            ],
            work / "main-staging.log",
            env,
        )
    stage(
        [
            sys.executable,
            str(setup / "materialize_cuda_package.py"),
            "--package",
            str(package),
            "--cache",
            str(payload.parent / "downloads"),
        ],
        work / "materialize.log",
        env,
    )
    if digest(package / "package.json") != gate_run["config"]["package_sha256"]:
        raise ValueError("Materialized public package differs from the gate")
    shutil.copy2(package / "package.json", work / "package.json")
    shutil.copy2(payload / "public-plan.json", work / "public-plan.json")
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    base = inference_command(package, plan["backend"])
    stage(
        base
        + [
            "--input",
            str(smoke / "data"),
            "--dev-a-bundle",
            str(smoke),
            "--dev-a-limit",
            "5",
            "--output",
            str(work / "smoke.jsonl"),
        ],
        work / "smoke.log",
        env,
    )
    summary = json.loads((work / "smoke.summary.json").read_text())
    run = json.loads((work / "smoke.run.json").read_text())
    outcome = validate_public_smoke(
        summary, run, gate_run, gate_report, trial_authorization=authorization
    )
    if retrieval:
        require_retrieval_traces(
            read_jsonl(work / "smoke.traces.jsonl"), gate_report, 5
        )
    print(json.dumps({"smoke": outcome, "timeouts": summary["timeouts"]}), flush=True)
    if plan["smoke_only"]:
        return
    output = work / "predictions.jsonl"
    stage(
        base
        + ["--input", str(root), "--split", "public_test", "--output", str(output)],
        work / "public.log",
        env,
    )
    public_summary = json.loads(output.with_suffix(".summary.json").read_text())
    if retrieval:
        require_retrieval_traces(
            read_jsonl(output.with_suffix(".traces.jsonl")),
            gate_report,
            plan["selection"]["samples"],
        )
    if (
        public_summary["samples"] != plan["selection"]["samples"]
        or public_summary["execution_errors"]
        or public_summary["uncertain_tool_calls"]
        or public_summary["validation"]["unknown_state_hashes"]
    ):
        raise ValueError("Preserve failed outcomes; do not release an invalid shard")
    print(
        json.dumps(
            {
                "shard_complete": True,
                "samples": public_summary["samples"],
                "timeouts": public_summary["timeouts"],
                "platform": "kaggle",
                "gpu": device["gpu_name"],
                "ungated_trial": authorization is not None,
                "quality_gate_passed": gate_report["gate"]["passed"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
