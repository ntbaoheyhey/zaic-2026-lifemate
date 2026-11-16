"""Evaluate a pinned complete R2 adapter without exporting merged weights."""

import argparse
import copy
import hashlib
import importlib.metadata
import json
import re
import sys
from contextlib import ExitStack
from pathlib import Path

from cuda_audio import CudaAudioSample
from cuda_latency import digest
from export_selected_llm_lora import merge_verified
from submission_runtime import HardWatchdog
from v19_train_core import validate_completion
from wiseft_audio import interpolate

from lifemate.cuda_cache import CudaPrefixCache
from lifemate.run_io import atomic_json


def config_digest(config):
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def validate_adapter(adapter, config):
    expected = {
        "peft_type": "LORA",
        "bias": "none",
        "r": config["lora"]["rank"],
        "lora_alpha": config["lora"]["alpha"],
        "lora_dropout": config["lora"]["dropout"],
    }
    if any(adapter.get(k) != v for k, v in expected.items()) or any(
        adapter.get(k)
        for k in (
            "fan_in_fan_out",
            "use_dora",
            "use_rslora",
            "modules_to_save",
            "lora_bias",
            "rank_pattern",
            "alpha_pattern",
        )
    ):
        raise ValueError("R2 requires its original standard linear LoRA")
    modules = adapter.get("target_modules")
    if (
        not isinstance(modules, list)
        or not all(isinstance(m, str) for m in modules)
        or len(modules) != len(set(modules))
        or len(modules) != config["expected_modules"]
    ):
        raise ValueError("R2 adapter target inventory differs")
    layers = set()
    for name in modules:
        match = re.fullmatch(r"model\.language_model\.layers\.(\d+)\.(.+)", name)
        if not match or match[2] not in config["lora"]["keys"]:
            raise ValueError("Unexpected adapter target")
        layers.add(int(match[1]))
    if layers != set(range(config["num_layers"])):
        raise ValueError("R2 adapter must cover every language layer")


def verify_source(training, base, spec):
    """Check immutable receipts and bytes; never unpickle optimizer state."""
    training, base = Path(training), Path(base)
    run_path = training / "run.json"
    if digest(run_path) != spec["training_run_sha256"]:
        raise ValueError("Training run bytes changed")
    run = json.loads(run_path.read_text())
    config = run["provenance"]["config"]
    if config_digest(config) != spec["config_digest"]:
        raise ValueError("R2 recipe changed")
    if spec.get("evaluation_policy") == "v20-g0-r":
        from v20_train_core import validate_completed_r2

        validate_completed_r2(run, config)
    else:
        validate_completion(run, config)
    name = run["checkpoint"]
    if name != spec["checkpoint"] or not re.fullmatch(r"checkpoint-\d{6}-\d{6}", name):
        raise ValueError("Final checkpoint selection changed")
    checkpoint = training / name
    if digest(checkpoint / "progress.json") != spec["progress_sha256"]:
        raise ValueError("Final checkpoint receipt changed")
    saved = json.loads((checkpoint / "progress.json").read_text())
    if saved["provenance"] != run["provenance"] or saved["progress"] != run["progress"]:
        raise ValueError("Final checkpoint differs from complete run")
    for filename in ("adapter_config.json", "adapter_model.safetensors"):
        expected = spec["adapter_sha256"][filename]
        if (
            saved["files_sha256"][filename] != expected
            or digest(checkpoint / filename) != expected
        ):
            raise ValueError("Final adapter bytes changed")
    validate_adapter(
        json.loads((checkpoint / "adapter_config.json").read_text()), config
    )
    pins = run["provenance"]["base_sha256"]
    if pins != spec["base_sha256"] or not pins:
        raise ValueError("Original base pins changed")
    if {p.name for p in base.glob("*.safetensors")} != {
        n for n in pins if n.endswith(".safetensors")
    }:
        raise ValueError("Original base tensor inventory changed")
    for filename, expected in pins.items():
        if Path(filename).name != filename or digest(base / filename) != expected:
            raise ValueError("Original base bytes changed")
    return checkpoint, config, run["provenance"]


def mix_merged(model, base, alpha, chunk_elements=4 * 1024 * 1024):
    """Mix the FP16 merged endpoint with FP16 original weights in CPU chunks."""
    import torch
    from safetensors import safe_open

    if not 0 <= alpha <= 1 or chunk_elements < 1:
        raise ValueError("Invalid interpolation or chunk budget")
    with ExitStack() as stack, torch.no_grad():
        maps = {}
        for path in sorted(Path(base).glob("*.safetensors")):
            opened = stack.enter_context(safe_open(path, framework="pt", device="cpu"))
            for name in opened.keys():  # noqa: SIM118 -- safetensors is not a mapping
                if name in maps:
                    raise ValueError("Duplicate original tensor")
                maps[name] = opened
        parameters = dict(model.named_parameters())
        if not set(parameters) <= set(maps):
            raise ValueError("Original base lacks a loaded tensor")
        for name, parameter in parameters.items():
            original = maps[name].get_tensor(name)
            if original.shape != parameter.shape or parameter.dtype != torch.float16:
                raise ValueError("Original/merged tensor shape or dtype differs")
            if not parameter.is_contiguous():
                raise ValueError("Expected contiguous model parameters")
            target = parameter.view(-1)
            original = original.reshape(-1)
            for start in range(0, target.numel(), chunk_elements):
                part = slice(start, start + chunk_elements)
                value = interpolate(
                    original[part].to(torch.float16),
                    target[part].cpu(),
                    None,
                    (alpha, 0),
                )
                if not torch.isfinite(value).all():
                    raise ValueError("Nonfinite mixed tensor")
                target[part].copy_(value)


