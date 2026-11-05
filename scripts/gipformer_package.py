"""Sealed native-ASR identity and actual inference provenance for G1."""

from pathlib import Path

from lifemate.gipformer_runtime import PARAMETERS, digest, verify_export

MANIFEST_SHA256 = "78f15a97203d06db55839497a0f3d8f38ffadad70976eade601e44b494106f02"
MODEL_SPEC = {
    "repo_id": "g-group-ai-lab/gipformer1.5-68M-rnnt",
    "revision": "dd9227dcd8705c13f33bdbe59728d546ab94480f",
    "base_parameter_count": PARAMETERS,
}
NATIVE_SPEC = {
    "manifest_sha256": MANIFEST_SHA256,
    "kernel_source": "gianghuongtruong/notebook-zaic26-asr-gipformer15-ft/3",
    "selected_epoch": 2,
}


def verify_spec(package):
    if (
        package.get("asr_backend") != "gipformer"
        or package.get("asr") != MODEL_SPEC
        or package.get("native_asr") != NATIVE_SPEC
        or "asr" in package.get("merged_checkpoints", {})
    ):
        raise ValueError("Native ASR requires the exact audited v3 identity")


def checkpoint_provenance(directory, package):
    verify_spec(package)
    record = verify_export(directory, MANIFEST_SHA256)
    return {
        "backend": "gipformer",
        "manifest": {**MODEL_SPEC, "native_export": record, **NATIVE_SPEC},
        "tensor_elements_conservative": PARAMETERS,
        "files_sha256": {
            **record["files_sha256"],
            "ASR_RUNTIME.json": digest(Path(directory) / "ASR_RUNTIME.json"),
        },
    }


def worker_settings(package, python, icefall):
    if package.get("asr_backend", "qwen") == "qwen":
        if python is not None or icefall is not None:
            raise ValueError("Native runtime options cannot be attached to ASR2")
        return {}
    verify_spec(package)
    if not python or not icefall:
        raise ValueError("Gipformer requires its isolated Python and icefall source")
    # Python locates pyvenv.cfg relative to its invoked executable. Dereferencing
    # bin/python would bypass the isolated environment and its native libraries.
    python, icefall = Path(python).absolute(), Path(icefall).resolve()
    if (
        not python.is_file()
        or not (icefall / "egs/librispeech/ASR/zipformer/train.py").is_file()
    ):
        raise ValueError("Native ASR runtime is absent")
    return {
        "asr_backend": "gipformer",
        "gipformer_python": str(python),
        "gipformer_icefall": str(icefall),
        "gipformer_manifest_sha256": MANIFEST_SHA256,
    }
