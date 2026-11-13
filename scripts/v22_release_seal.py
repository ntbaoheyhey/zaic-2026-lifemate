"""Seal the exact CUDA-qualified inference files with their training reproduction."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from v20_g1_evaluate import verify_files
from v22_release_reproduction import digest, verify

from lifemate.run_io import atomic_bytes, atomic_json


def qualification(release, original_bytes, parity):
    original = json.loads(original_bytes)
    if release.get("status") != "qualification":
        raise ValueError("Only an unsealed qualification can be sealed")
    if (
        original.get("status") != "qualification"
        or original.get("format") != "v22-offline"
        or parity.get("release_sha256") != hashlib.sha256(original_bytes).hexdigest()
        or parity.get("status") != "PASS"
        or parity.get("samples") != 20
        or parity.get("reference_asr_mode") != "sample-batched"
        or parity.get("offline_socket_guard") is not True
    ):
        raise ValueError("Require the exact passed CUDA public20 qualification")
    exact, prefixes = parity.get("exact"), parity.get("timeout_prefixes")
    differences = parity.get("differences")
    if (
        type(exact) is not int
        or type(prefixes) is not int
        or not 0 <= exact <= 20
        or not 0 <= prefixes <= 20
        or exact + prefixes != 20
        or not isinstance(differences, list)
        or len(differences) != prefixes
        or any(d.get("allowed_timeout_prefix") is not True for d in differences)
    ):
        raise ValueError("Every parity difference must be an explained timeout prefix")
    # Attaching the training snapshots changes only their pins and manifest record.
    excluded = {"source_sha256", "training_reproduction"}
    if {k: v for k, v in release.items() if k not in excluded} != {
        k: v for k, v in original.items() if k not in excluded
    }:
        raise ValueError(
            "Inference configuration or models changed after qualification"
        )
    for record in (original, release):
        if not record.get("source_sha256"):
            raise ValueError("Require the qualified source file hashes")
    inference = lambda record: {
        k: v
        for k, v in record["source_sha256"].items()
        if not k.startswith("training_code/")
    }
    if inference(release) != inference(original):
        raise ValueError("Inference source changed after qualification")
    return original


def verify_payload(directory):
    """Use the frozen entrypoint itself, without loading either neural model."""
    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from v22_release_entrypoint import verify_release; "
                "verify_release(sys.argv[1], qualification_only=True)"
            ),
            str(directory),
        ],
        cwd=directory,
        env=dict(
            os.environ,
            PYTHONPATH=os.pathsep.join(
                str(directory / name) for name in ("package/scripts", "package/src")
            ),
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            PYTHONDONTWRITEBYTECODE="1",
        ),
        check=True,
    )


def seal(directory, original_path, parity_path):
    directory = Path(directory).resolve()
    original_bytes, parity_bytes = (
        Path(p).read_bytes() for p in (original_path, parity_path)
    )
    parity = json.loads(parity_bytes)
    release = json.loads((directory / "release.json").read_text())
    qualification(release, original_bytes, parity)
    # Verify all bytes before executing the frozen verifier or changing the state.
    verify_files(directory, release["source_sha256"])
    verify(directory, release)
    verify_payload(directory)
    evidence = {
        "qualification/release.json": original_bytes,
        "qualification/parity.json": parity_bytes,
    }
    for name, data in evidence.items():
        path = directory / name
        if path.exists() and path.read_bytes() != data:
            raise ValueError("Never replace different qualification evidence")
    for name, data in evidence.items():
        path = directory / name
        atomic_bytes(path, data)
        release["source_sha256"][name] = digest(path)
    release.update(
        status="sealed",
        qualification={
            "release": "qualification/release.json",
            "parity": "qualification/parity.json",
            "samples": 20,
            "exact": parity["exact"],
            "timeout_prefixes": parity["timeout_prefixes"],
        },
    )
    atomic_json(directory / "release.json", release)
    return {
        "status": "sealed",
        "release_sha256": digest(directory / "release.json"),
        "qualification": release["qualification"],
        "docker_built": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--qualified-release", type=Path, required=True)
    parser.add_argument("--parity", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(seal(args.release, args.qualified_release, args.parity)))


if __name__ == "__main__":
    main()