class R2AudioSample(CudaAudioSample):
    def __init__(self, settings):
        spec = settings["r2_spec"]
        checkpoint, config, provenance = verify_source(
            settings["r2_training"], settings["r2_base"], spec
        )
        alpha = spec["alpha"]
        allowed = (
            (0.35, 1.0)
            if spec.get("evaluation_policy") == "v20-g0-r"
            else (0.0, 0.15, 0.25, 0.35)
        )
        if alpha not in allowed:
            raise ValueError("Unregistered R2 interpolation")
        if settings.get("fewshot") or config["retrieval"] != "none":
            raise ValueError("R2 evaluation preserves native no-demo training")
        for name in ("torch", "transformers", "peft", "safetensors"):
            if (
                importlib.metadata.version(name).split("+")[0]
                != provenance["versions"][name].split("+")[0]
            ):
                raise ValueError("Pinned model runtime changed")
        settings = {**settings, "model": settings["r2_base"]}
        super().__init__(settings)
        if self.tensor_count != config["expected_base_parameters"]:
            raise ValueError("Original model parameter count changed")
        from peft import PeftModel

        model = PeftModel.from_pretrained(
            self.backend.model, checkpoint, is_trainable=False
        )
        merged, hashes = merge_verified(model, checkpoint, config["expected_modules"])
        mix_merged(merged, settings["r2_base"], alpha)
        self.backend.model = merged.eval()
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        from cuda_warmup import synthetic_warmup

        self.warmup_seconds = synthetic_warmup(self.backend, self.asr)
        self.reset_memory_peak()
        self.receipt = {
            "spec_digest": config_digest(spec),
            "alpha": alpha,
            "checkpoint": checkpoint.name,
            "merged_layer_sha256": hashes,
            "llm_parameters": self.tensor_count,
            "asr_parameters": self.asr_count,
            "retrieval": "none",
            "merged_weights_saved": False,
        }
        atomic_json(Path(settings["r2_receipt"]), self.receipt)
        self.receipt_digest = config_digest(self.receipt)

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"]["r2_receipt_digest"] = self.receipt_digest
        result["trace"]["r2_alpha"] = self.receipt["alpha"]
        result["trace"]["synthetic_warmup_seconds"] = self.warmup_seconds
        return result


class R2WatchdogFactory:
    def __init__(self, settings):
        self.settings = copy.deepcopy(settings)

    def __call__(self, handler, settings):
        if set(self.settings) & set(settings):
            raise ValueError("R2 settings overwrite inference invariants")
        if (
            Path(settings["model"]).resolve()
            != Path(self.settings["r2_base"]).resolve()
        ):
            raise ValueError("Audited package model must be the original R2 base")
        return HardWatchdog(R2AudioSample, {**settings, **self.settings}, startup=1200)


def main():
    """Run the A152 guard first; public evaluation is a separate gated job."""
    import submission_entrypoint as entry
    from wiseft_audio import run_panel

    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("package", "input", "dev-a-bundle", "training", "spec", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    package = entry.verify_package(args.package)
    if package.get("fewshot"):
        raise ValueError("R2 evaluation requires a no-demo package")
    base = (args.package / package["model_directory"]).resolve()
    if not base.is_relative_to(args.package.resolve()):
        raise ValueError("Original R2 base must stay inside the audited package")
    spec = json.loads(args.spec.read_text())
    verify_source(args.training, base, spec)
    if args.output.exists():
        raise ValueError("Use a fresh R2 A152 output directory")
    args.output.mkdir(parents=True)
    settings = {
        "r2_training": str(args.training),
        "r2_base": str(base),
        "r2_spec": spec,
        "r2_receipt": str(args.output / "adapter-receipt.json"),
    }
    atomic_json(args.output / "r2-spec.json", spec)
    previous = entry.HardWatchdog, sys.argv
    try:
        entry.HardWatchdog = R2WatchdogFactory(settings)
        run_panel(
            args.package,
            {
                "input": str(args.input),
                "split": "train",
                "bundle": str(args.dev_a_bundle),
            },
            args.output / "predictions.jsonl",
        )
    finally:
        entry.HardWatchdog, sys.argv = previous


if __name__ == "__main__":
    main()
