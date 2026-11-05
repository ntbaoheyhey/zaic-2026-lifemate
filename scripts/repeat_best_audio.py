"""Run one independently loaded, hash-pinned BEST MMR audio replicate."""

import argparse
import json
import sys
from pathlib import Path

import submission_entrypoint as entry
from cuda_latency import digest
from paired_main_audio import check_summary
from paired_retrieval_audio import RetrievalSample, SharedFactory

from lifemate.run_io import atomic_json

ARM = "main-mmr-quota"


def run_replicate(package, bundle, output, runtime_reference, expected_package):
    package, bundle, output = map(Path, (package, bundle, output))
    if digest(package / "package.json") != expected_package:
        raise ValueError("Frozen BEST package manifest changed")
    reference = json.loads(Path(runtime_reference).read_text())
    output.mkdir(parents=True, exist_ok=False)
    shared = SharedFactory([ARM])
    shared.arm = ARM
    previous = sys.argv, entry.HardWatchdog, entry.CudaAudioSample
    try:
        entry.HardWatchdog, entry.CudaAudioSample = shared, RetrievalSample
        prediction = output / "audio152-main-mmr-quota.jsonl"
        sys.argv = [
            "repeat-best-audio",
            "--package",
            str(package),
            "--input",
            str(bundle / "data"),
            "--split",
            "train",
            "--dev-a-bundle",
            str(bundle),
            "--dev-a-limit",
            "152",
            "--output",
            str(prediction),
            "--cuda-attention",
            "memory-efficient",
        ]
        entry.main()
        summary = json.loads(prediction.with_suffix(".summary.json").read_text())
        runtime = check_summary(summary, 152, reference)
        result = {
            "arm": ARM,
            "samples": 152,
            "runtime": runtime,
            "package_sha256": expected_package,
            "fresh_worker_per_replicate": True,
            "timeouts": summary["timeouts"],
            "execution_errors": summary["execution_errors"],
        }
        atomic_json(output / "progress.json", result)
        return result
    finally:
        try:
            shared.close()
        finally:
            sys.argv, entry.HardWatchdog, entry.CudaAudioSample = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "bundle", "output", "runtime-reference"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-package-sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            run_replicate(
                args.package,
                args.bundle,
                args.output,
                args.runtime_reference,
                args.expected_package_sha256,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
