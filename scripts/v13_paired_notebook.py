"""Prospective paired notebook bootstrap; all launch gates precede side effects.

This stdlib-only module is embedded byte-for-byte in the notebook. It discovers
and verifies local inputs without importing their code. No preparation receipt
authorizes a download, package install, model load or training.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

PARENT_SHA = "67605b41fbe800729cdafe7e036bac7bc2c5ef0ede1d58a864e9633e12218446"
ARMS = ("e5-sequence", "mmr-sequence", "e5-token")


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def contained(root, name):
    relative = Path(name)
    path = Path(root) / relative
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or not relative.parts
        or path.is_symlink()
        or not path.resolve().is_relative_to(Path(root).resolve())
    ):
        raise ValueError("Unsafe package path")
    return path


def verify_outer(root, expected_sha):
    root = Path(root)
    if digest(root / "launch-manifest.json") != expected_sha:
        raise ValueError("Exact outer manifest identity required")
    manifest = read(root / "launch-manifest.json")
    if (
        manifest.get("kind") != "v13-paired-local-notebook"
        or manifest.get("version") != 1
        or manifest.get("parent_manifest_sha256") != PARENT_SHA
        or manifest.get("arms") != list(ARMS)
        or manifest.get("approval_state")
        != {"launch": False, "target_route": False, "numerical_readiness": False}
    ):
        raise ValueError("Unexpected outer preparation contract")
    actual = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in package")
        if path.is_file():
            actual.add(str(path.relative_to(root)))
    if actual != set(manifest["files"]) | {"launch-manifest.json"}:
        raise ValueError("Closed outer inventory differs")
    for name, sha in manifest["files"].items():
        if digest(contained(root, name)) != sha:
            raise ValueError("Outer member hash differs: " + name)
    parent = read(root / "bundle/manifest.json")
    if digest(root / "bundle/manifest.json") != PARENT_SHA:
        raise ValueError("Accepted inner assembly differs")
    expected_inner = {"bundle/" + name for name in parent["files"]} | {
        "bundle/manifest.json"
    }
    if {n for n in manifest["files"] if n.startswith("bundle/")} != expected_inner:
        raise ValueError("Inner inventory differs")
    for name, sha in parent["files"].items():
        if manifest["files"].get("bundle/" + name) != sha:
            raise ValueError("Inner member identity differs")
    if manifest["shared_control"] != parent["shared_control"]:
        raise ValueError("Prospective shared control differs")
    return manifest


def prepare_input(input_root, temporary, expected_sha):
    """Four supported layouts: archive/extracted, direct/nested."""
    input_root, temporary = Path(input_root), Path(temporary)
    archives = list(input_root.rglob("paired-training.tar.gz"))
    markers = list(input_root.rglob("launch-manifest.json"))
    if len(archives) + len(markers) != 1:
        raise ValueError("Require exactly one isolated paired input")
    temporary.mkdir(parents=True, exist_ok=False)
    if archives:
        if archives[0].is_symlink():
            raise ValueError("Symlink archive")
        with tarfile.open(archives[0]) as archive:
            for item in archive.getmembers():
                contained(temporary / "unpacked", item.name)
                if not (item.isfile() or item.isdir()):
                    raise ValueError("Archive links and special files forbidden")
            archive.extractall(temporary / "unpacked", filter="data")
        markers = list((temporary / "unpacked").rglob("launch-manifest.json"))
    if len(markers) != 1:
        raise ValueError("Ambiguous paired manifest")
    source = markers[0].parent
    manifest = verify_outer(source, expected_sha)
    destination = temporary / "payload"
    shutil.copytree(source, destination)
    verify_outer(destination, expected_sha)
    return destination, manifest


def require_launch(approval, expected_sha, arm):
    if not (
        approval.get("approved_by") == "ARCH"
        and approval.get("scope") == "paired-original-train-execution"
        and approval.get("outer_manifest_sha256") == expected_sha
        and approval.get("manifest_sha256") == PARENT_SHA
        and approval.get("launch_approved") is True
        and approval.get("target_route_approved") is True
        and approval.get("numerical_readiness_passed") is True
        and arm in ARMS
        and arm in approval.get("arms", [])
    ):
        raise ValueError(
            "Exact launch, TRAIN-target route and numerical approval required"
        )


def launch(root, expected_sha, approval_path, arm, model, output, *, runner=None):
    """No runtime mutation until exact external approval and all pins pass.

    The model must already exist locally or on a mounted source. No downloader
    is included. Tests inject a runner and never execute pip or foundation code.
    """
    root, model, output = Path(root), Path(model), Path(output)
    verify_outer(root, expected_sha)
    approval = read(approval_path) if approval_path else {}
    require_launch(approval, expected_sha, arm)
    if output.exists():
        raise FileExistsError(output)
    config = read(root / "bundle/runtime/readiness-config.json")
    for name, sha in config["model_files"].items():
        if digest(contained(model, name)) != sha:
            raise ValueError("Pinned mounted foundation differs")
    run = subprocess.run if runner is None else runner
    bundle = root / "bundle"
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        str(bundle / name) for name in ("scripts", "src")
    )
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["HF_HUB_OFFLINE"] = "1"
    environment["TRANSFORMERS_OFFLINE"] = "1"
    commands = [
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "-r",
            str(bundle / "runtime/requirements.txt"),
        ],
        [
            sys.executable,
            str(bundle / "scripts/v13_train_paired.py"),
            "--bundle",
            str(bundle),
            "--manifest-sha",
            PARENT_SHA,
            "--arm",
            arm,
            "--model",
            str(model),
            "--output",
            str(output),
            "--approval",
            str(approval_path),
        ],
    ]
    for command in commands:
        run(command, env=environment, check=True)
    return {
        "arm": arm,
        "outer_manifest_sha256": expected_sha,
        "manifest_sha256": PARENT_SHA,
        "commands": len(commands),
    }


def notebook_document():
    """The immutable notebook reads external launch parameters; no self-hash cycle."""
    source = Path(__file__).read_text()
    cells = [
        source,
        """
WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / "v13-paired-training"
EXPECTED_SHA = os.environ["LIFEMATE_PAIRED_MANIFEST_SHA"]
APPROVAL = Path(os.environ["LIFEMATE_PAIRED_APPROVAL"])
ARM = os.environ["LIFEMATE_PAIRED_ARM"]
MODEL = Path(os.environ["LIFEMATE_PAIRED_MODEL"])
# Refuse absent approval before input extraction or any runtime mutation.
require_launch(read(APPROVAL), EXPECTED_SHA, ARM)
PACKAGE, MANIFEST = prepare_input(INPUT, TEMP, EXPECTED_SHA)
launch(PACKAGE, EXPECTED_SHA, APPROVAL, ARM, MODEL, WORK / "training-result")
""",
    ]
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "cells": [
            {
                "cell_type": "code",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": cell.splitlines(keepends=True),
            }
            for cell in cells
        ],
    }
