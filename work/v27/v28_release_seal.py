"""Seal full634 qualification while keeping all per-sample evidence outside the image."""

import argparse
import hashlib
import json
from pathlib import Path

from v20_g1_evaluate import verify_files
from v22_release_reproduction import digest, verify
from v22_release_seal import verify_payload

from lifemate.run_io import atomic_bytes, atomic_json
from v28_parity_contract import valid_p50


def qualification(release, original_bytes, parity):
    original = json.loads(original_bytes)
    release_sha = hashlib.sha256(original_bytes).hexdigest()
    if (release.get("status") != "qualification"
            or original.get("status") != "qualification"
            or original.get("format") != "v22-offline"
            or original.get("qualification_panel", {}).get("format") != "v24-public634"
            or parity.get("format") != "v28-full634-parity"
            or parity.get("status") != "PASS"
            or parity.get("qualified_release_sha256") != release_sha
            or parity.get("source_commit") != original.get("source_commit")
            or parity.get("runtime_binding", {}).get("release_sha256") != release_sha
            or parity.get("runtime_binding", {}).get("status") != "PASS"
            or parity.get("runtime_binding", {}).get("gpu_measurement") is not True):
        raise ValueError("Require frozen-source full634 GPU qualification")
    p50, p30, notebook = (parity.get(key, {}) for key in ("p50", "p30", "notebook"))
    if (not valid_p50(parity)
            or p30.get("samples") != 634 or p30.get("production_evidence_pass") is not True
            or p30.get("unexpected") != [] or p30.get("production_evidence_issues") != []
            or type(p30.get("identical")) is not int
            or not isinstance(p30.get("deadline_prefixes"), list)
            or p30["identical"] + len(p30["deadline_prefixes"]) != 634
            or notebook.get("samples") != 317 or notebook.get("predictions_identical") != 317
            or notebook.get("all_predictions_identical") is not True
            or notebook.get("full_shard_verified") is not True
            or parity.get("notebook_execution", {}).get("cells_executed") != 4
            or parity.get("notebook_execution", {}).get("all_cells_unchanged") is not True):
        raise ValueError("Unexplained, incomplete or unmeasured parity cannot be sealed")
    pins = parity.get("files_sha256", {})
    if pins.get("reference") != original.get("reference_public_sha256") or not pins.get("reference"):
        raise ValueError("Qualification reference differs from the scored file")
    kit = parity.get("kit_validation", {})
    for name in ("p50", "p30", "notebook"):
        if (kit.get(name, {}).get("exit_code") != 0 or not pins.get(name)
                or kit[name].get("prediction_sha256") != pins[name]):
            raise ValueError("Require kit validation of the exact qualified output")
    ignored = {"source_sha256", "training_reproduction"}
    if {k: v for k, v in release.items() if k not in ignored} != {
        k: v for k, v in original.items() if k not in ignored
    }:
        raise ValueError("Inference models or configuration changed after qualification")
    inference = lambda record: {
        k: v for k, v in record.get("source_sha256", {}).items()
        if not k.startswith("training_code/")
    }
    if not inference(original) or inference(release) != inference(original):
        raise ValueError("Inference source changed after qualification")
    return original


def aggregate(parity, full_report_sha256):
    """Only aggregate measurements and hashes can enter the inference image."""
    return {
        "format": "v28-full634-parity-aggregate", "status": "PASS",
        "full_report_sha256": full_report_sha256,
        "qualified_release_sha256": parity["qualified_release_sha256"],
        "source_commit": parity["source_commit"],
        "samples": 634, "p50_identical": parity["p50"]["identical"],
        "p50_permitted_prefixes": parity["p50"]["permitted_hard_timeout_prefixes"],
        "p30_identical": parity["p30"]["identical"],
        "p30_deadline_prefixes": len(parity["p30"]["deadline_prefixes"]),
        "p30_unexplained": 0,
        "notebook_samples": 317, "notebook_predictions_identical": 317,
        "notebook_time_policy": "Independently measured milliseconds; not copied or required equal",
        "p50_t4_timing": parity["p50_t4_timing"],
        "p30_t4_timing": parity["p30"]["production_timing"],
        "rtx5090_timing_measured": False,
        "files_sha256": parity["files_sha256"],
    }


def seal(directory, original_path, parity_path):
    directory = Path(directory).resolve()
    original_bytes = Path(original_path).read_bytes()
    parity_bytes = Path(parity_path).read_bytes()
    parity = json.loads(parity_bytes)
    release = json.loads((directory / "release.json").read_text())
    qualification(release, original_bytes, parity)
    verify_files(directory, release["source_sha256"])
    verify(directory, release)
    verify_payload(directory)
    summary = aggregate(parity, hashlib.sha256(parity_bytes).hexdigest())
    evidence = {
        "qualification/release.json": original_bytes,
        "qualification/parity.json": (json.dumps(summary, indent=2) + "\n").encode(),
    }
    for name, raw in evidence.items():
        path = directory / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("Never replace different qualification evidence")
    for name, raw in evidence.items():
        path = directory / name
        atomic_bytes(path, raw)
        release["source_sha256"][name] = digest(path)
    release.update(status="sealed", qualification={
        "release": "qualification/release.json", "parity": "qualification/parity.json",
        "samples": 634, "p50_identical": parity["p50"]["identical"],
        "p50_permitted_prefixes": parity["p50"]["permitted_hard_timeout_prefixes"],
        "p30_deadline_prefixes": summary["p30_deadline_prefixes"],
        "notebook_predictions_identical": 317,
    })
    atomic_json(directory / "release.json", release)
    return {"status": "sealed", "release_sha256": digest(directory / "release.json"),
            "qualification": release["qualification"], "docker_built": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("release", "qualified-release", "parity"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(seal(args.release, args.qualified_release, args.parity)))


if __name__ == "__main__":
    main()
