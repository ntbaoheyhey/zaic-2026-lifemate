"""Bind a Kaggle-merged LLM to its selected checkpoint without loading weights."""

import copy
import re
from pathlib import Path

from cuda_audio import verify_checkpoint

BASE_FIELDS = {"model_key", "precision", "adapter"}
TUNED_FIELDS = {
    "fine_tuned",
    "base_model",
    "base_revision",
    "training_run",
    "training_run_sha256",
    "selected_checkpoint",
    "handoff_id",
    "export_run_sha256",
}
EPOCH_FIELDS = {
    "fine_tuned",
    "base_model",
    "base_revision",
    "export_run_sha256",
    "train_id",
    "epoch",
    "retrieval",
    "bundle_sha256",
    "epoch_checkpoint_sha256",
}


def sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def llm_binding(best, package):
    llm = best["llm"]
    merged = package.get("merged_checkpoints", {})
    if not isinstance(merged, dict) or set(merged) - {"asr", "model"}:
        raise ValueError("Unsupported merged checkpoint role")
    spec = merged.get("model")
    if llm.get("fine_tuned") is not True:
        if set(llm) - BASE_FIELDS or llm.get("adapter") or spec is not None:
            raise ValueError("Fine-tuned LLM requires an explicit export binding")
        return None
    epoch_export = "epoch_checkpoint_sha256" in llm
    required = EPOCH_FIELDS if epoch_export else TUNED_FIELDS
    if (
        set(llm) - BASE_FIELDS - required
        or not required <= set(llm)
        or llm.get("adapter") is not None
        or llm.get("precision") != "float16"
        or llm.get("model_key") != package["model_key"]
        or not isinstance(spec, dict)
    ):
        raise ValueError("Merged LLM configuration is incomplete or unsupported")
    if epoch_export:
        if (
            type(llm["epoch"]) is not int
            or llm["epoch"] not in (1, 2)
            or not isinstance(llm["train_id"], str)
            or not llm["train_id"]
            or llm["retrieval"] not in {"mmr_quota", "none"}
            or not sha256(llm["bundle_sha256"])
            or not sha256(llm["epoch_checkpoint_sha256"])
        ):
            raise ValueError("Merged LLM requires a complete epoch binding")
    elif not sha256(llm["training_run_sha256"]):
        raise ValueError("Merged LLM requires its selected training run")
    pin = package["model"]
    if (
        spec.get("best_llm") != llm
        or llm["base_model"] != pin["repo_id"]
        or llm["base_revision"] != pin["revision"]
        or spec.get("directory") != package["model_directory"]
        or spec.get("export_run_sha256") != llm["export_run_sha256"]
        or not sha256(llm["export_run_sha256"])
        or not sha256(spec.get("download_manifest_sha256"))
        or spec.get("license") != "Apache-2.0"
        or type(spec.get("parameters")) is not int
        or not 0 < spec["parameters"] < 5_000_000_000
        or spec["parameters"] > pin["base_parameter_count"]
        or spec["parameters"]
        + merged.get("asr", {}).get(
            "parameters", package["asr"]["base_parameter_count"]
        )
        >= 6_000_000_000
        or not isinstance(spec.get("files_sha256"), dict)
        or not spec["files_sha256"]
        or "LICENSE" not in spec["files_sha256"]
    ):
        raise ValueError("Merged LLM differs from its selected export or base pin")
    directory = Path(spec["directory"])
    if directory.is_absolute() or ".." in directory.parts:
        raise ValueError("Merged LLM must stay inside its package")
    for name, value in spec["files_sha256"].items():
        if (
            Path(name).name != name
            or name in {".", "..", "run.json", "download-manifest.json"}
            or not sha256(value)
        ):
            raise ValueError("Invalid merged LLM file manifest")
    return spec


def verify_llm_evidence(best, package, model):
    spec = llm_binding(best, package)
    record = model["manifest"].get("conversion")
    if spec is None:
        if record is not None:
            raise ValueError("Undeclared merged LLM cannot be a base-model run")
        return
    llm = best["llm"]
    epoch_export = "epoch_checkpoint_sha256" in llm
    expected_files = {
        **spec["files_sha256"],
        "run.json": spec["export_run_sha256"],
        "download-manifest.json": spec["download_manifest_sha256"],
    }
    if (
        not isinstance(record, dict)
        or record.get("status") != "export-complete"
        or record.get("base_model") != llm["base_model"]
        or record.get("base_revision") != llm["base_revision"]
        or not isinstance(record.get("merged_layer_sha256"), dict)
        or not record["merged_layer_sha256"]
        or record.get("merged_layers_verified") != len(record["merged_layer_sha256"])
        or record.get("files_sha256") != spec["files_sha256"]
        or record.get("saved_tensor_elements") != spec["parameters"]
        or model.get("tensor_elements_conservative") != spec["parameters"]
        or model.get("files_sha256") != expected_files
    ):
        raise ValueError("Measured LLM differs from the selected Kaggle export")
    if epoch_export:
        # The immutable epoch exporter records no best loss, platform or dtype.
        # Actual FP16 tensor headers are checked by verify_checkpoint at staging.
        if (
            any(
                record.get(key) != llm[key]
                for key in EPOCH_FIELDS - {"fine_tuned", "export_run_sha256"}
            )
            or record["merged_layers_verified"] != 248
            or any(
                not sha256(value) for value in record["merged_layer_sha256"].values()
            )
            or record.get("combined_with_declared_asr")
            != spec["parameters"]
            + package.get("merged_checkpoints", {})
            .get("asr", {})
            .get("parameters", package["asr"]["base_parameter_count"])
        ):
            raise ValueError("Measured LLM differs from the selected complete epoch")
    elif (
        "epoch_checkpoint_sha256" in record
        or record.get("platform") != "kaggle"
        or record.get("dtype") not in {"float16", "torch.float16"}
        or record.get("checkpoint") != llm["selected_checkpoint"]
        or record.get("training_run_sha256") != llm["training_run_sha256"]
        or not record.get("checkpoint_sha256")
        or record.get("base_parameters") != spec["parameters"]
    ):
        raise ValueError("Measured LLM differs from the selected Kaggle export")


def verify_staged_llm(package_dir, package):
    spec = package["merged_checkpoints"]["model"]
    best = {"llm": spec["best_llm"]}
    llm_binding(best, package)
    path = (Path(package_dir) / spec["directory"]).resolve()
    if not path.is_relative_to(Path(package_dir).resolve()):
        raise ValueError("Merged LLM must stay inside the frozen package")
    model = verify_checkpoint(path, package["model"])
    verify_llm_evidence(best, package, model)
    return model


def export_binding(best, package, record, download_manifest_sha256):
    """Prepare a binding from verified lightweight R artifacts; no weight copy."""
    spec = {
        "best_llm": copy.deepcopy(best["llm"]),
        "directory": package["model_directory"],
        "export_run_sha256": best["llm"]["export_run_sha256"],
        "download_manifest_sha256": download_manifest_sha256,
        "files_sha256": copy.deepcopy(record["files_sha256"]),
        "parameters": record["saved_tensor_elements"],
        "license": "Apache-2.0",
    }
    declared = copy.deepcopy(package)
    declared.setdefault("merged_checkpoints", {})["model"] = spec
    verify_llm_evidence(
        best,
        declared,
        {
            "manifest": {"conversion": record},
            "tensor_elements_conservative": spec["parameters"],
            "files_sha256": {
                **spec["files_sha256"],
                "run.json": spec["export_run_sha256"],
                "download-manifest.json": download_manifest_sha256,
            },
        },
    )
    return spec
