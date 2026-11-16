"""Run locked v11 retrieval arms with one model worker and real watchdog30."""

import argparse
import copy
import json
import sys
from pathlib import Path

import submission_entrypoint as entry
from cuda_exact_cache import ExactPrefixCudaAudioSample
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBackend, PolicyBank
from p11_mmr_quota import MMRQuotaBank
from p11_reverse_fewshot import ReverseBackend, ReverseBank
from paired_main_audio import check_summary
from submission_runtime import HardWatchdog

from lifemate import fewshot
from lifemate.run_io import atomic_json

CONTROL = "main-e5"
POLICIES = {
    "main-bm25": "bm25",
    "main-quota": "quota",
    "main-anchor": "anchor",
    "main-mmr-quota": "mmr_quota",
    "main-bm25-reverse": "bm25_reverse",
}


def validate_arms(arms):
    if not 1 <= len(arms) <= 3 or len(set(arms)) != len(arms):
        raise ValueError("Choose one to three unique Mac-qualified candidates")
    if any(arm not in POLICIES for arm in arms):
        raise ValueError("Unregistered retrieval candidate")
    return [CONTROL, *arms]


class RetrievalSample(ExactPrefixCudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        if self.config.get("fewshot_token_budget") != 2048:
            raise ValueError("Retrieval arms require the fixed2048 token budget")
        self.banks = {CONTROL: self.config["fewshot_bank"]}
        spec = settings["fewshot"]
        for arm in validate_arms(settings["retrieval_arms"])[1:]:
            if arm == "main-bm25":
                bank = DynamicBank(spec["directory"], spec["original_manifest"])
            elif arm == "main-mmr-quota":
                bank = MMRQuotaBank(spec["directory"], spec["original_manifest"])
            elif arm == "main-bm25-reverse":
                bank = ReverseBank(spec["directory"], spec["original_manifest"])
            else:
                bank = PolicyBank(
                    spec["directory"],
                    spec["original_manifest"],
                    policy=POLICIES[arm],
                    calibration=settings.get("retrieval_calibration"),
                )
            self.banks[arm] = bank

    def __call__(self, row, publish):
        row = dict(row)
        arm = row.pop("_retrieval_arm")
        if arm not in self.banks:
            raise ValueError("Unregistered retrieval arm in worker")
        old_bank = self.config["fewshot_bank"]
        old_backend = fewshot.FewShotBackend
        try:
            self.config["fewshot_bank"] = self.banks[arm]
            if arm in {"main-quota", "main-anchor"}:
                fewshot.FewShotBackend = PolicyBackend
            elif arm == "main-bm25-reverse":
                fewshot.FewShotBackend = ReverseBackend
            else:
                fewshot.FewShotBackend = old_backend
            result = super().__call__(row, publish)
            result["trace"]["retrieval_arm"] = arm
            result["trace"]["retrieval_pin"] = self.banks[arm].pin
            return result
        finally:
            self.config["fewshot_bank"] = old_bank
            fewshot.FewShotBackend = old_backend


class ArmWatchdog:
    def __init__(self, shared, arm):
        self.shared, self.arm = shared, arm
        self.load_offset = len(shared.load_seconds)

    @property
    def load_seconds(self):
        return self.shared.load_seconds[self.load_offset :]

    def run(self, row, directory):
        return self.shared.run({**row, "_retrieval_arm": self.arm}, directory)

    def close(self):
        pass  # Only the parent closes between arms; hard timeouts still SIGKILL.


class SharedFactory:
    def __init__(self, arms, calibration=None, factory=HardWatchdog):
        self.arms = validate_arms(arms)
        self.calibration, self.factory = calibration, factory
        self.arm = CONTROL
        self.worker, self.settings = None, None

    def __call__(self, handler, settings):
        if self.arm not in self.arms:
            raise ValueError("Arm is outside the fixed comparison")
        settings = copy.deepcopy(settings)
        settings["retrieval_arms"] = self.arms[1:]
        settings["retrieval_calibration"] = self.calibration
        if self.worker is None:
            self.settings = settings
            self.worker = self.factory(handler, settings)
        elif settings != self.settings:
            raise ValueError("Shared worker source/model/ASR/runtime changed")
        return ArmWatchdog(self.worker, self.arm)

    def close(self):
        if self.worker is not None:
            self.worker.close(final=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "bundle", "output", "runtime-reference"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--arm", action="append", choices=list(POLICIES), required=True)
    parser.add_argument("--calibration", type=Path)
    parser.add_argument("--smoke-only", action="store_true")
    args = parser.parse_args()
    arms = validate_arms(args.arm)
    package = args.package.resolve()
    if "main-quota" in arms and args.calibration is None:
        parser.error("Quota requires its sealed label-free calibration")
    if args.calibration is not None:
        calibration = args.calibration.resolve()
        if not calibration.is_relative_to(package):
            parser.error("Calibration must be inside the verified package")
        meta = entry.verify_package(package)
        from cuda_latency import digest

        relative = str(calibration.relative_to(package))
        if meta["files_sha256"].get(relative) != digest(calibration):
            parser.error("Calibration is not sealed in the package")
    args.output.mkdir(parents=True, exist_ok=False)
    shared = SharedFactory(
        args.arm, str(args.calibration.resolve()) if args.calibration else None
    )
    previous = sys.argv, entry.HardWatchdog, entry.CudaAudioSample
    reference = json.loads(args.runtime_reference.read_text())
    samples = 2 if args.smoke_only else 152
    results = []
    try:
        entry.HardWatchdog, entry.CudaAudioSample = shared, RetrievalSample
        for arm in arms:
            shared.arm = arm
            output = args.output / (f"audio{samples}-" + arm + ".jsonl")
            sys.argv = [
                "paired-retrieval",
                "--package",
                str(args.package),
                "--input",
                str(args.bundle / "data"),
                "--split",
                "train",
                "--dev-a-bundle",
                str(args.bundle),
                "--dev-a-limit",
                str(samples),
                "--output",
                str(output),
                "--cuda-attention",
                "memory-efficient",
            ]
            entry.main()
            summary = json.loads(output.with_suffix(".summary.json").read_text())
            reference = check_summary(summary, samples, reference)
            results.append(
                {
                    "arm": arm,
                    "samples": samples,
                    "timeouts": summary["timeouts"],
                    "execution_errors": summary["execution_errors"],
                }
            )
            atomic_json(
                args.output / "progress.json",
                {
                    "stages": results,
                    "runtime": reference,
                    "arms": arms,
                    "smoke_only": args.smoke_only,
                    "shared_model_worker": True,
                },
            )
            print(json.dumps(results[-1]), flush=True)
    finally:
        shared.close()
        sys.argv, entry.HardWatchdog, entry.CudaAudioSample = previous


if __name__ == "__main__":
    main()
