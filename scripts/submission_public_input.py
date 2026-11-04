"""CPU validation for the public-only S notebook; no model or ToolEnv is loaded."""

import json
import shutil
import sys
import tarfile
from pathlib import Path

from kaggle_inputs import restore_external_weights, verify_files


def prepare_public_input(input_root, temporary, external):
    temporary.mkdir(parents=True, exist_ok=False)
    archives = list(input_root.rglob("sub-main-bundle.tar.gz"))
    candidates = [p.parent for p in input_root.rglob("public-plan.json")]
    if len(archives) + len(candidates) != 1:
        raise ValueError("Require exactly one S public bundle")
    if archives:
        unpacked = temporary / "unpacked"
        with tarfile.open(archives[0]) as archive:
            archive.extractall(unpacked, filter="data")
        candidates = [p.parent for p in unpacked.rglob("public-plan.json")]
    if len(candidates) != 1:
        raise ValueError("Ambiguous public bundle")
    bundle = temporary / "payload"
    shutil.copytree(candidates[0], bundle)
    restore_external_weights(bundle, input_root, external)
    verify_files(bundle, "kaggle-manifest.json")
    package = bundle / "package"
    sys.path[:0] = [str(package / "scripts"), str(package / "src")]
    from stage_kaggle_llm import locate_export
    from submission_entrypoint import runtime_config, verify_package

    manifest = verify_package(package)
    spec = manifest["merged_checkpoints"]["model"]
    source = locate_export(input_root, spec)
    from kaggle_inputs import sha256_file

    if (
        sha256_file(source / "download-manifest.json")
        != spec["download_manifest_sha256"]
    ):
        raise ValueError("Main export manifest changed")
    return {
        "bundle": bundle,
        "package": package,
        "setup": bundle / "setup",
        "manifest": manifest,
        "config": runtime_config(manifest["config"]),
    }


def structural_check(package, root):
    """Check two public rows, controller, and available template bytes only."""
    from kaggle_inputs import sha256_file
    from submission_entrypoint import input_layout, runtime_config

    from lifemate.asr import audio_path, audio_references
    from lifemate.data import read_jsonl

    package, root = Path(package), Path(root)
    meta = json.loads((package / "package.json").read_text())
    runtime_config(meta["config"])
    absent = []
    for name, expected in meta["files_sha256"].items():
        path = package / name
        if not path.exists():
            absent.append(name)
        elif sha256_file(path) != expected:
            raise ValueError("Template hash mismatch")
    actual = {
        str(p.relative_to(package))
        for p in package.rglob("*")
        if p.is_file() and p.name != "package.json" and "__pycache__" not in p.parts
    }
    if actual | set(absent) != set(meta["files_sha256"]):
        raise ValueError("Unlisted template files")
    expected_absent = [meta["asr_directory"] + "/model.safetensors"]
    if absent != expected_absent:
        raise ValueError("Unexpected missing template files")
    layout = input_layout(root, "public_test")
    rows = read_jsonl(layout["input"])[:2]
    if len(rows) != 2 or len({r["id"] for r in rows}) != 2:
        raise ValueError("CPU smoke needs two distinct rows")
    audio_count = 0
    for row in rows:
        if {"label", "final_state", "audio_text"} & row.keys():
            raise ValueError("Public input contains supervision")
        for turn in row.get("history", []):
            if {"label", "final_state"} & turn.keys() or (
                turn.get("role") == "user" and {"text", "audio_text"} & turn.keys()
            ):
                raise ValueError("Public history contains supervision")
        for ref in audio_references(row):
            audio_path(root, "public_test", ref)
            audio_count += 1
    return {
        "status": "PASS",
        "samples": 2,
        "audio_references": audio_count,
        "model_loaded": False,
        "toolenv_created": False,
        "predictions_written": False,
    }


if __name__ == "__main__":
    import argparse
    import importlib.metadata

    p = argparse.ArgumentParser()
    p.add_argument("--package", required=True, type=Path)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--requirements", required=True, type=Path)
    args = p.parse_args()
    pins = [
        line.split("==") for line in args.requirements.read_text().splitlines() if line
    ]
    for name, version in pins:
        if importlib.metadata.version(name) != version:
            raise ValueError("CPU dependency mismatch: " + name)
    result = structural_check(args.package, args.input)
    print(json.dumps({**result, "pinned_packages_checked": len(pins)}))
