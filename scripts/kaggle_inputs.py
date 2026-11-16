"""CPU-only Kaggle input discovery and validation, embedded in new notebooks."""

import hashlib
import json
import os
import shutil
import sys
import tarfile
from pathlib import Path


def sha256_file(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_files(root, manifest_name):
    root = Path(root).resolve()
    manifest = json.loads((root / manifest_name).read_text())
    expected = manifest["files_sha256"]
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != root / manifest_name
    }
    if actual != set(expected):
        raise ValueError("Input has missing or unlisted files")
    for name, value in expected.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Input path escapes bundle")
        # ToolEnv alone verifies runtime state; never open hidden environments here.
        if any(part.endswith("_environment") for part in Path(name).parts):
            continue
        if sha256_file(path) != value:
            raise ValueError("Input hash mismatch")
    return manifest


def find_bundle(root, kind):
    markers = {
        "audio": "package.json",
        "llm-train": "manifest.json",
        "asr-train": "bundle-manifest.json",
        "asr-eval": "bundle-manifest.json",
        "research-asr": "research-manifest.json",
        "research-agent": "research-manifest.json",
        "checkpoint-pair": "research-manifest.json",
        "v15-panel": "research-manifest.json",
        "v15-train": "research-manifest.json",
    }
    result = []
    for marker in Path(root).rglob(markers[kind]):
        if kind == "audio":
            candidate = marker.parent.parent
            valid = (
                marker.parent.name == "package"
                and (candidate / "dev-a-input/bundle.json").is_file()
                and (candidate / "setup/materialize_cuda_package.py").is_file()
            )
        elif kind in {
            "llm-train",
            "research-asr",
            "research-agent",
            "checkpoint-pair",
            "v15-panel",
            "v15-train",
        }:
            candidate = marker.parent
            valid = (candidate / "config.json").is_file()
        else:
            candidate = marker.parent
            expected_kind = (
                "k5-native-asr-lora-v5"
                if kind == "asr-train"
                else "k5-cuda-asr-eval-v51"
            )
            valid = json.loads(marker.read_text()).get("kind") == expected_kind
        if valid:
            result.append(candidate)
    return result


def restore_external_weights(bundle, input_root, specifications):
    """Restore declared weights from kernel outputs without changing the package."""
    bundle, input_root = Path(bundle).resolve(), Path(input_root).resolve()
    expected = json.loads((bundle / "kaggle-manifest.json").read_text())["files_sha256"]
    for relative, spec in specifications.items():
        target = (bundle / relative).resolve()
        suffix = Path(spec["source_suffix"])
        if (
            not target.is_relative_to(bundle / "package/models")
            or target.suffix != ".safetensors"
            or target.exists()
            or suffix.is_absolute()
            or ".." in suffix.parts
            or suffix.name != target.name
            or expected.get(relative) != spec["sha256"]
        ):
            raise ValueError("External weight declaration differs from frozen manifest")
        matches = [
            p
            for p in input_root.rglob(suffix.name)
            if p.is_file()
            and p.parts[-len(suffix.parts) :] == suffix.parts
            and p.resolve().is_relative_to(input_root)
        ]
        if len(matches) != 1:
            raise ValueError("Require exactly one external weight source")
        source = matches[0]
        if sha256_file(source) != spec["sha256"]:
            raise ValueError("External weight hash mismatch")
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copyfile(source, target)


