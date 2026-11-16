"""Run one explicitly selected retrieval arm through the measured P3 worker."""

import argparse
import json
import sys
from pathlib import Path

import submission_entrypoint as entry
from cuda_latency import digest
from paired_retrieval_audio import (
    POLICIES,
    RetrievalSample,
    SharedFactory,
    validate_arms,
)


def selected_policy(package, arm):
    """Only deploy a policy shipped with this immutable comparison package."""
    package = Path(package).resolve()
    meta = entry.verify_package(package)
    arms = meta.get("retrieval_arms", [])
    if (
        not arms
        or arms != validate_arms(arms[1:])
        or arm not in POLICIES
        or arm not in arms
    ):
        raise ValueError("Selected retrieval arm is outside the frozen package")
    calibration = None
    if arm == "main-quota":
        calibration = package / "configs/retrieval-policy.json"
        if (
            not calibration.is_file()
            or not calibration.resolve().is_relative_to(package)
            or meta["files_sha256"].get("configs/retrieval-policy.json")
            != digest(calibration)
        ):
            raise ValueError("Quota calibration is absent or differs from the package")
        config = json.loads(calibration.read_text())
        if config.get("partition") != "train-heldout":
            raise ValueError("Quota calibration must come from train-heldout")
    return str(calibration) if calibration else None


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--retrieval-arm", choices=list(POLICIES), required=True)
    args, remainder = parser.parse_known_args()
    package_parser = argparse.ArgumentParser(add_help=False)
    package_parser.add_argument("--package", type=Path, required=True)
    package_args, _ = package_parser.parse_known_args(remainder)
    calibration = selected_policy(package_args.package, args.retrieval_arm)
    shared = SharedFactory([args.retrieval_arm], calibration)
    shared.arm = args.retrieval_arm
    previous = sys.argv, entry.HardWatchdog, entry.CudaAudioSample
    try:
        sys.argv = [sys.argv[0], *remainder]
        entry.HardWatchdog, entry.CudaAudioSample = shared, RetrievalSample
        entry.main()
    finally:
        try:
            shared.close()
        finally:
            sys.argv, entry.HardWatchdog, entry.CudaAudioSample = previous


if __name__ == "__main__":
    main()
