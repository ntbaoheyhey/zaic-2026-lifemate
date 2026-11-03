"""Phase 2 training recovery derived from CUDA commit 529ba9a.

Efficient SDPA, explicit loss scaling, and resumable successful-update boundaries.
The shared CUDA trainer and its historical runs remain untouched.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import random
import re
import time
from pathlib import Path

from completion_dataset import load_completion_dataset
from p2_training_runtime import (
    advance_progress,
    configure_training_attention,
    validated_initial_scale,
)


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def digest(path):
    with Path(path).open("rb") as handle:
        h = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def verify_bundle(path):
    path = Path(path).resolve()
    manifest = read(path / "manifest.json")
    for name, expected in manifest["files_sha256"].items():
        file = (path / name).resolve()
        if not file.is_relative_to(path) or digest(file) != expected:
            raise ValueError("Training bundle hash mismatch")
    actual = {
        str(p.relative_to(path))
        for p in path.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != path / "manifest.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Unlisted files in training bundle")
    config = read(path / "config.json")
    if not config["g3_passed"] or config["controller"] != "native":
        raise ValueError("Only audited native training data is accepted")
    return manifest, config


def selected_modules(names, keys, total_layers, num_layers):
    if not 0 < num_layers <= total_layers:
        raise ValueError("Invalid number of final LoRA layers")
    result = []
    for name in names:
        match = re.fullmatch(r"(?:.*\.)?layers\.(\d+)\.(.+)", name)
        if (
            match
            and total_layers - num_layers <= int(match[1]) < total_layers
            and match[2] in keys
        ):
            result.append(name)
    if not result:
        raise ValueError("No audited LoRA projection matched")
    return sorted(result)


def lr_at(step, total, peak):
    if not 0 <= step < total:
        raise ValueError("Optimizer step outside the one-epoch schedule")
    warmup = max(1, math.ceil(total * 0.05))
    if step < warmup:
        return peak * (step + 1) / warmup
    return (
        peak
        * 0.5
        * (1 + math.cos(math.pi * (step - warmup) / max(1, total - warmup - 1)))
    )


def layer_device_map(total_layers, gpu_count):
    """Disjoint module map; overlapping root keys give child hooks the wrong GPU."""
    if gpu_count != 2 or total_layers < 2:
        raise ValueError("The audited model-parallel layout requires two GPUs")
    return {
        "model.visual": 0,
        "model.language_model.embed_tokens": 0,
        "model.language_model.rotary_emb": 0,
        "lm_head": 0,
        "model.language_model.norm": 1,
        **{
            f"model.language_model.layers.{i}": int(i >= total_layers // 2)
            for i in range(total_layers)
        },
    }


def logical_parameter_count(parameters):
    """Count original tensor shapes, including parameters packed into NF4 bytes."""
    count = 0
    for parameter in parameters:
        state = getattr(parameter, "quant_state", None)
        if state is not None:
            if state.quant_type != "nf4" or not state.shape or min(state.shape) <= 0:
                raise ValueError("Unsupported or incomplete quantized tensor metadata")
            count += math.prod(state.shape)
        elif type(parameter).__name__ == "Params4bit":
            raise ValueError("Quantized tensor has no original shape metadata")
        else:
            count += parameter.numel()
    return count


def quantization_mode(config):
    mode = config.get("base_quantization", "none")
    if mode not in {"none", "nf4"}:
        raise ValueError("Only the explicit NF4 OOM rung is supported")
    if mode == "nf4" and (
        config.get("bitsandbytes_version") != "0.50.2"
        or config.get("max_seq_length") != 6144
        or config.get("cuda_placement") != "two-gpu-layer-split"
        or not config.get("expected_base_parameters")
    ):
        raise ValueError(
            "NF4 requires the pinned library and unchanged second-rung layout"
        )
    return mode


def completion_loss(model, tokens, offset):
    """Only compute the large vocabulary head at causal completion positions."""
    import torch
    from torch.nn import functional as F

    if tokens.ndim != 1 or not 0 < offset < tokens.numel():
        raise ValueError("One unpadded prompt/completion sequence is required")
    count = tokens.numel() - offset
    output = model(
        input_ids=tokens[:-1].unsqueeze(0), use_cache=False, logits_to_keep=count
    )
    if output.logits.shape[:2] != (1, count):
        raise ValueError("Model does not honor completion-only logits selection")
    loss = F.cross_entropy(
        output.logits.float().reshape(-1, output.logits.shape[-1]),
        tokens[offset:].to(output.logits.device),
    )
    if not torch.isfinite(loss):
        raise ValueError("Nonfinite completion loss")
    return loss, count


def evaluate(model, dataset, device, dtype):
    import torch

    was_training = model.training
    model.eval()
    total, count = 0.0, 0
    try:
        with torch.no_grad():
            for tokens, offset in dataset:
                with torch.autocast(device.type, dtype=dtype):
                    loss, n = completion_loss(
                        model, torch.tensor(tokens, device=device), offset
                    )
                total += loss.item() * n
                count += n
    finally:
        model.train(was_training)
    return total / count


def validate_resume_metadata(output, provenance, saved):
    if saved is not None and saved["provenance"] != provenance:
        raise ValueError("Resume provenance mismatch")
    if saved is not None and saved.get("progress", {}).get("finished"):
        raise ValueError(
            "Checkpoint already completed its epoch/early stop; do not restart training"
        )
    previous = Path(output) / "run.json"
    if previous.exists():
        old = read(previous)
        if (
            saved is None
            or old["provenance"] != provenance
            or old.get("status") == "complete"
        ):
            raise ValueError("Existing output belongs to another or completed run")
        if old.get("progress", {}).get("cursor", 0) > saved["progress"]["cursor"]:
            raise ValueError("Refuse to rewind an existing training run")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--resume", type=Path)
    p.add_argument("--stop-after", type=int)
    args = p.parse_args()
    if args.stop_after is not None and args.stop_after < 1:
        p.error("--stop-after must be a positive optimizer step")
    args.invocation_id = time.time_ns()
    try:
        train_job(args)
    except Exception as error:
        run_path = args.output / "run.json"
        if run_path.exists():
            record = read(run_path)
            if record.get("invocation_id") == args.invocation_id:
                record.update(
                    status="failed",
                    error_type=type(error).__name__,
                    error=str(error)[:1000],
                )
                write(run_path, record)
                if not (args.output / "summary.json").exists():
                    write(
                        args.output / "summary.json",
                        {
                            "status": "failed",
                            "platform": "kaggle",
                            "error_type": type(error).__name__,
                            "error": str(error)[:1000],
                            "quality_gate_passed": False,
                        },
                    )
        raise


def train_job(args):
    manifest, config = verify_bundle(args.bundle)
    quantization = quantization_mode(config)
    if args.output.exists() and not args.resume:
        raise ValueError(
            "Use a fresh output directory or an identical checkpoint resume"
        )
    if (args.output / "summary.json").exists():
        raise ValueError("Completed summary exists; do not overwrite it")
    pin = read(args.model / "download-manifest.json")
    if any(pin.get(k) != config["model"][k] for k in ("repo_id", "revision")):
        raise ValueError("Model revision is outside the pinned job configuration")

    import torch
    from peft import LoraConfig, TaskType, get_peft_model, set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import (
        AutoConfig,
        AutoModelForCausalLM,
        AutoModelForMultimodalLM,
        AutoTokenizer,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("This training job requires a CUDA GPU")
    random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    device = torch.device("cuda:0")
    dtype = (
        torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
    )
    placement = config.get("cuda_placement", "single")
    if placement not in {"single", "two-gpu-layer-split"}:
        raise ValueError("Unknown CUDA placement")
    gpu_count = 2 if placement == "two-gpu-layer-split" else 1
    if torch.cuda.device_count() < gpu_count:
        raise ValueError("Requested model-parallel GPUs are not available")
    if len({torch.cuda.get_device_name(i) for i in range(gpu_count)}) != 1:
        raise ValueError("Model-parallel run requires matching GPUs")
    provenance = {
        "bundle": manifest,
        "config": config,
        "dtype": str(dtype),
        "cuda_placement": placement,
        "gpu_count_used": gpu_count,
        "gpu_capabilities": [
            list(torch.cuda.get_device_capability(i)) for i in range(gpu_count)
        ],
        "model_files": {
            x.name: digest(x)
            for x in args.model.iterdir()
            if x.is_file() and x.suffix in {".json", ".safetensors", ".jinja", ".txt"}
        },
        "torch": torch.__version__,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("transformers", "peft", "tokenizers", "safetensors")
        },
    }
    if quantization == "nf4":
        version = importlib.metadata.version("bitsandbytes")
        if version != config["bitsandbytes_version"]:
            raise ValueError("bitsandbytes version differs from the pinned NF4 job")
        provenance["packages"]["bitsandbytes"] = version
    saved_resume = read(args.resume / "progress.json") if args.resume else None
    validate_resume_metadata(args.output, provenance, saved_resume)
    args.output.mkdir(parents=True, exist_ok=True)
    initial = {
        "status": "initializing",
        "invocation_id": args.invocation_id,
        "platform": "kaggle",
        "gpu": torch.cuda.get_device_name(0),
        "provenance": provenance,
    }
    write(args.output / "run.json", initial)
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    datasets = {}
    length_filter = {}
    for part, name in (
        ("train", "train.jsonl"),
        ("train-heldout", "train-heldout.jsonl"),
    ):
        ds = load_completion_dataset(
            args.bundle / name,
            tokenizer,
            args.bundle / "partition.json",
            args.bundle / "original-train-only.json",
            part,
            config["max_seq_length"],
        )
        if not len(ds):
            raise ValueError("Both original-train partitions must be nonempty")
        datasets[part] = [ds.process(row) for row in ds]
        length_filter[part] = {
            "kept": len(ds),
            "dropped": ds.dropped_long,
            "dropped_by_input_mode": ds.dropped_long_by_input_mode,
            "max_seq_length": config["max_seq_length"],
        }
    initial["length_filter"] = length_filter
    write(args.output / "run.json", initial)
    print(json.dumps({"length_filter": length_filter}), flush=True)
    hf_config = AutoConfig.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    model_class = (
        AutoModelForMultimodalLM
        if hf_config.model_type == "qwen3_5"
        else AutoModelForCausalLM
    )
    loading = configure_training_attention(config.get("cuda_attention", "auto"))
    if quantization == "nf4":
        from transformers import BitsAndBytesConfig

        if dtype != torch.float16:
            raise ValueError("This NF4 rung was specified for FP16 compute on T4")
        loading["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=False,
        )
    if gpu_count == 2:
        if hf_config.model_type != "qwen3_5":
            raise ValueError("Two-GPU layout is audited only for Qwen3.5")
        loading["device_map"] = layer_device_map(
            hf_config.text_config.num_hidden_layers, gpu_count
        )
    model = model_class.from_pretrained(
        args.model,
        dtype=dtype,
        local_files_only=True,
        trust_remote_code=False,
        **loading,
    )
    if gpu_count == 1:
        model = model.to(device)
    if quantization == "nf4" and not getattr(model, "is_loaded_in_4bit", False):
        raise ValueError("Requested NF4 base was not quantized")
    base_count = logical_parameter_count(model.parameters())
    if quantization == "nf4" and base_count != config["expected_base_parameters"]:
        raise ValueError("NF4 logical tensor count differs from the measured FP16 base")
    modules = selected_modules(
        [name for name, m in model.named_modules() if isinstance(m, torch.nn.Linear)],
        config["lora"]["keys"],
        hf_config.text_config.num_hidden_layers,
        config["num_layers"],
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=config["lora"]["rank"],
            lora_alpha=config["lora"]["alpha"],
            lora_dropout=config["lora"]["dropout"],
            target_modules=modules,
            bias="none",
        ),
    )
    trainable = [x for x in model.parameters() if x.requires_grad]
    adapter_count = sum(x.numel() for x in trainable)
    if any(x.dtype != torch.float32 for x in trainable):
        raise ValueError("FP16 training requires FP32 LoRA parameters for GradScaler")
    if (
        len(modules) != config["expected_modules"]
        or adapter_count != config["expected_adapter_parameters"]
    ):
        raise ValueError(
            "Real adapter module/tensor count differs from the audited job"
        )
    if (
        base_count + adapter_count >= 5_000_000_000
        or base_count + adapter_count + config["asr_declared_parameters"]
        >= 6_000_000_000
    ):
        raise ValueError("Inference parameter budget exceeded")
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    optimizer = torch.optim.AdamW(trainable, lr=config["learning_rate"], weight_decay=0)
    scaler = torch.amp.GradScaler(
        "cuda",
        enabled=dtype == torch.float16,
        init_scale=validated_initial_scale(config.get("initial_loss_scale", 65536)),
    )
    total_steps = math.ceil(len(datasets["train"]) / config["accumulation"])
    order = list(range(len(datasets["train"])))
    random.Random(config["seed"]).shuffle(order)
    progress = {
        "step": 0,
        "optimizer_updates": 0,
        "cursor": 0,
        "best_loss": None,
        "best_step": None,
        "stale": 0,
        "evaluation_history": [],
        "finished": False,
    }
    if args.resume:
        saved = read(args.resume / "progress.json")
        if saved["provenance"] != provenance:
            raise ValueError("Resume provenance mismatch")
        progress = saved["progress"]
        if progress["cursor"] != min(
            progress["optimizer_updates"] * config["accumulation"], len(order)
        ):
            raise ValueError("Resume is not an optimizer boundary")
        set_peft_model_state_dict(
            model, load_file(str(args.resume / "adapter_model.safetensors"))
        )
        tensors = torch.load(
            args.resume / "training.pt", map_location="cpu", weights_only=True
        )
        optimizer.load_state_dict(tensors["optimizer"])
        scaler.load_state_dict(tensors["scaler"])
        random.setstate(tensors["python_rng"])
        torch.set_rng_state(tensors["torch_rng"])
        torch.cuda.set_rng_state_all(tensors["cuda_rng"])
    args.output.mkdir(parents=True, exist_ok=True)
    record = {
        "invocation_id": args.invocation_id,
        "status": "running",
        "platform": "kaggle",
        "gpu": torch.cuda.get_device_name(0),
        "provenance": provenance,
        "base_parameters": base_count,
        "base_parameter_count_kind": "original tensor shapes, including packed NF4",
        "base_quantization": quantization,
        "adapter_parameters": adapter_count,
        "asr_count_kind": "declared bound; final ASR artifact still needs real count",
        "length_filter": length_filter,
    }
    write(args.output / "run.json", record)
    model.train()
    started = time.monotonic()
    updates = []
    while progress["cursor"] < len(order) and not progress["finished"]:
        if args.stop_after and progress["optimizer_updates"] >= args.stop_after:
            break
        begin = progress["cursor"]
        end = min(begin + config["accumulation"], len(order))
        for group in optimizer.param_groups:
            group["lr"] = lr_at(
                progress["optimizer_updates"], total_steps, config["learning_rate"]
            )
        optimizer.zero_grad(set_to_none=True)
        losses, tokens_seen = 0.0, 0
        tick = time.monotonic()
        for index in order[begin:end]:
            tokens, offset = datasets["train"][index]
            with torch.autocast("cuda", dtype=dtype):
                loss, _ = completion_loss(
                    model, torch.tensor(tokens, device=device), offset
                )
            scaler.scale(loss / (end - begin)).backward()
            losses += loss.item()
            tokens_seen += len(tokens)
        previous_scale = scaler.get_scale()
        scaler.step(optimizer)
        scaler.update()
        update_skipped = scaler.get_scale() < previous_scale
        for gpu in range(gpu_count):
            torch.cuda.synchronize(gpu)
        progress = advance_progress(progress, begin, end, len(order), update_skipped)
        step = progress["step"]
        evaluating = (
            not update_skipped
            and progress["optimizer_updates"] > 0
            and progress["optimizer_updates"] % 100 == 0
        ) or progress["finished"]
        if evaluating:
            val = evaluate(model, datasets["train-heldout"], device, dtype)
            progress["evaluation_history"].append(
                {"step": progress["optimizer_updates"], "attempt": step, "loss": val}
            )
            if progress["best_loss"] is None or val < progress["best_loss"]:
                progress.update(
                    best_loss=val,
                    best_step=progress["optimizer_updates"],
                    best_checkpoint=f"checkpoint-{step:06d}",
                    stale=0,
                )
            else:
                progress["stale"] += 1
            progress["finished"] |= progress["stale"] >= 3
        stopping = (
            args.stop_after is not None
            and progress["optimizer_updates"] >= args.stop_after
        )
        if (
            (not update_skipped and progress["optimizer_updates"] % 5 == 0)
            or evaluating
            or progress["finished"]
            or stopping
        ):
            checkpoint = args.output / f"checkpoint-{step:06d}"
            checkpoint.mkdir(exist_ok=False)
            model.save_pretrained(checkpoint, safe_serialization=True)
            torch.save(
                {
                    "optimizer": optimizer.state_dict(),
                    "scaler": scaler.state_dict(),
                    "python_rng": random.getstate(),
                    "torch_rng": torch.get_rng_state(),
                    "cuda_rng": torch.cuda.get_rng_state_all(),
                },
                checkpoint / "training.pt",
            )
            write(
                checkpoint / "progress.json",
                {"provenance": provenance, "progress": progress},
            )
            record["checkpoint"] = checkpoint.name
        update = {
            "optimizer_update_skipped": update_skipped,
            "loss_scale": scaler.get_scale(),
            "optimizer_updates": progress["optimizer_updates"],
            "step": step,
            "loss": losses / (end - begin),
            "tokens": tokens_seen,
            "seconds": time.monotonic() - tick,
            "peak_gib": torch.cuda.max_memory_allocated() / 2**30,
            "peak_gib_per_device": [
                torch.cuda.max_memory_allocated(i) / 2**30 for i in range(gpu_count)
            ],
        }
        updates.append(update)
        with (args.output / "updates.jsonl").open("a") as handle:
            handle.write(json.dumps(update) + "\n")
        record["progress"] = progress
        write(args.output / "run.json", record)
        print(json.dumps(update), flush=True)
    elapsed = time.monotonic() - started
    summary = {
        "platform": "kaggle",
        "gpu": record["gpu"],
        "dtype": str(dtype),
        "progress": progress,
        "base_parameters": base_count,
        "adapter_parameters": adapter_count,
        "training_seconds": elapsed,
        "tokens_per_second": sum(x["tokens"] for x in updates) / elapsed
        if elapsed
        else None,
        "peak_memory_gib": torch.cuda.max_memory_allocated() / 2**30,
        "peak_memory_gib_per_device": [
            torch.cuda.max_memory_allocated(i) / 2**30 for i in range(gpu_count)
        ],
        "gpu_count_used": gpu_count,
        "quality_gate_passed": False,
        "length_filter": length_filter,
        "note": "Training loss only; T7 gold/audio evaluation and final tensor/parity checks remain required.",
    }
    write(args.output / "summary.json", summary)
    record["status"] = "complete"
    write(args.output / "run.json", record)
    print(
        json.dumps(
            {"status": "complete", "steps": progress["step"], "gpu": record["gpu"]}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