def prepare_input(input_root, temporary, kind, external_weights=None):
    """Same setup runs in the CPU preflight and Kaggle, before weight downloads."""
    temporary = Path(temporary)
    temporary.mkdir(parents=True, exist_ok=False)
    archives = [
        p
        for p in Path(input_root).rglob("*.tar.gz")
        if p.name
        in {
            "bundle.tar.gz",
            "asr-training.tar.gz",
            "training.tar.gz",
            "asr-eval.tar.gz",
        }
    ]
    candidates = find_bundle(input_root, kind)
    if len(archives) + len(candidates) != 1:
        raise ValueError("Expected exactly one archive or extracted input bundle")
    if archives:
        unpacked = temporary / "unpacked"
        with tarfile.open(archives[0]) as archive:
            archive.extractall(unpacked, filter="data")
        candidates = find_bundle(unpacked, kind)
        if len(candidates) != 1:
            raise ValueError("Archive must contain exactly one input bundle")
    bundle = temporary / "payload"
    shutil.copytree(candidates[0], bundle)
    if external_weights:
        if kind != "audio":
            raise ValueError("External weights require the frozen audio manifest")
        restore_external_weights(bundle, input_root, external_weights)
    if kind == "audio":
        verify_files(bundle, "kaggle-manifest.json")
        package, data, setup = (
            bundle / "package",
            bundle / "dev-a-input",
            bundle / "setup",
        )
        sys.path[:0] = [str(package / "scripts"), str(package / "src")]
        from cuda_latency import verify_bundle
        from submission_entrypoint import runtime_config, verify_package

        manifest = verify_package(package)
        if not manifest.get("requires_model_download"):
            raise ValueError("Expected weights-free input template")
        _, ids = verify_bundle(data, audio=True)
        config = runtime_config(manifest["config"])
        return {
            "bundle": bundle,
            "package": package,
            "data": data,
            "setup": setup,
            "config": config,
            "manifest": manifest,
            "samples": len(ids),
        }
    if kind in {
        "research-asr",
        "research-agent",
        "checkpoint-pair",
        "v15-panel",
        "v15-train",
    }:
        manifest = verify_files(bundle, "research-manifest.json")
        sys.path[:0] = [str(bundle / "scripts"), str(bundle / "src")]
        if kind == "research-asr":
            from research_asr_context import verify_input
        elif kind == "checkpoint-pair":
            from v13_checkpoint_pair import verify_input
        elif kind == "v15-panel":
            from v15_panel import verify_input
        elif kind == "v15-train":
            from v15_candidate_panel import verify_input
        else:
            from research_agent_pair import verify_input

        config = verify_input(bundle)
    elif kind == "llm-train":
        manifest = verify_files(bundle, "manifest.json")
        sys.path.insert(0, str(bundle))
        from train_lora_cuda import verify_bundle

        _, config = verify_bundle(bundle)
        registry = json.loads((bundle / "models.json").read_text())
        entry = registry["qwen3.5-4b"]
        if (
            config["model"]["repo_id"] != entry["base_model"]
            or config["model"]["revision"] != entry["base_revision"]
        ):
            raise ValueError("Training model differs from allowlisted base pin")
    elif kind == "asr-eval":
        manifest = verify_files(bundle, "bundle-manifest.json")
        sys.path[:0] = [str(bundle / "scripts"), str(bundle / "src")]
        from asr_cuda_eval import verified_requests

        selection, requests = verified_requests(bundle / "evaluation-data")
        registry = json.loads((bundle / "models.json").read_text())
        if not registry["qwen3-asr"].get("base_revision"):
            raise ValueError("ASR model pin missing")
        config = {"partition": selection["partition"], "sources": len(requests)}
    else:
        manifest = verify_files(bundle, "bundle-manifest.json")
        sys.path[:0] = [str(bundle / "scripts"), str(bundle / "src")]
        from train_asr_lora_cuda import verified_data

        verified_data(bundle / "training-data")
        config = json.loads((bundle / "training-config.json").read_text())
        if any(
            config[k] <= 0 for k in ("rank", "alpha", "learning_rate", "accumulation")
        ):
            raise ValueError("Invalid ASR training configuration")
        registry = json.loads((bundle / "models.json").read_text())
        if not registry["qwen3-asr"].get("base_revision"):
            raise ValueError("ASR model pin missing")
    return {"bundle": bundle, "config": config, "manifest": manifest}


def runtime_header(input_root):
    """At most two lines, names only at depth <=3, no model loaded."""
    import importlib.metadata

    import torch

    versions = {}
    for name in ("torch", "transformers", "peft"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "not-installed"
    count = torch.cuda.device_count()
    capabilities = [torch.cuda.get_device_capability(i) for i in range(count)]
    print(
        {
            "gpus": [torch.cuda.get_device_name(i) for i in range(count)],
            "gpu_count": count,
            "compute_capability": capabilities,
            "dtype": "bfloat16"
            if capabilities and min(c[0] for c in capabilities) >= 8
            else "float16",
            "versions": versions,
        },
        flush=True,
    )
    names = sorted(
        str(p.relative_to(input_root))
        for p in Path(input_root).rglob("*")
        if len(p.relative_to(input_root).parts) <= 3
    )
    print({"input_tree_depth3": names}, flush=True)
