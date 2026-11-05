"""Resolve frozen exports without confusing training and deployed metadata."""

import shutil
from pathlib import Path

from kaggle_inputs import sha256_file

ASR_WEIGHT_SUFFIX = "asr-lora-result/merged-asr/model.safetensors"


def metadata_hashes(spec):
    return {
        **{k: v for k, v in spec["files_sha256"].items() if k != "model.safetensors"},
        "run.json": spec["export_run_sha256"],
    }


def check_files(directory, hashes):
    for name, expected in hashes.items():
        if Path(name).name != name:
            raise ValueError("Export filenames must be flat")
        path = directory / name
        if not path.is_file() or sha256_file(path) != expected:
            raise ValueError(f"Frozen export artifact mismatch: {name}")


def copy_asr_metadata(package, destination, spec):
    source = package / spec["directory"]
    hashes = metadata_hashes(spec)
    check_files(source, hashes)
    destination.mkdir(parents=True, exist_ok=False)
    for name in hashes:
        shutil.copyfile(source / name, destination / name)


def resolve_exports(input_root, bundle, work, exports):
    """Verify every artifact before returning paths; never load a model."""
    llm_spec, asr_spec = exports["llm"], exports["asr"]
    matches = [
        p.parent
        for p in input_root.rglob("run.json")
        if sha256_file(p) == llm_spec["export_run_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one pinned LLM export; found {len(matches)}")
    llm = matches[0]
    check_files(llm, llm_spec["files_sha256"])
    metadata = bundle / "model-metadata/asr"
    check_files(metadata, metadata_hashes(asr_spec))
    weights = [
        p
        for p in input_root.rglob("model.safetensors")
        if p.as_posix().endswith("/" + ASR_WEIGHT_SUFFIX)
    ]
    if len(weights) != 1:
        raise ValueError(f"Expected one pinned ASR weight source; found {len(weights)}")
    check_files(
        weights[0].parent,
        {"model.safetensors": asr_spec["files_sha256"]["model.safetensors"]},
    )
    asr = work / "plan-execute-asr"
    asr.mkdir(parents=True, exist_ok=False)
    for name in metadata_hashes(asr_spec):
        shutil.copyfile(metadata / name, asr / name)
    (asr / "model.safetensors").symlink_to(weights[0].resolve())
    check_files(asr, asr_spec["files_sha256"])
    return llm, asr
