"""Build a selected LLM/ASR pair from one config, or dry-run its CPU source image."""

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from v20_g1_evaluate import verify_files
from v22_release_entrypoint import configuration
from v22_release_selected_asr import digest
from v22_release_selected_asr import validate as validate_asr

from lifemate.run_io import atomic_json


def selection(config):
    models = config["models"]
    validate_asr(models["asr"])
    llm = models["llm"]
    count = llm["parameters_conservative"]
    if (
        llm["name"] != "Qwen/Qwen3-4B-Instruct-2507"
        or not 0 < count < 5_000_000_000
        or count + models["asr"]["parameters_conservative"] >= 6_000_000_000
        or not llm.get("revision")
        or not llm.get("licence")
        or llm["release_date"][:10] >= "2026-10-26"
    ):
        raise ValueError("Selected LLM/ASR eligibility or parameter limit failed")
    for model in models.values():
        pins = model["files_sha256"]
        if "config.json" not in pins or not any(
            n.endswith(".safetensors") for n in pins
        ):
            raise ValueError("Require inference configuration and tensor hashes")
        for name, value in pins.items():
            if (
                Path(name).is_absolute()
                or ".." in Path(name).parts
                or not re.fullmatch(r"[0-9a-f]{64}", value)
            ):
                raise ValueError("Invalid model file hash")
    if not re.fullmatch(r"[0-9a-f]{64}", config["checkpoint_spec_sha256"]):
        raise ValueError("Require the selected LLM checkpoint spec hash")
    return {
        "llm_checkpoint": config["llm_checkpoint"],
        "checkpoint_spec_sha256": config["checkpoint_spec_sha256"],
        "models": copy.deepcopy(models),
    }


def prepare(config, repo, output, *, dry_run):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    protected = (repo / "outputs/release/v22-solution1").resolve()
    if output == protected or output.is_relative_to(protected):
        raise ValueError("The sealed Solution1 is immutable")
    if output.exists():
        raise ValueError("Never overwrite an existing build context")
    chosen = selection(config)
    source = (
        repo / config["source_context" if dry_run else "qualified_context"]
    ).resolve()
    if output == source or source.is_relative_to(output):
        raise ValueError("Build output cannot contain its source context")
    release = json.loads((source / "release.json").read_text())
    configuration(release["controller"])
    verify_files(source, release["source_sha256"])
    if not dry_run:
        if release.get("status") != "sealed":
            raise ValueError(
                "Production build requires the existing CUDA qualification and seal"
            )
        if (
            release["models"] != chosen["models"]
            or release["checkpoint_spec_sha256"] != chosen["checkpoint_spec_sha256"]
        ):
            raise ValueError("Qualified model pair differs from the build config")
        for name, model in release["models"].items():
            verify_files(source / "package/models" / name, model["files_sha256"])
        from v22_release_reproduction import verify

        verify(source, release)
    output.mkdir(parents=True)
    context = output / "context"
    if dry_run:
        context.mkdir()
        pins = {
            name: value
            for name, value in release["source_sha256"].items()
            if not name.startswith(("training_code/", "qualification/"))
        }
        for name in pins:
            target = context / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        release.update(
            status="source-only",
            models=chosen["models"],
            source_sha256=pins,
            checkpoint_spec_sha256=chosen["checkpoint_spec_sha256"],
            training_reproduction="pending-frozen-selection",
        )
        release.pop("qualification", None)
        release.pop("qualification_ids_sha256", None)
        shutil.copyfile(
            source / "runtime-requirements.txt", context / "runtime-requirements.txt"
        )
        # Reuse the production layout and dependency installation, omitting only
        # the unselected training/qualification payload and all neural weights.
        dockerfile = (source / "Dockerfile").read_text()
        dockerfile = (
            "\n".join(
                line
                for line in dockerfile.splitlines()
                if not line.startswith(("COPY training_code/", "COPY qualification/"))
            )
            + "\n"
        )
        dockerfile += """RUN PYTHONPATH=/opt/lifemate/package/scripts:/opt/lifemate/package/src python -c "from v22_release_entrypoint import verify_release; from v22_release_asr import BatchedASR; from transformers import WhisperForConditionalGeneration, WhisperProcessor, AutoModelForCausalLM; verify_release('/opt/lifemate', structure_only=True)"
"""
        atomic_json(context / "release.json", release)
        (context / "Dockerfile").write_text(dockerfile)
    else:
        shutil.copytree(source, context)
    atomic_json(output / "selection.json", chosen)
    atomic_json(output / "config.json", config)
    receipt = {
        "status": "CPU_SOURCE_PREPARED" if dry_run else "SEALED_CONTEXT_PREPARED",
        "dry_run": dry_run,
        "weights_included": not dry_run,
        "selection": chosen,
        "release_sha256": digest(context / "release.json"),
        "dockerfile_sha256": digest(context / "Dockerfile"),
        "source_files": len(release["source_sha256"]),
        "archive_created": False,
    }
    atomic_json(output / "prepare.json", receipt)
    return receipt


