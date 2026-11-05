"""Freeze BEST into a private Kaggle job; no model inference runs on the Mac."""

import argparse
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from cuda_latency import digest, verify_bundle
from kaggle_preflight import preflight, setup_cell
from kaggle_public_gate import frozen_backend_plan
from kaggle_public_shards import prepare_full_public, prepare_shard
from prepare_kaggle_v5_train import cell
from submission_entrypoint import verify_package


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def select_snapshot(deployment, current_best, requested=None, authorization=None):
    """Keep an explicitly requested measured candidate separate from BEST."""
    selected = current_best if requested is None else requested
    if requested is not None and (
        authorization is None or authorization.get("user_approved") is not True
    ):
        raise ValueError("A separate candidate requires explicit trial authorization")
    if selected != deployment["best_snapshot"]:
        raise ValueError("Selected snapshot changed since the CUDA evaluation")
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--gate-job", type=Path, required=True)
    parser.add_argument(
        "--cuda-handoff", type=Path, default=Path("outputs/handoff/cuda.json")
    )
    parser.add_argument("--shard-index", type=int, choices=(0, 1))
    parser.add_argument("--trial-request", type=Path)
    parser.add_argument("--candidate-snapshot", type=Path)
    parser.add_argument("--retrieval-score", type=Path)
    parser.add_argument("--retrieval-arm")
    parser.add_argument("--external-input", type=Path, action="append", default=[])
    parser.add_argument("--full-public", action="store_true")
    parser.add_argument("--smoke-only", action="store_true")
    args = parser.parse_args()
    if not args.job_id.replace("-", "").isalnum() or len(args.job_id) > 32:
        raise ValueError("Invalid job identifier")
    deployment = json.loads((args.gate_job / "run.json").read_text())
    authorization = None
    if bool(args.retrieval_score) != bool(args.retrieval_arm):
        raise ValueError("Retrieval preparation needs both score and selected arm")
    if args.retrieval_score:
        from retrieval_public_gate import load_retrieval_reference

        if args.trial_request or args.candidate_snapshot:
            raise ValueError("Retrieval public preparation requires a retained BEST")
        gate_run, report = load_retrieval_reference(
            args.gate_job, args.retrieval_score, args.retrieval_arm
        )
        reports = [report]
    elif args.trial_request:
        request = json.loads(args.trial_request.read_text())
        authorization = request["trial_authorization"]
        if authorization.get("job_id") != args.job_id:
            raise ValueError("Trial authorization belongs to a different job")
        reports = [json.loads(Path(authorization["reference_report"]).read_text())]
    else:
        handoff = json.loads(args.cuda_handoff.read_text())
        reports = [r for r in handoff["runs"] if r["id"] == deployment["id"]]
    if args.full_public:
        if authorization is None or args.shard_index is not None:
            raise ValueError("Full public requires an authorized single-job trial")
    elif args.shard_index is None:
        raise ValueError("Select a shard or the full authorized public trial")
    if len(reports) != 1:
        raise ValueError("Require one scored gate in the CUDA handoff")
    report = reports[0]
    if args.retrieval_score:
        from retrieval_public_gate import select_retrieval_snapshot

        best = select_retrieval_snapshot(
            deployment, json.loads(Path("outputs/BEST.json").read_text()), report
        )
    else:
        gate_run = json.loads((args.gate_job / "results/b1-fla.run.json").read_text())
        best = select_snapshot(
            deployment,
            json.loads(Path("outputs/BEST.json").read_text()),
            json.loads(args.candidate_snapshot.read_text())
            if args.candidate_snapshot
            else None,
            authorization,
        )
    frozen = args.gate_job / "payload/package"
    external = deployment.get("external_weights", {})
    template = json.loads((frozen / "package.json").read_text())
    merged_main = template.get("merged_checkpoints", {}).get("model")
    kernel_sources = []
    if external or merged_main:
        metadata = json.loads(
            (args.gate_job / "kernel/kernel-metadata.json").read_text()
        )
        kernel_sources = metadata["kernel_sources"]
        if (
            not metadata.get("is_private")
            or not kernel_sources
            or not args.external_input
        ):
            raise ValueError(
                "Private model sources and external preflight inputs are required"
            )
    backend = frozen_backend_plan(
        args.gate_job / "kernel/notebook.ipynb",
        deployment,
        gate_run,
        report,
        frozen,
        trial_authorization=authorization,
    )
    if not json.loads((frozen / "package.json").read_text()).get(
        "requires_model_download"
    ):
        raise ValueError("Require the frozen weights-free gate template")
    output = Path("outputs/kaggle") / args.job_id
    output.mkdir(parents=True, exist_ok=False)
    payload = output / "payload"
    payload.mkdir()
    for name in ("package", "dev-a-input", "setup"):
        shutil.copytree(
            args.gate_job / "payload" / name,
            payload / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    verify_bundle(payload / "dev-a-input", audio=True)
    if not external:
        verify_package(payload / "package")
    selection = (
        prepare_full_public(args.root, payload / "public-input")
        if args.full_public
        else prepare_shard(args.root, payload / "public-input", args.shard_index)
    )
    if selection["samples"] != (634 if args.full_public else 317):
        raise ValueError("Expected the complete public input or one exact half")
    setup_scripts = [
        "kaggle_submission_job.py",
        "kaggle_public_gate.py",
        "kaggle_public_shards.py",
    ]
    if args.retrieval_score:
        setup_scripts.append("retrieval_public_gate.py")
    for name in setup_scripts:
        shutil.copy2(Path("scripts") / name, payload / "setup" / name)
    write_json(payload / "gate-run.json", gate_run)
    write_json(payload / "gate-report.json", report)
    write_json(
        payload / "public-plan.json",
        {
            "job_id": args.job_id,
            "best_id": best["id"],
            "candidate_snapshot": best,
            "promotes_best": False,
            "trial_authorization": authorization,
            "quality_gate_passed": report["gate"]["passed"],
            "backend": backend,
            "selection": selection,
            "smoke_only": args.smoke_only,
            "smoke_samples": 5,
        },
    )
    write_json(
        payload / "kaggle-manifest.json",
        {
            "kind": "public-trial-v7" if authorization else "gated-public-audio-v7",
            "best_id": best["id"],
            "files_sha256": {
                **{
                    str(p.relative_to(payload)): digest(p)
                    for p in sorted(payload.rglob("*"))
                    if p.is_file()
                },
                **{name: spec["sha256"] for name, spec in external.items()},
            },
        },
    )
    dataset = output / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    dataset_id = args.owner + "/lifemate-" + args.job_id
    write_json(
        dataset / "dataset-metadata.json",
        {
            "id": dataset_id,
            "title": "[Dataset]ZAIC26_" + args.job_id,
            "licenses": [{"name": "other"}],
            "description": "Private inputs, audio, opaque environments and immutable gated source. No labels or final states.",
        },
    )
    kernel = output / "kernel"
    kernel.mkdir()
    setup = setup_cell(
        "audio",
        args.job_id,
        """
import os, subprocess
plan = json.loads((BUNDLE / "public-plan.json").read_text())
assert plan["smoke_samples"] == 5
assert plan["selection"]["samples"] == (634 if plan["selection"]["count"] == 1 else 317)
assert plan["selection"]["count"] in (1, 2)
assert plan["selection"]["count"] != 1 or plan.get("trial_authorization")
""",
    )
    setup_source = "".join(setup["source"])
    if external:
        setup_source = setup_source.replace(
            "prepare_input(INPUT, TEMP, 'audio')",
            f"prepare_input(INPUT, TEMP, 'audio', {external!r})",
        )
    if merged_main:
        setup_source += f"""
from stage_kaggle_llm import locate_export
LLM_EXPORT = locate_export(INPUT, prepared["manifest"]["merged_checkpoints"]["model"])
assert sha256_file(LLM_EXPORT / "download-manifest.json") == {merged_main["download_manifest_sha256"]!r}
"""
    setup["source"] = setup_source.splitlines(keepends=True)
    execute = cell("""
env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", PYTHONUNBUFFERED="1",
           PYTHONDONTWRITEBYTECODE="1", TOKENIZERS_PARALLELISM="false",
           PYTHONPATH=os.pathsep.join([str(BUNDLE / "package/src"), str(BUNDLE / "package/scripts")]))
subprocess.run([sys.executable, str(BUNDLE / "setup/kaggle_submission_job.py"),
                "--payload", str(BUNDLE), "--work", str(WORK),
                "--input-root", str(INPUT)], env=env, check=True)
""")
    write_json(
        kernel / "notebook.ipynb",
        {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                }
            },
            "cells": [setup, execute],
        },
    )
    preflight_result = preflight(
        kernel / "notebook.ipynb", dataset, args.external_input
    )
    write_json(
        kernel / "kernel-metadata.json",
        {
            "id": args.owner + "/notebook-zaic26-" + args.job_id,
            "title": "[Notebook]ZAIC26_" + args.job_id,
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [dataset_id],
            "kernel_sources": kernel_sources,
            "competition_sources": [],
        },
    )
    write_json(
        output / "run.json",
        {
            "id": args.job_id,
            "status": "prepared",
            "platform": "kaggle",
            "gpu": report["runtime"].get("gpu_name"),
            "dtype": report["runtime"].get("dtype"),
            "trial_authorization": authorization,
            "quality_gate_passed": report["gate"]["passed"],
            "best_id": best["id"],
            "candidate_snapshot": best,
            "promotes_best": False,
            "source_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "gate_id": deployment["id"],
            "gate_run_fingerprint": report["gate_run_fingerprint"],
            "backend": backend,
            "selection": selection,
            "smoke_only": args.smoke_only,
            "notebook_sha256": digest(kernel / "notebook.ipynb"),
            "archive_sha256": digest(dataset / "bundle.tar.gz"),
            "preflight_layouts": len(preflight_result["layouts"]),
            "public_inference_on_mac": False,
            "portal_submission_performed": False,
        },
    )
    print(
        json.dumps(
            {
                "output": str(output),
                "best": best["id"],
                "prepared": True,
                "preflight_layouts": len(preflight_result["layouts"]),
            }
        )
    )


if __name__ == "__main__":
    main()
