"""Gold-only paired fast-FT prompt audit on independent original-train sources."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import time
from pathlib import Path

from cuda_latency import digest
from export_selected_llm_lora import verify_base
from kaggle_inputs import verify_files
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples

from lifemate.data import read_jsonl
from lifemate.fewshot import FewShotBank
from lifemate.run_io import RunStore, atomic_json

ARMS = ("best-e5", "fewshot0")


def validate_rows(rows, ids):
    if len(ids) != 150 or len(set(ids)) != 150:
        raise ValueError("Require the frozen heldout150")
    if [r["id"] for r in rows] != ids:
        raise ValueError("Missing, duplicate or reordered heldout input")

    def forbidden(value, path=()):
        if isinstance(value, dict):
            observed = path[:5] == (
                "history",
                "[]",
                "tool_calls",
                "[]",
                "arguments",
            ) or path[:4] == ("history", "[]", "tool_results", "[]")
            return (
                "final_state" in value
                or ("label" in value and not observed)
                or any(forbidden(v, (*path, k)) for k, v in value.items())
            )
        if isinstance(value, list):
            return any(forbidden(v, (*path, "[]")) for v in value)
        return False

    if any(
        set(r) != {"id", "audio", "audio_text", "context", "history"} or forbidden(r)
        for r in rows
    ):
        raise ValueError("Agent inputs must contain no supervision")


def verify_input(bundle):
    config = json.loads((bundle / "config.json").read_text())
    heldout = json.loads((bundle / "heldout.json").read_text())
    original = json.loads((bundle / "original.json").read_text())
    ids = heldout["ids"]
    if (
        config["partition"] != "train-heldout-agent"
        or heldout["overlap"] != 0
        or heldout["original_manifest_sha256"] != digest(bundle / "original.json")
        or not set(ids) <= set(original["partitions"]["train"])
        or heldout["ids_sha256"] != hashlib.sha256("\n".join(ids).encode()).hexdigest()
    ):
        raise ValueError("Independent train-heldout provenance differs")
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    validate_rows(rows, ids)
    bank = FewShotBank(bundle / "fewshot", bundle / "original.json")
    if set(ids) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout overlaps few-shot sources")
    record = json.loads((bundle / "training-run.json").read_text())
    if digest(bundle / "training-run.json") != config["training_run_sha256"]:
        raise ValueError("Training result provenance differs")
    if record["status"] != "complete" or not record["progress"]["finished"]:
        raise ValueError("Use an epoch-complete heldout-selected adapter")
    if bank.pin != record["provenance"]["config"]["training_renderer"]["bank"]:
        raise ValueError("E5 differs from the actual training renderer")
    for name, expected in config["adapter_sha256"].items():
        if Path(name).name != name or digest(bundle / "adapter" / name) != expected:
            raise ValueError("Selected adapter bytes differ")
    return config


class ResearchSample(CudaSubmissionSample):
    def __init__(self, settings):
        # Same single-T4 placement for both arms within a T4x2 allocation.
        os.environ["CUDA_VISIBLE_DEVICES"] = "0"
        bundle = Path(settings["bundle"])
        try:
            super().__init__(settings)
            import torch
            from peft import PeftModel, get_peft_model_state_dict
            from safetensors.torch import load_file

            from lifemate.cuda_cache import CudaPrefixCache

            base_count = self.tensor_count
            self.backend.model = PeftModel.from_pretrained(
                self.backend.model,
                bundle / "adapter",
                is_trainable=False,
                autocast_adapter_dtype=False,
                local_files_only=True,
            ).eval()
            stored = load_file(str(bundle / "adapter/adapter_model.safetensors"))
            loaded = get_peft_model_state_dict(self.backend.model)
            if stored.keys() != loaded.keys() or any(
                not torch.equal(stored[k].to(v.dtype), v.detach().cpu())
                for k, v in loaded.items()
            ):
                raise ValueError(
                    "Loaded adapter differs after declared dtype conversion"
                )
            record = json.loads((bundle / "training-run.json").read_text())
            self.tensor_count = sum(p.numel() for p in self.backend.model.parameters())
            registry = json.loads((bundle / "models.json").read_text())
            if (
                self.tensor_count != base_count + record["adapter_parameters"]
                or self.tensor_count >= 5_000_000_000
                or self.tensor_count + registry["qwen3-asr"]["base_parameter_count"]
                >= 6_000_000_000
                or any(p.device.type != "cuda" for p in self.backend.model.parameters())
            ):
                raise ValueError("CUDA placement or tensor budget mismatch")
            self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
            for count in (64, 1024, 4096):
                self.backend.complete(
                    [{"role": "user", "content": "0 " * count}],
                    max_tokens=2,
                    deadline=time.monotonic() + 240,
                )
            self.backend.start_sample()
        except BaseException as exc:
            # A startup failure must remain inspectable when the worker exits.
            atomic_json(
                Path(settings["startup_error"]),
                {"error": type(exc).__name__, "message": str(exc)},
            )
            raise


def infer(args):
    verify_files(args.bundle, "research-manifest.json")
    config = verify_input(args.bundle)
    if args.output.exists():
        raise ValueError("Preserve previous paired outputs")
    if not Path("/kaggle").is_dir():
        raise ValueError("Model inference is authorized only on Kaggle")
    import torch

    gpu = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    if gpu != ["Tesla T4", "Tesla T4"]:
        raise ValueError("Require the paired T4x2 runtime")
    training = json.loads((args.bundle / "training-run.json").read_text())
    registry = json.loads((args.bundle / "models.json").read_text())
    verify_base(args.model, training, registry["qwen3.5-4b"])
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    rows = read_jsonl(args.bundle / "data/train/train.jsonl")
    if args.smoke:
        rows = rows[:2]
    ids = [r["id"] for r in rows]
    args.output.mkdir(parents=True)
    record = {
        "status": "running",
        "platform": "kaggle",
        "partition": "train-heldout-agent",
        "input_mode": "gold",
        "gpu": gpu,
        "gpu_count_used": 1,
        "dtype": "torch.float16",
        "smoke": args.smoke,
        "samples": len(rows),
        "completed_arms": [],
        "input_manifest_sha256": digest(args.bundle / "research-manifest.json"),
        "heldout_sha256": digest(args.bundle / "heldout.json"),
        "adapter_sha256": config["adapter_sha256"],
        "packages": {
            n: importlib.metadata.version(n)
            for n in ("torch", "transformers", "peft", "tokenizers")
        },
        "runtime_config": config["runtime"],
        "control_package_sha256": config["control_package_sha256"],
        "cuda_prefix_cache_exact_boundary": True,
        "warmup": "Same synthetic gold warmup for both arms; ASR absent",
        "artifacts_sha256": {},
    }
    atomic_json(args.output / "run.json", record)
    for arm in ARMS:
        output = args.output / (arm + ".jsonl")
        settings = {
            "root": str(args.bundle / "data"),
            "model": str(args.model),
            "bundle": str(args.bundle),
            "config": dict(config["runtime"]),
            "initial_state_hashes": config["initial_state_hashes"],
            "startup_error": str(args.output / (arm + "-startup-error.json")),
        }
        if arm == "best-e5":
            settings["fewshot"] = {
                "directory": str(args.bundle / "fewshot"),
                "original_manifest": str(args.bundle / "original.json"),
            }
        meta = {
            "mode": "gold-transcript-train-diagnostic",
            "samples": len(rows),
            "config": {"split": "train", "arm": arm, **config["runtime"]},
            "dataset_sha256": digest(args.bundle / "data/train/train.jsonl"),
            "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
            "manifest_sha256": record["heldout_sha256"],
            "source_sha256": record["input_manifest_sha256"],
            "models": config["adapter_sha256"],
            "transcripts_sha256": None,
        }
        watchdog = HardWatchdog(ResearchSample, settings)
        with RunStore(output, meta, ids, resume=False) as store:
            run_guarded_samples(
                rows, store, watchdog, output.with_suffix(".watchdog"), check_first=2
            )
            store.update_metadata(
                {"status": "complete", "model_load_seconds": watchdog.load_seconds}
            )
        for path in (
            output,
            output.with_suffix(".traces.jsonl"),
            output.with_suffix(".run.json"),
        ):
            record["artifacts_sha256"][path.name] = digest(path)
        record["completed_arms"].append(arm)
        atomic_json(args.output / "run.json", record)
    record["status"] = "complete"
    atomic_json(args.output / "run.json", record)
    print(json.dumps({k: record[k] for k in ("status", "samples", "completed_arms")}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--smoke", action="store_true")
    infer(p.parse_args())
