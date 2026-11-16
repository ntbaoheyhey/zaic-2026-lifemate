"""Attach exact training snapshots and portable instructions to a frozen release."""

import argparse
import hashlib
import json
import re
import shlex
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from lifemate.run_io import atomic_json

FORMAT = "v22-training-reproduction"
SOURCE_SUFFIXES = {
    ".py",
    ".json",
    ".ipynb",
    ".sh",
    ".txt",
    ".md",
    ".toml",
    ".yaml",
    ".yml",
}


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def relative(name):
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or ".." in path.parts
        or str(path) != name
        or "\\" in name
    ):
        raise ValueError("Reproduction paths must be portable relative paths")
    return path


def hashes(files):
    if not isinstance(files, dict) or not files:
        raise ValueError("Require nonempty file hashes")
    for name, value in files.items():
        relative(name)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("Require an exact SHA256 for every file")


def validate(manifest, release):
    if (
        manifest.get("format") != FORMAT
        or manifest.get("training_data_policy") != "train-only"
    ):
        raise ValueError("Require the frozen train-only reproduction manifest")
    models = manifest.get("inference_files_sha256", {})
    if set(models) != {"llm", "asr"}:
        raise ValueError("Bind both inference models to their training provenance")
    for name, files in models.items():
        hashes(files)
        if files != release["models"][name]["files_sha256"]:
            raise ValueError(
                "Training provenance does not match the frozen inference model"
            )
    stages = manifest.get("stages", [])
    if not stages:
        raise ValueError("Require the ordered training and export stages")
    seen, components = set(), set()
    for stage in stages:
        name = stage["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name) or name in seen:
            raise ValueError("Require unique portable stage IDs")
        if stage["component"] not in {"llm", "asr", "data"}:
            raise ValueError("Unknown training component")
        if not set(stage["depends_on"]).issubset(seen):
            raise ValueError("Training dependencies must precede their consumers")
        if type(stage["seed"]) is not int or not stage.get("description"):
            raise ValueError("Record the actual stage seed and purpose")
        hashes(stage["source_files_sha256"])
        hashes(stage["output_files_sha256"])
        if any(
            PurePosixPath(p).suffix not in SOURCE_SUFFIXES
            for p in stage["source_files_sha256"]
        ):
            raise ValueError("Training snapshots contain code and configuration only")
        if not stage.get("commands") or any(
            not isinstance(cmd, list)
            or not cmd
            or any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in cmd)
            for cmd in stage["commands"]
        ):
            raise ValueError("Record exact command argument lists")
        if not isinstance(stage.get("environment"), dict) or any(
            not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)
            or not isinstance(value, str)
            or "\x00" in value
            for key, value in stage["environment"].items()
        ):
            raise ValueError("Record the portable stage environment")
        for resource in stage["resources"]:
            url = urlsplit(resource["url"])
            if (
                url.scheme != "https"
                or not url.netloc
                or url.username
                or url.password
                or url.query
            ):
                raise ValueError("Use credential-free HTTPS resource URLs")
            if not resource.get("revision") or not resource.get("instructions"):
                raise ValueError("Pin each resource revision and download instructions")
            hashes(resource["files_sha256"])
        if not stage["resources"] and not stage["depends_on"]:
            raise ValueError("A root stage must identify its original training inputs")
        seen.add(name)
        components.add(stage["component"])
    if not {"llm", "asr"}.issubset(components):
        raise ValueError("Document training of both inference models")


