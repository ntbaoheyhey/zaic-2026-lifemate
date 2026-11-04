"""Build a code-only private dataset and three MODE-switchable notebooks."""

import argparse
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from asr_comparison_common import digest, write_json


JOBS = {
    "phowhisper-medium": ("huythanh", "ASR_PhoMedium_FT"),
    "whisper-turbo": ("bao1", "ASR_WhisperTurbo_FT"),
    "gipformer15": ("bao2", "ASR_Gipformer15_FT"),
}


def resolved_git_file(path, source, links):
    visited = set()
    while path.relative_to(source).as_posix() in links:
        if path in visited:
            raise ValueError("Cyclic upstream source link")
        visited.add(path)
        # Windows git may materialize symlinks as literal relative-path files.
        if not path.exists():
            relative = subprocess.check_output(
                ["git", "show", "HEAD:" + path.relative_to(source).as_posix()],
                cwd=source,
                text=True,
            ).strip()
        else:
            relative = (
                path.readlink() if path.is_symlink() else path.read_text().strip()
            )
        path = (path.parent / relative).resolve()
        if not path.is_relative_to(source):
            raise ValueError("Upstream source link escapes pinned checkout")
    return path


def build(args):
    repo = Path(__file__).resolve().parents[1]
    spec = json.loads((repo / "configs/asr-comparison.json").read_text())
    source = args.icefall.resolve()
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source, text=True
    ).strip()
    if revision != spec["models"]["gipformer15"]["icefall_revision"]:
        raise ValueError("Vendored icefall revision differs")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    dataset = output / "dataset"
    dataset.mkdir()
    for name in (
        "asr_comparison_common.py",
        "train_asr_comparison.py",
        "asr_comparison_bootstrap.py",
    ):
        shutil.copy2(repo / "scripts" / name, dataset / name)
    shutil.copy2(repo / "configs/asr-comparison.json", dataset / "asr-comparison.json")
    write_json(
        dataset / "gipformer-wheels.json",
        {
            "k2": "https://huggingface.co/csukuangfj/k2/resolve/main/ubuntu-cuda/k2-1.24.4.dev20250807+cuda12.8.torch2.8.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
            "kaldifeat": "https://huggingface.co/csukuangfj/kaldifeat/resolve/main/cuda/1.25.5.dev20241029/linux/kaldifeat-1.25.5.dev20250807+cuda12.8.torch2.8.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
        },
    )
    entries = subprocess.check_output(
        ["git", "ls-files", "--stage"], cwd=source, text=True
    ).splitlines()
    links = {line.split("\t", 1)[1] for line in entries if line.startswith("120000")}
    # The .bin suffix prevents Kaggle from expanding the upload archive.
    with tarfile.open(dataset / "icefall-source.tgz.bin", "w:gz") as archive:
        for line in entries:
            name = line.split("\t", 1)[1]
            if not (
                name.startswith("icefall/")
                or name.startswith("egs/librispeech/ASR/zipformer/")
                or name == "LICENSE"
            ):
                continue
            path = resolved_git_file(source / name, source, links)
            if path.exists():
                archive.add(path, arcname="icefall/" + name, recursive=False)
            else:
                # Sparse checkout may omit a shared source file referenced by
                # an ASR symlink; read its pinned Git blob without changing it.
                content = subprocess.check_output(
                    ["git", "show", "HEAD:" + path.relative_to(source).as_posix()],
                    cwd=source,
                )
                member = tarfile.TarInfo("icefall/" + name)
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
    write_json(
        dataset / "asr-comparison-package.json",
        {
            "kind": "zaic26-asr-comparison-code-only-v1",
            "source_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip(),
            "icefall_revision": revision,
            "files_sha256": {
                path.name: digest(path)
                for path in sorted(dataset.iterdir())
                if path.is_file()
            },
        },
    )
    (dataset / "README.md").write_text(
        "# ZAIC26 ASR comparison\n\nPrivate code-only package. Original frozen train/heldout data is attached separately.\n"
        "No public-test labels, data, model weights or credentials are included here.\n"
        "Icefall source is Apache-2.0; LICENSE is preserved in the source archive.\n"
    )
    owner = args.dataset_owner
    dataset_ref = owner + "/dataset-zaic26-asr-compare-v1"
    write_json(
        dataset / "dataset-metadata.json",
        {
            "id": dataset_ref,
            "title": "[Dataset]ZAIC26_ASR_Compare_v1",
            "licenses": [{"name": "other"}],
        },
    )
    registry = json.loads(args.registry.read_text())
    accounts = {row["alias"]: row["username"] for row in registry["accounts"]}
    for key, (alias, suffix) in JOBS.items():
        folder = output / key
        folder.mkdir()
        title = "[Notebook]ZAIC26_" + suffix
        assert len(title) <= 50
        source_code = (
            'MODE = "full"  # "preflight" or "full"; full always performs the same mandatory preflight\n'
            f'MODEL_KEY = "{key}"\nRESUME = ""  # optional prior output directory mounted under /kaggle/input\n'
            "from pathlib import Path\nimport sys\n"
            'packages = list(Path("/kaggle/input").rglob("asr-comparison-package.json"))\n'
            'assert len(packages) == 1, "Attach exactly one comparison code package"\n'
            "bundle = packages[0].parent\nsys.path.insert(0, str(bundle))\n"
            "from asr_comparison_bootstrap import launch\nlaunch(bundle, MODEL_KEY, MODE, RESUME)\n"
        )
        compile(source_code, key, "exec")
        write_json(
            folder / "notebook.ipynb",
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
                "cells": [
                    {
                        "cell_type": "markdown",
                        "metadata": {},
                        "source": [
                            f"# {title}\n",
                            "Frozen ASR2 split, mandatory preflight, 2 epochs, seed 2026; choose minimum heldout WER.\n",
                            "Only ASR is trained. This notebook does not create or submit a pipeline submission.\n",
                        ],
                    },
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "execution_count": None,
                        "outputs": [],
                        "source": source_code.splitlines(keepends=True),
                    },
                ],
            },
        )
        write_json(
            folder / "kernel-metadata.json",
            {
                "id": accounts[alias]
                + "/notebook-zaic26-"
                + suffix.lower().replace("_", "-"),
                "title": title,
                "code_file": "notebook.ipynb",
                "language": "python",
                "kernel_type": "notebook",
                "is_private": True,
                "enable_gpu": True,
                "enable_internet": True,
                "machine_shape": "NvidiaTeslaT4",
                "docker_image_pinning_type": "original",
                "docker_image": "gcr.io/kaggle-private-byod/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01",
                "dataset_sources": [dataset_ref, spec["source_dataset"]],
                "kernel_sources": [],
                "competition_sources": [],
            },
        )
    print(
        json.dumps(
            {"output": str(output), "dataset": dataset_ref, "models": list(JOBS)},
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--icefall", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--dataset-owner", required=True)
    build(parser.parse_args())
