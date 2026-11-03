"""Run a frozen BEST package on Kaggle, then release only a valid public file."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    temp = work.parent / "temp" / "lifemate-public-submission"
    temp.mkdir(parents=True, exist_ok=False)
    with tarfile.open(args.archive) as archive:
        archive.extractall(temp, filter="data")
    payload = temp / "payload"
    package, setup, smoke = (
        payload / "package",
        payload / "setup",
        payload / "dev-a-input",
    )
    sys.path[:0] = [str(package / "scripts"), str(package / "src")]
    from cuda_latency import digest, verify_bundle
    from submission_entrypoint import verify_package

    manifest = json.loads((payload / "bundle.json").read_text())
    actual = {
        str(p.relative_to(payload))
        for p in payload.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != payload / "bundle.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Unexpected input bundle contents")
    for name, value in manifest["files_sha256"].items():
        if any(p.endswith("_environment") for p in Path(name).parts):
            continue  # Only the supplied ToolEnv may inspect hidden state.
        if digest(payload / name) != value:
            raise ValueError("Input bundle hash mismatch")
    verify_package(package)
    verify_bundle(smoke, audio=True)
    public = list(args.input_root.rglob("public_test.jsonl"))
    if len(public) != 1 or digest(public[0]) != manifest["public_input_sha256"]:
        raise ValueError("Expected exactly the pinned official public input")
    root = public[0].parent.parent
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES="0",
        TOKENIZERS_PARALLELISM="false",
        PYTHONUNBUFFERED="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join([str(package / "src"), str(package / "scripts")]),
    )
    stage(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "transformers==5.13.0",
            "accelerate==1.12.0",
            "huggingface-hub==1.10.1",
            "flash-linear-attention==0.6.0",
            "fla-core==0.6.0",
        ],
        work / "install.log",
        env,
    )
    stage(
        [
            sys.executable,
            str(setup / "materialize_cuda_package.py"),
            "--package",
            str(package),
            "--cache",
            str(temp / "downloads"),
        ],
        work / "materialize.log",
        env,
    )
    shutil.copy2(package / "package.json", work / "package.json")
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    base = [
        sys.executable,
        str(package / "scripts/kaggle_submission_entrypoint.py"),
        "--package",
        str(package),
        "--cuda-attention",
        "memory-efficient",
    ]
    stage(
        base
        + [
            "--input",
            str(smoke / "data"),
            "--split",
            "train",
            "--dev-a-bundle",
            str(smoke),
            "--dev-a-limit",
            "2",
            "--output",
            str(work / "smoke.jsonl"),
        ],
        work / "smoke.log",
        env,
    )
    summary = json.loads((work / "smoke.summary.json").read_text())
    print(
        json.dumps({"smoke": accept_smoke(summary), "timeouts": summary["timeouts"]}),
        flush=True,
    )
    output = work / "public-run" / "predictions.jsonl"
    stage(
        base
        + ["--input", str(root), "--split", "public_test", "--output", str(output)],
        work / "public.log",
        env,
    )
    public_summary = json.loads(output.with_suffix(".summary.json").read_text())
    if public_summary["execution_errors"] or public_summary["uncertain_tool_calls"]:
        raise ValueError(
            "Preserve failed outcomes; do not release an invalid submission"
        )
    from validate_submission import validate

    validation = validate(output, root, traces=output.with_suffix(".traces.jsonl"))
    if validation["lines"] != manifest["public_samples"]:
        raise ValueError("Public count differs from the pinned input")
    submission = work / "submission.jsonl"
    with submission.open("xb") as handle:
        handle.write(output.read_bytes())
    public_summary.update(
        validation=validation,
        sha256=digest(submission),
        best_id=manifest["best_id"],
        portal_submission_performed=False,
    )
    (work / "submission-summary.json").write_text(
        json.dumps(public_summary, indent=2) + "\n"
    )
    print(
        json.dumps(
            {"submission_ready": True, **validation, "sha256": digest(submission)}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
