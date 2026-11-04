"""Bind a staged FP16 ASR export to BEST and the training session's handoff."""

import copy
from pathlib import Path

from cuda_audio import verify_checkpoint
from cuda_latency import digest

BASE_FIELDS = {
    "model_key",
    "precision",
    "context",
    "postprocess",
    "language",
    "max_tokens",
}
TUNED_FIELDS = {
    "model_path",
    "fp16_model_path",
    "fine_tuned",
    "base_model",
    "base_revision",
    "training_run",
    "selected_checkpoint",
    "model_sha256",
    "handoff_id",
}


def asr_binding(best, package):
    """Reject an undeclared or stale trained checkpoint, including base fallback."""
    asr = best["asr"]
    merged = package.get("merged_checkpoints", {})
    if not isinstance(merged, dict) or set(merged) - {"asr", "model"}:
        raise ValueError("Only explicitly audited ASR/LLM exports are supported")
    if asr.get("fine_tuned") is not True:
        if set(asr) - BASE_FIELDS or "asr" in merged:
            raise ValueError(
                "ASR configuration requires an explicit merged-checkpoint audit"
            )
        return None
    if set(asr) - BASE_FIELDS - TUNED_FIELDS or not TUNED_FIELDS <= set(asr):
        raise ValueError("Trained ASR BEST has incomplete or unsupported provenance")
    spec = merged.get("asr", {})
    pin = package["asr"]
    if (
        spec.get("best_asr") != asr
        or asr["base_model"] != pin["repo_id"]
        or asr["base_revision"] != pin["revision"]
        or spec.get("directory") != package["asr_directory"]
        or spec.get("license") != "Apache-2.0"
        or type(spec.get("parameters")) is not int
        or not 0 < spec["parameters"] <= pin["base_parameter_count"]
        or not isinstance(spec.get("files_sha256"), dict)
        or not spec["files_sha256"]
        or not isinstance(spec.get("export_run_sha256"), str)
    ):
        raise ValueError("Merged ASR declaration differs from BEST or its base pin")
    for name, value in spec["files_sha256"].items():
        if Path(name).name != name or not isinstance(value, str):
            raise ValueError("Merged ASR file manifest is invalid")
    return spec


def verify_asr_evidence(best, package, model):
    spec = asr_binding(best, package)
    conversion = model["manifest"].get("conversion")
    if spec is None:
        if isinstance(conversion, dict):
            raise ValueError("Undeclared trained ASR in a base-model run")
        return
    expected = {**spec["files_sha256"], "run.json": spec["export_run_sha256"]}
    if (
        not isinstance(conversion, dict)
        or conversion.get("selected_checkpoint") != best["asr"]["selected_checkpoint"]
        or conversion.get("base_model") != best["asr"]["base_model"]
        or conversion.get("base_revision") != best["asr"]["base_revision"]
        or conversion.get("files_sha256") != spec["files_sha256"]
        or conversion.get("base_parameters") != spec["parameters"]
        or model.get("tensor_elements_conservative") != spec["parameters"]
        or any(model["files_sha256"].get(k) != v for k, v in expected.items())
    ):
        raise ValueError("Measured ASR differs from the selected merged export")


def verify_staged_asr(package_dir, package):
    spec = package["merged_checkpoints"]["asr"]
    path = (Path(package_dir) / spec["directory"]).resolve()
    if not path.is_relative_to(Path(package_dir).resolve()):
        raise ValueError("Merged ASR must stay inside the frozen package")
    model = verify_checkpoint(path, package["asr"], converted=True)
    verify_asr_evidence({"asr": spec["best_asr"]}, package, model)
    return model


def audit_asr_handoff(best, handoff, package, registry):
    asr = best["asr"]
    matches = [m for m in handoff["models"] if m["id"] == asr["handoff_id"]]
    if len(matches) != 1:
        raise ValueError("Require one selected ASR handoff")
    model = matches[0]
    for name in ("model_path", "fp16_model_path"):
        path = Path(asr[name])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Use repository-relative checkpoint paths")
    if (
        model.get("kind") != "asr"
        or model["mlx_8bit"] != asr["model_path"]
        or model["fp16_merged"] != asr["fp16_model_path"]
        or model["base_model"] != asr["base_model"]
        or model["base_revision"] != asr["base_revision"]
        or model["train_run"] != asr["training_run"]
        or model["selected_checkpoint"] != asr["selected_checkpoint"]
        or model["sha256"]["mlx_8bit"]["model.safetensors"] != asr["model_sha256"]
        or registry["qwen3-asr"]["license"] != "Apache-2.0"
    ):
        raise ValueError("Training handoff differs from the selected BEST ASR")
    path = Path(asr["fp16_model_path"])
    verified = verify_checkpoint(path, package["asr"], converted=True)
    record = verified["manifest"]["conversion"]
    if (
        digest(path / "run.json") != model["sha256"]["fp16_run"]
        or record["files_sha256"] != model["sha256"]["fp16_merged"]
        or record["selected_checkpoint"] != asr["selected_checkpoint"]
        or verified["tensor_elements_conservative"] != model["asr_parameters"]
    ):
        raise ValueError("FP16 export differs from the training handoff")
    spec = {
        "best_asr": copy.deepcopy(asr),
        "directory": package["asr_directory"],
        "export_run_sha256": digest(path / "run.json"),
        "files_sha256": copy.deepcopy(record["files_sha256"]),
        "parameters": verified["tensor_elements_conservative"],
        "license": registry["qwen3-asr"]["license"],
    }
    asr_binding(best, {**package, "merged_checkpoints": {"asr": spec}})
    return spec
