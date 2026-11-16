"""Stage an exact private kernel export on Kaggle; never download it to the Mac."""

import argparse
import copy
import json
import os
import platform
import shutil
from pathlib import Path

from cuda_audio import verify_checkpoint
from cuda_latency import digest
from cuda_llm_handoff import llm_binding, verify_llm_evidence, verify_staged_llm

from lifemate.run_io import atomic_json


def staged_manifest(package):
    result = copy.deepcopy(package)
    spec = result["merged_checkpoints"]["model"]
    llm_binding({"llm": spec["best_llm"]}, result)
    if not result.get("requires_model_download"):
        raise ValueError("Stage into a fresh weights-free template only")
    prefix = spec["directory"] + "/"
    if any(name.startswith(prefix) for name in result["files_sha256"]):
        raise ValueError("Template already declares LLM files; preserve prior run")
    for name, expected in {
        **spec["files_sha256"],
        "run.json": spec["export_run_sha256"],
        "download-manifest.json": spec["download_manifest_sha256"],
    }.items():
        result["files_sha256"][prefix + name] = expected
    result["conservative_tensor_total"] = spec["parameters"] + result[
        "merged_checkpoints"
    ].get("asr", {}).get("parameters", result["asr"]["base_parameter_count"])
    return result


def locate_export(input_root, spec):
    root = Path(input_root).resolve()
    matches = {
        p.parent.resolve()
        for p in root.rglob("run.json")
        if p.resolve().is_relative_to(root) and digest(p) == spec["export_run_sha256"]
    }
    if len(matches) != 1:
        raise ValueError("Require exactly one hash-bound private LLM export")
    return matches.pop()


def stage(package_dir, input_root):
    from submission_entrypoint import verify_package

    root = Path(package_dir).resolve()
    package = verify_package(root)
    expected = staged_manifest(package)
    spec = package["merged_checkpoints"]["model"]
    source = locate_export(input_root, spec)
    model = verify_checkpoint(source, package["model"])
    verify_llm_evidence({"llm": spec["best_llm"]}, package, model)
    target = root / spec["directory"]
    if target.exists():
        raise ValueError("Preserve the existing LLM directory")

    def link_or_copy(src, dst):
        try:
            os.link(src, dst)
        except OSError:
            shutil.copyfile(src, dst)

    target.mkdir(parents=True)
    for name in model["files_sha256"]:
        link_or_copy(source / name, target / name)
    verify_staged_llm(root, expected)
    atomic_json(root / "package.json", expected)
    verify_package(root)
    return {
        "staged": True,
        "checkpoint": spec["best_llm"].get("selected_checkpoint")
        or spec["best_llm"]["epoch_checkpoint_sha256"],
        "package_sha256": digest(root / "package.json"),
        "model_loaded": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or not Path("/kaggle").is_dir():
        raise RuntimeError("Real checkpoint staging is authorized only on Kaggle")
    print(json.dumps(stage(args.package, args.input_root)))


if __name__ == "__main__":
    main()
