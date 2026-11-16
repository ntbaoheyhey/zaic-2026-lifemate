"""Compare selected adapters on identical train-heldout tokens and CUDA runtime."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import sys
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def comparable(provenance):
    value = dict(provenance)
    value["config"] = {
        key: item
        for key, item in value["config"].items()
        if key not in {"job_id", "max_seq_length"}
    }
    value.pop("bundle")
    value["model_files"] = {
        key: item
        for key, item in value["model_files"].items()
        if key != "download-manifest.json"
    }
    return value


def verify_input(directory, bundle):
    directory, bundle = Path(directory).resolve(), Path(bundle).resolve()
    record = read(directory / "run.json")
    if record.get("kind") != "original-train-heldout-cuda-input":
        raise ValueError("Expected the prepared original-train comparison")
    expected = record["files_sha256"]
    actual = {
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != directory / "run.json"
    }
    if actual != set(expected):
        raise ValueError("Comparison inventory differs")
    for name, value in expected.items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or digest(path) != value:
            raise ValueError("Comparison bytes differ")
    candidates = record["candidates"]
    if not candidates or len({c["id"] for c in candidates}) != len(candidates):
        raise ValueError("Require distinct candidate IDs")
    reference = candidates[0]["provenance"]
    if digest(bundle / "manifest.json") != record["bundle_manifest_sha256"]:
        raise ValueError("Frozen runtime bundle differs")
    manifest = read(bundle / "manifest.json")
    if manifest != reference["bundle"]:
        raise ValueError("Reference training provenance differs")
    for name, value in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle) or digest(path) != value:
            raise ValueError("Frozen training runtime bytes differ")
    for candidate in candidates:
        provenance = candidate["provenance"]
        if comparable(provenance) != comparable(reference):
            raise ValueError("Candidate runtime or hyperparameters differ")
        files = {
            k: v
            for k, v in provenance["bundle"]["files_sha256"].items()
            if k != "config.json"
        }
        expected_files = {
            k: v for k, v in manifest["files_sha256"].items() if k != "config.json"
        }
        if files != expected_files or (
            provenance["bundle"]["original_split_sha256"]
            != manifest["original_split_sha256"]
        ):
            raise ValueError("Candidate training data or runtime source differs")
        if candidate["gpu"] != candidates[0]["gpu"]:
            raise ValueError("Candidate GPU types differ")
        checkpoint = (directory / candidate["adapter_dir"]).resolve()
        if not checkpoint.is_relative_to(directory):
            raise ValueError("Adapter path escapes comparison")
        for name in (
            "adapter_config.json",
            "adapter_model.safetensors",
            "progress.json",
        ):
            if digest(checkpoint / name) != candidate["checkpoint_sha256"][name]:
                raise ValueError("Selected adapter bytes differ")
    return record


def evaluate(args):
    if args.output.exists():
        raise ValueError("Use a fresh evaluation directory")
    record = verify_input(args.input, args.bundle)
    sys.path.insert(0, str(args.bundle.resolve()))
    # This is the immutable trainer from the actual Kaggle input, including FLA.
    import torch
    import train_lora_cuda as runtime
    from peft import (
        LoraConfig,
        TaskType,
        get_peft_model,
        get_peft_model_state_dict,
        set_peft_model_state_dict,
    )
    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModelForMultimodalLM, AutoTokenizer

    if (
        Path(runtime.__file__).resolve()
        != (args.bundle / "train_lora_cuda.py").resolve()
    ):
        raise ValueError("Wrong training runtime imported")
    reference = record["candidates"][0]
    provenance, config = reference["provenance"], reference["provenance"]["config"]
    if not torch.cuda.is_available() or torch.cuda.device_count() < 2:
        raise ValueError("The exact two-GPU CUDA runtime is required")
    actual = {
        "torch": torch.__version__,
        "packages": {
            name: importlib.metadata.version(name) for name in provenance["packages"]
        },
        "gpu_capabilities": [
            list(torch.cuda.get_device_capability(i)) for i in range(2)
        ],
    }
    if any(actual[k] != provenance[k] for k in actual) or any(
        torch.cuda.get_device_name(i) != reference["gpu"] for i in range(2)
    ):
        raise ValueError("CUDA GPU, dtype or versions differ from training")
    if provenance["dtype"] != "torch.float16" or provenance["gpu_count_used"] != 2:
        raise ValueError("Require the audited FP16 two-GPU training runtime")
    pin = read(args.model / "download-manifest.json")
    if any(pin.get(k) != config["model"][k] for k in ("repo_id", "revision")):
        raise ValueError("Model revision differs")
    for name, value in provenance["model_files"].items():
        if name != "download-manifest.json" and digest(args.model / name) != value:
            raise ValueError("Base model bytes differ from training")
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    dataset = runtime.load_completion_dataset(
        args.input / "train-heldout.jsonl",
        tokenizer,
        args.input / "partition.json",
        args.input / "original-train-only.json",
        "train-heldout",
        record["max_seq_length"],
    )
    if len(dataset) != record["examples"] or dataset.dropped_long:
        raise ValueError("Common heldout filtering differs")
    rows = list(dataset)
    if args.limit:
        rows = rows[: args.limit]
    processed = [dataset.process(row) for row in rows]
    token_hash = hashlib.sha256(json.dumps(processed).encode()).hexdigest()
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    dtype, device = torch.float16, torch.device("cuda:0")
    hf_config = AutoConfig.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    if hf_config.model_type != "qwen3_5":
        raise ValueError("Require the pinned Qwen3.5 base")
    loading = runtime.configure_training_attention(config["cuda_attention"])
    if runtime.quantization_mode(config) != "nf4":
        raise ValueError("Require the original NF4 training base")
    from transformers import BitsAndBytesConfig

    loading["quantization_config"] = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=dtype,
        bnb_4bit_use_double_quant=False,
    )
    loading["device_map"] = runtime.layer_device_map(
        hf_config.text_config.num_hidden_layers, 2
    )
    base = AutoModelForMultimodalLM.from_pretrained(
        args.model,
        dtype=dtype,
        local_files_only=True,
        trust_remote_code=False,
        **loading,
    )
    base_count = runtime.logical_parameter_count(base.parameters())
    if (
        not getattr(base, "is_loaded_in_4bit", False)
        or base_count != config["expected_base_parameters"]
    ):
        raise ValueError("Real base tensor count differs")
    adapter_count = config["expected_adapter_parameters"]
    if (
        base_count + adapter_count >= 5_000_000_000
        or base_count + adapter_count + config["asr_declared_parameters"]
        >= 6_000_000_000
    ):
        raise ValueError("Actual CUDA tensor budget exceeds the inference limit")
    modules = runtime.selected_modules(
        [
            name
            for name, layer in base.named_modules()
            if isinstance(layer, torch.nn.Linear)
        ],
        config["lora"]["keys"],
        hf_config.text_config.num_hidden_layers,
        config["num_layers"],
    )
    if len(modules) != config["expected_modules"]:
        raise ValueError("Adapter module inventory differs")
    model = get_peft_model(
        base,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=config["lora"]["rank"],
            lora_alpha=config["lora"]["alpha"],
            lora_dropout=config["lora"]["dropout"],
            target_modules=modules,
            bias="none",
        ),
    )
    model.config.use_cache = False
    model.eval()
    args.output.mkdir(parents=True)
    run = {
        "status": "running",
        "platform": "kaggle",
        "input_sha256": digest(args.input / "run.json"),
        "runtime": actual,
        "dtype": str(dtype),
        "gpu_names": [torch.cuda.get_device_name(i) for i in range(2)],
        "base_parameters": base_count,
        "adapter_parameters": adapter_count,
        "processed_tokens_sha256": token_hash,
        "examples": len(processed),
        "completion_tokens": sum(len(tokens) - offset for tokens, offset in processed),
        "quality_measured": False,
        "latency_measured": False,
    }
    write(args.output / "run.json", run)
    results = []
    for candidate in record["candidates"]:
        stored = load_file(
            str(args.input / candidate["adapter_dir"] / "adapter_model.safetensors")
        )
        if (
            sum(t.numel() for t in stored.values())
            != config["expected_adapter_parameters"]
        ):
            raise ValueError("Real adapter tensor count differs")
        set_peft_model_state_dict(model, stored)
        loaded = get_peft_model_state_dict(model)
        if stored.keys() != loaded.keys() or any(
            not torch.equal(stored[k], loaded[k].detach().cpu()) for k in stored
        ):
            raise ValueError("Adapter was not loaded exactly")
        loss = runtime.evaluate(model, processed, device, dtype)
        if not math.isfinite(loss):
            raise ValueError("Nonfinite heldout loss")
        result = {
            "id": candidate["id"],
            "checkpoint": candidate["checkpoint"],
            "loss": loss,
        }
        results.append(result)
        print(json.dumps(result), flush=True)
    run.update(status="complete", results=results, smoke=bool(args.limit))
    write(args.output / "run.json", run)
    write(args.output / "summary.json", run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("input", "bundle", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("Smoke limit must be positive")
    evaluate(args)