def instructions(manifest):
    lines = [
        "# Frozen training reproduction",
        "",
        "Run the stages below in order. Every stage includes the exact code and",
        "configuration used by its recorded run; do not substitute the newer",
        "inference package scripts. Commands are documentation and are never run",
        "by inference. Use the recorded environment, seed and resource revisions.",
        "",
        "Training reproduction may use the Internet. Verify downloaded file SHA256",
        "values against reproduction.json before running. Base weights and training",
        "data are referenced remotely and are not embedded in this image. Private",
        "Kaggle resources require Zalo AI Challenge 2026 group access.",
        "",
    ]
    for stage in manifest["stages"]:
        lines += [
            "## " + stage["id"],
            "",
            stage["description"],
            "",
            f"Seed: {stage['seed']}. Dependencies: {', '.join(stage['depends_on']) or 'none'}.",
            "",
        ]
        for field in (
            "setup_instructions",
            "working_directory_requirement",
            "environment_limit",
        ):
            if stage.get(field):
                lines += [stage[field], ""]
        for resource in stage["resources"]:
            lines += [
                f"- {resource['url']} (revision `{resource['revision']}`). {resource['instructions']}"
            ]
        lines += ["", "```sh", "cd " + shlex.quote("stages/" + stage["id"])]
        lines += [
            f"export {key}={shlex.quote(value)}"
            for key, value in sorted(stage["environment"].items())
        ]
        lines += [shlex.join(cmd) for cmd in stage["commands"]]
        lines += [
            "```",
            "",
            "Run each block from the training_code directory. Expected output hashes",
            "and the final inference-model hashes are in reproduction.json.",
            "",
        ]
    return "\n".join(lines)


def verify(directory, release):
    record = release.get("training_reproduction")
    if (
        not isinstance(record, dict)
        or record.get("path") != "training_code/reproduction.json"
    ):
        raise ValueError("Frozen training reproduction is missing")
    path = Path(directory) / record["path"]
    if digest(path) != record["sha256"]:
        raise ValueError("Training reproduction manifest changed")
    manifest = json.loads(path.read_text())
    validate(manifest, release)
    required = {record["path"], "training_code/README.md"}
    for stage in manifest["stages"]:
        for name, value in stage["source_files_sha256"].items():
            target = "training_code/stages/" + stage["id"] + "/" + name
            if digest(Path(directory) / target) != value:
                raise ValueError("Frozen training source changed")
            required.add(target)
    if not required.issubset(release["source_sha256"]):
        raise ValueError("Training reproduction files are not in the release file pins")
    for name in required:
        if digest(Path(directory) / name) != release["source_sha256"][name]:
            raise ValueError("Training reproduction release pin changed")
    return manifest


def attach(directory, snapshot, manifest):
    directory, snapshot = Path(directory).resolve(), Path(snapshot).resolve()
    release = json.loads((directory / "release.json").read_text())
    if release.get("status") == "sealed":
        raise ValueError("Never change a sealed release")
    validate(manifest, release)
    training = directory / "training_code"
    if (training / "reproduction.json").exists() or (training / "stages").exists():
        raise ValueError("Never replace frozen training snapshots")
    # Validate and stage every byte before altering the existing source context.
    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        staging = Path(temporary)
        for stage in manifest["stages"]:
            for name, value in stage["source_files_sha256"].items():
                rel = Path("stages") / stage["id"] / name
                source = (snapshot / rel).resolve()
                if not source.is_relative_to(snapshot) or digest(source) != value:
                    raise ValueError(
                        "Supplied training snapshot differs from its receipt"
                    )
                target = staging / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        atomic_json(staging / "reproduction.json", manifest)
        (staging / "README.md").write_text(instructions(manifest))
        training.mkdir(exist_ok=True)
        (staging / "stages").rename(training / "stages")
        for name in ("reproduction.json", "README.md"):
            (staging / name).replace(training / name)
    release["source_sha256"].update(
        {
            str(p.relative_to(directory)): digest(p)
            for p in training.rglob("*")
            if p.is_file()
        }
    )
    release["training_reproduction"] = {
        "path": "training_code/reproduction.json",
        "sha256": digest(training / "reproduction.json"),
        "stages": [stage["id"] for stage in manifest["stages"]],
    }
    verify(directory, release)
    atomic_json(directory / "release.json", release)
    return release["training_reproduction"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("release", "snapshot", "manifest"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            attach(args.release, args.snapshot, json.loads(args.manifest.read_text()))
        )
    )


if __name__ == "__main__":
    main()