def build(config, output, *, dry_run):
    output = Path(output).resolve()
    prepared = json.loads((output / "prepare.json").read_text())
    if prepared["dry_run"] != dry_run or prepared["selection"] != selection(config):
        raise ValueError("Prepared selection differs from the build config")
    context = output / "context"
    if prepared["release_sha256"] != digest(context / "release.json") or prepared[
        "dockerfile_sha256"
    ] != digest(context / "Dockerfile"):
        raise ValueError("Prepared build context changed")
    runtime = json.loads(
        subprocess.check_output(
            ["docker", "image", "inspect", config["runtime_image"]], text=True
        )
    )[0]
    if runtime["Architecture"] != "amd64" or runtime["Os"] != "linux":
        raise ValueError("Require the pinned linux/amd64 runtime")
    if runtime["Id"] != config["runtime_image_id"]:
        raise ValueError("Runtime image identity changed")
    tag = config["dry_run_image_tag" if dry_run else "image_tag"]
    if not re.fullmatch(r"lifemate:v22-solution2[-a-z0-9]*", tag):
        raise ValueError("Use a separate Solution2 tag; retain Solution1")
    started = time.monotonic()
    with (output / "build.log").open("x") as log:
        subprocess.run(
            [
                "docker",
                "build",
                "--platform",
                "linux/amd64",
                "--build-arg",
                "RUNTIME_IMAGE=" + config["runtime_image"],
                "--tag",
                tag,
                str(context),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=10800,
        )
    image = json.loads(
        subprocess.check_output(["docker", "image", "inspect", tag], text=True)
    )[0]
    with (output / "verify.log").open("x") as log:
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--entrypoint",
                "python",
                image["Id"],
                "-c",
                "import sys; sys.path[:0]=['/code/package/scripts','/code/package/src']; "
                "from v22_release_entrypoint import verify_release; "
                "verify_release('/code', structure_only=" + str(dry_run) + "); "
                "print('OFFLINE_CPU_VERIFY_PASS')",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=600,
        )
    receipt = {
        "status": "CPU_DRY_RUN_PASS" if dry_run else "SEALED_IMAGE_BUILT",
        "image_id": image["Id"],
        "image_tag": tag,
        "seconds": time.monotonic() - started,
        "selection": prepared["selection"],
        "archive_created": False,
        "weights_included": not dry_run,
        "gpu_parity_performed": False,
        "verification": "offline source/config/dependencies/layout"
        if dry_run
        else "sealed payload hashes",
    }
    atomic_json(output / "build-receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    result = prepare(config, args.repo, args.output, dry_run=args.dry_run)
    if args.build:
        result = build(config, args.output, dry_run=args.dry_run)
    print(json.dumps(result))


if __name__ == "__main__":
    sys.exit(main())
