"""Run main E5/fewshot0 smoke20 then audio152 with a shared hard-watchdog worker."""

import argparse
import copy
import json
import math
import sys
from pathlib import Path

import submission_entrypoint as entry
from cuda_exact_cache import ExactPrefixCudaAudioSample
from submission_runtime import HardWatchdog

from lifemate.run_io import atomic_json

ARMS = {"main-e5": 2048, "main-fs0": 0}


class PairedMainSample(ExactPrefixCudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.bank = self.config.get("fewshot_bank")
        if self.bank is None:
            raise ValueError("Main E5 comparison requires the pinned train-only bank")

    def __call__(self, row, publish):
        row = dict(row)
        budget = row.pop("_pair_fewshot_budget")
        if budget not in ARMS.values():
            raise ValueError("Only the two preregistered prompt arms are allowed")
        self.config["fewshot_token_budget"] = budget
        self.config["fewshot_bank"] = self.bank if budget else None
        result = super().__call__(row, publish)
        result["trace"]["pair_fewshot_token_budget"] = budget
        return result


class ArmWatchdog:
    """Keep the worker between arms; real hard timeouts still kill it immediately."""

    def __init__(self, shared, budget):
        self.shared, self.budget = shared, budget
        self.load_offset = len(shared.load_seconds)

    @property
    def load_seconds(self):
        return self.shared.load_seconds[self.load_offset :]

    def run(self, row, directory):
        return self.shared.run({**row, "_pair_fewshot_budget": self.budget}, directory)

    def close(self):
        # run_guarded_samples calls this between stages. HardWatchdog.run calls
        # its own real close on timeout, preserving SIGKILL and actual calls.
        pass


class SharedFactory:
    def __init__(self, factory=HardWatchdog):
        self.factory, self.worker, self.settings = factory, None, None

    def __call__(self, handler, settings):
        settings = copy.deepcopy(settings)
        budget = settings["config"]["fewshot_token_budget"]
        if budget not in ARMS.values():
            raise ValueError("Unregistered fewshot budget")
        settings["config"]["fewshot_token_budget"] = 2048
        if self.worker is None:
            self.settings = settings
            self.worker = self.factory(handler, settings)
        elif settings != self.settings:
            raise ValueError("Shared worker model, ASR, runtime or prompt changed")
        return ArmWatchdog(self.worker, budget)

    def close(self):
        if self.worker is not None:
            self.worker.close()


def check_summary(summary, samples, reference=None):
    if (
        summary["samples"] != samples
        or summary["execution_errors"]
        or summary["gpu_name"] != "Tesla T4"
        or summary["dtype"] != "float16"
        or summary["watchdog_seconds"] != 30
        or any(
            not math.isfinite(summary[k])
            for k in ("p50_seconds", "p95_seconds", "cuda_peak_observed_gib")
        )
    ):
        raise ValueError("Paired stage failed its operational/runtime gate")
    runtime = {
        k: summary[k]
        for k in (
            "gpu_name",
            "dtype",
            "torch_version",
            "cuda_version",
            "python_version",
            "packages",
            "attention_backend",
        )
    }
    if reference is not None and runtime != reference:
        raise ValueError("Paired stage runtime changed")
    return runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime-reference", type=Path, required=True)
    parser.add_argument("--smoke-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    shared = SharedFactory()
    old_argv = sys.argv
    old_config, old_factory, old_handler = (
        entry.runtime_config,
        entry.HardWatchdog,
        entry.CudaAudioSample,
    )
    reference = json.loads(args.runtime_reference.read_text())
    results = []
    try:
        entry.HardWatchdog, entry.CudaAudioSample = shared, PairedMainSample
        for phase, samples in [("smoke20", 20)] + (
            [] if args.smoke_only else [("audio152", 152)]
        ):
            for arm, budget in ARMS.items():
                # Validate the sealed control config first; declare the ablation
                # in run metadata and change only that budget in the worker.
                def config(value, budget=budget):
                    result = old_config(value)
                    if result["fewshot_token_budget"] != 2048:
                        raise ValueError("Expected the control's 2048-token E5 bank")
                    result["fewshot_token_budget"] = budget
                    return result

                entry.runtime_config = config
                output = args.output / (phase + "-" + arm + ".jsonl")
                sys.argv = [
                    "paired-main",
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
                    "--cuda-dtype",
                    "float16",
                ]
                entry.main()
                summary = json.loads(output.with_suffix(".summary.json").read_text())
                reference = check_summary(summary, samples, reference)
                results.append(
                    {
                        "phase": phase,
                        "arm": arm,
                        "fewshot_token_budget": budget,
                        "samples": samples,
                        "timeouts": summary["timeouts"],
                        "execution_errors": summary["execution_errors"],
                    }
                )
                atomic_json(
                    args.output / "progress.json",
                    {"stages": results, "runtime": reference},
                )
                print(json.dumps(results[-1]), flush=True)
    finally:
        shared.close()
        sys.argv = old_argv
        entry.runtime_config, entry.HardWatchdog, entry.CudaAudioSample = (
            old_config,
            old_factory,
            old_handler,
        )


if __name__ == "__main__":
    main()
