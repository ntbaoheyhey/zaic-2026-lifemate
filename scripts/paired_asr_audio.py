"""G1: two independently loaded ASR arms, frozen Main200/E5 and dev-A152."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from cuda_latency import digest, verify_bundle
from gipformer_package import worker_settings
from paired_main_audio import check_summary
from submission_entrypoint import verify_package

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

ARMS = {"asr2": 782_426_112, "gipformer": 69_651_511}
LLM_PARAMETERS = 4_539_265_536
CONTROL_BUNDLE_SHA256 = (
    "09ec9d052eff7d9358811500180aa4f9365ed70d46210e0efdcd6f34924e0d61"
)
CONTROL_SELECTION_SHA256 = (
    "0ae3196e44b5b933ec24f8228ecdcd0f227947bda2d9ea615906a308c97a387c"
)


def check_native_abi(package, spec, native, output, *, run=subprocess.run):
    settings = worker_settings(spec, native["python"], native["icefall"])
    python = settings["gipformer_python"]
    report = output / "native-abi.json"
    with (output / "native-abi.log").open("x") as log:
        run(
            [
                python,
                "-u",
                str(package / "scripts/gipformer_abi_check.py"),
                "--expected-python",
                python,
                "--icefall",
                settings["gipformer_icefall"],
                "--output",
                str(report),
            ],
            env={
                **os.environ,
                "PYTHONPATH": str(package / "src"),
                "CUDA_VISIBLE_DEVICES": "0",
                "OMP_NUM_THREADS": "2",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
            },
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=120,
        )
    result = json.loads(report.read_text())
    if (
        result.get("passed") is not True
        or result.get("model_weights_loaded") is not False
    ):
        raise RuntimeError("Native ABI preflight did not pass")
    return result


def check_pair(control, candidate):
    if (
        control.get("asr_backend", "qwen") != "qwen"
        or candidate.get("asr_backend") != "gipformer"
    ):
        raise ValueError("Expected ASR2 control and native Gipformer candidate")
    for key in ("config", "fewshot", "model", "model_key", "model_directory"):
        if control[key] != candidate[key]:
            raise ValueError("ASR comparison changed shared inference configuration")
    if (
        control["merged_checkpoints"]["model"]
        != candidate["merged_checkpoints"]["model"]
    ):
        raise ValueError("ASR comparison changed the selected Main200 export")
    if control["config"]["fewshot_token_budget"] != 2048 or control["config"].get(
        "soft_deadline_seconds", 0
    ):
        raise ValueError("G1 requires E5=2048 and no soft deadline")

    def common_files(package):
        prefix = package["asr_directory"] + "/"
        return {
            k: v for k, v in package["files_sha256"].items() if not k.startswith(prefix)
        }

    if common_files(control) != common_files(candidate):
        raise ValueError("Only native ASR artifact files may differ between arms")


def check_stage(path, samples, arm, runtime, ids, package):
    summary = json.loads(path.with_suffix(".summary.json").read_text())
    check_summary(summary, samples, runtime)
    predictions = read_jsonl(path)
    traces = read_jsonl(path.with_suffix(".traces.jsonl"))
    run = json.loads(path.with_suffix(".run.json").read_text())
    if [r["id"] for r in predictions] != ids or [r["id"] for r in traces] != ids:
        raise ValueError("ASR arm omitted, reordered or duplicated a frozen input")
    if summary["observed_parameter_pairs"] != [[LLM_PARAMETERS, ARMS[arm]]]:
        raise ValueError("Observed inference parameters differ from the actual arm")
    if (
        run["models"]["asr"]["tensor_elements_conservative"] != ARMS[arm]
        or run["models"]["llm"]["tensor_elements_conservative"] != LLM_PARAMETERS
        or run["config"]["package_sha256"] != digest(package / "package.json")
        or run["manifest_sha256"] != CONTROL_BUNDLE_SHA256
        or (samples == 152 and run["selection_sha256"] != CONTROL_SELECTION_SHA256)
    ):
        raise ValueError("Stage provenance differs from the frozen ASR arm")
    if arm == "gipformer" and run["models"]["asr"].get("backend") != "gipformer":
        raise ValueError("Candidate was incorrectly attributed to the Qwen checkpoint")
    return {
        "arm": arm,
        "samples": samples,
        "timeouts": summary["timeouts"],
        "execution_errors": summary["execution_errors"],
        "p95_seconds": summary["p95_seconds"],
        "package_sha256": digest(package / "package.json"),
        "artifacts_sha256": {
            p.name: digest(p)
            for p in (
                path,
                path.with_suffix(".traces.jsonl"),
                path.with_suffix(".run.json"),
                path.with_suffix(".summary.json"),
            )
        },
    }


def run_pair(
    packages, bundle, output, runtime, indices, native, mode, *, run=subprocess.run
):
    if mode not in {"preflight", "full"}:
        raise ValueError("MODE must be preflight or full")
    if (
        len(indices) != 4
        or indices != sorted(set(indices))
        or not 0 <= indices[0] <= indices[-1] < 152
    ):
        raise ValueError("Require exactly four preregistered preflight indices")
    specs = {arm: verify_package(packages[arm]) for arm in ARMS}
    check_pair(*(specs[arm] for arm in ARMS))
    verify_bundle(bundle, audio=True)
    if digest(bundle / "bundle.json") != CONTROL_BUNDLE_SHA256:
        raise ValueError("Frozen dev-A bundle changed")
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    output.mkdir(parents=True, exist_ok=False)
    # Use the same effective interpreter as submission_entrypoint, before either
    # model stage spends time loading the LLM or ASR weights.
    check_native_abi(packages["gipformer"], specs["gipformer"], native, output, run=run)
    stages = []
    for phase in ("preflight4",) if mode == "preflight" else ("preflight4", "audio152"):
        ids = (
            [rows[i]["id"] for i in indices]
            if phase == "preflight4"
            else [r["id"] for r in rows]
        )
        for arm in ARMS:
            package = packages[arm]
            path = output / f"{phase}-{arm}.jsonl"
            command = [
                sys.executable,
                str(package / "scripts/cuda_exact_cache.py"),
                "--package",
                str(package),
                "--input",
                str(bundle / "data"),
                "--split",
                "train",
                "--dev-a-bundle",
                str(bundle),
                "--output",
                str(path),
                "--cuda-attention",
                "memory-efficient",
                "--cuda-dtype",
                "float16",
            ]
            if phase == "preflight4":
                command += ["--dev-a-indices", *map(str, indices)]
            if arm == "gipformer":
                command += [
                    "--gipformer-python",
                    native["python"],
                    "--gipformer-icefall",
                    native["icefall"],
                ]
            environment = {
                **os.environ,
                "PYTHONPATH": os.pathsep.join(
                    [str(package / "src"), str(package / "scripts")]
                ),
                "CUDA_VISIBLE_DEVICES": "0",
                "TOKENIZERS_PARALLELISM": "false",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
            }
            with path.with_suffix(".log").open("x") as log:
                # A fresh interpreter/worker per stage also releases both CUDA contexts.
                run(
                    command,
                    env=environment,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                    timeout=1800 if phase == "preflight4" else 5400,
                )
            result = check_stage(path, len(ids), arm, runtime, ids, package)
            stages.append({"phase": phase, **result})
            atomic_json(
                output / "progress.json",
                {"mode": mode, "stages": stages, "runtime": runtime},
            )
            print(
                json.dumps(
                    {k: v for k, v in stages[-1].items() if k != "artifacts_sha256"}
                ),
                flush=True,
            )
    return stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "asr2-package",
        "gipformer-package",
        "bundle",
        "output",
        "plan",
        "native",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("preflight", "full"), required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    run_pair(
        {"asr2": args.asr2_package, "gipformer": args.gipformer_package},
        args.bundle,
        args.output,
        plan["runtime_reference"],
        plan["preflight_indices"],
        json.loads(args.native.read_text()),
        args.mode,
    )


if __name__ == "__main__":
    main()
