"""Train ASR LoRA on pinned native HF ASR; CUDA only, original train only.

Prefix/transcript masking follows QwenLM/Qwen3-ASR's Apache-2.0 trainer at
7c6daf77a2421100f5fb066495372c00129d39ff/finetuning/qwen3_asr_sft.py.
This implementation verifies prefix token identity and masks by attention, so
left padding and an EOS equal to the padding token cannot corrupt the labels.
"""

import argparse
import hashlib
import importlib.metadata
import json
import re
import time
import wave
from pathlib import Path

from export_completed_asr_lora import normalize_generation


def training_epochs(config):
    epochs = config.get("epochs", 1)
    if type(epochs) is not int or epochs not in (1, 2):
        raise ValueError("ASR training supports one or two declared epochs")
    return epochs


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def verified_data(root):
    root = Path(root).resolve()
    manifest = read(root / "manifest.json")
    if manifest.get("kind") != "original-train-only-asr-v5":
        raise ValueError("ASR training requires the original-train-only bundle")
    for name, expected in manifest["files_sha256"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != expected:
            raise ValueError("ASR training bundle changed")
    result = {}
    partitions = read(root / "source-partitions.json")
    if set(partitions["train"]) & set(partitions["train-heldout"]):
        raise ValueError("Train and heldout sources overlap")
    for split in ("train", "train-heldout"):
        records = [
            json.loads(line)
            for line in (root / f"{split}.jsonl").read_text().splitlines()
        ]
        if not records or len(records) != manifest["counts"][split]["audio"]:
            raise ValueError("ASR partition count mismatch")
        for row in records:
            path = (root / row["audio"]).resolve()
            if (
                set(row) != {"audio", "text"}
                or not path.is_relative_to(root / "audio")
                or row["audio"] not in manifest["files_sha256"]
                or not isinstance(row["text"], str)
                or not row["text"].strip()
            ):
                raise ValueError("Unexpected ASR training record")
            row["audio"] = str(path)
        result[split] = records
    hashes = [
        {digest(row["audio"]) for row in result[split]}
        for split in ("train", "train-heldout")
    ]
    if hashes[0] & hashes[1]:
        raise ValueError("Audio bytes overlap between train and heldout")
    return result, manifest


def transcript_labels(input_ids, attention_mask, prefix_ids, prefix_mask):
    """Mask prompt/audio/padding while preserving every actual completion token."""
    labels = input_ids.clone()
    labels[:] = -100
    for i in range(len(input_ids)):
        positions = attention_mask[i].nonzero(as_tuple=True)[0]
        prefix = prefix_ids[i][prefix_mask[i].bool()]
        full = input_ids[i][positions]
        if not 0 < len(prefix) < len(full) or not full[: len(prefix)].equal(prefix):
            raise ValueError("ASR prefix is not an exact token prefix of completion")
        labels[i, positions[len(prefix) :]] = full[len(prefix) :]
    return labels


def decoder_modules(names):
    pattern = r"model\.language_model\.layers\.\d+\.(self_attn\.(q|k|v|o)_proj|mlp\.(gate|up|down)_proj)"
    selected = sorted(name for name in names if re.fullmatch(pattern, name))
    if not selected:
        raise ValueError("No native ASR decoder projection matched")
    return selected


def verify_resume(output, provenance, checkpoint):
    output = Path(output)
    if checkpoint:
        checkpoint = Path(checkpoint)
        saved = read(checkpoint / "lifemate-provenance.json")
        if saved != provenance:
            raise ValueError("ASR resume provenance mismatch")
        if not all(
            (checkpoint / name).exists()
            for name in (
                "trainer_state.json",
                "optimizer.pt",
                "scheduler.pt",
                "rng_state.pth",
                "adapter_model.safetensors",
            )
        ):
            raise ValueError("Incomplete ASR optimizer checkpoint")
        state = read(checkpoint / "trainer_state.json")
        if state["global_step"] >= state["max_steps"]:
            raise ValueError("ASR checkpoint already completed its epoch")
    if output.exists():
        raise ValueError("Use a fresh ASR output, including when resuming")


def warm_start_evidence(checkpoint, provenance):
    """Bind a completed ASR2 adapter; restart optimizer for the new epoch budget."""
    checkpoint = Path(checkpoint)
    source = read(checkpoint / "lifemate-provenance.json")
    state = read(checkpoint / "trainer_state.json")
    if state["global_step"] != 792 or state["global_step"] != state["max_steps"]:
        raise ValueError("ASR3 must start from completed ASR2 checkpoint792")
    if any(
        source[key] != provenance[key]
        for key in ("data_manifest_sha256", "model_manifest_sha256")
    ):
        raise ValueError("ASR3 source data or base differs from ASR2")
    for key in ("rank", "alpha", "dropout", "learning_rate", "accumulation", "seed"):
        if source["config"][key] != provenance["config"][key]:
            raise ValueError("ASR3 recipe differs from ASR2")
    return {
        "checkpoint": checkpoint.name,
        "source_steps": 792,
        "optimizer": "fresh for the declared continuation epoch budget",
        "files_sha256": {
            name: digest(checkpoint / name)
            for name in (
                "adapter_model.safetensors",
                "adapter_config.json",
                "lifemate-provenance.json",
                "trainer_state.json",
            )
        },
    }


def verify_warm_start_adapter(model, config, modules):
    """Compare installed LoRA layers; PEFT can shorten saved target suffixes."""
    adapter = model.peft_config["default"]
    adapted = {
        name
        for name, layer in model.get_base_model().named_modules()
        if "default" in getattr(layer, "lora_A", {})
    }
    if (
        adapter.r != config["rank"]
        or adapter.lora_alpha != config["alpha"]
        or adapter.lora_dropout != config["dropout"]
        or adapted != set(modules)
    ):
        raise ValueError("ASR2 adapter configuration differs from the frozen recipe")
    return sorted(adapted)


def smoke_control(stop_after, step, control):
    if stop_after is not None and step >= stop_after:
        control.should_training_stop = True
        control.should_save = True
    return control


class Collator:
    def __init__(self, processor):
        self.processor = processor

    def __call__(self, rows):
        import numpy as np

        audios = []
        for row in rows:
            with wave.open(row["audio"], "rb") as wav:
                if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
                    16000,
                    1,
                    2,
                ):
                    raise ValueError("ASR training expects 16kHz mono PCM16")
                audios.append(
                    np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(
                        np.float32
                    )
                    / 32768
                )
        messages = [
            {"role": "system", "content": ""},
            {"role": "user", "content": [{"type": "audio", "audio": ""}]},
        ]
        prefix = (
            self.processor.apply_chat_template(
                messages, add_generation_prompt=True, tokenize=False
            )
            + "language Vietnamese<asr_text>"
        )
        eos = self.processor.tokenizer.eos_token
        if not eos:
            raise ValueError("An explicit ASR EOS token is required")
        common = {
            "audio": audios,
            "return_tensors": "pt",
            "padding": True,
            "truncation": False,
            "audio_kwargs": {"sampling_rate": 16000},
        }
        full = self.processor(
            text=[prefix + row["text"] + eos for row in rows], **common
        )
        prompts = self.processor(text=[prefix] * len(rows), **common)
        full["labels"] = transcript_labels(
            full["input_ids"],
            full["attention_mask"],
            prompts["input_ids"],
            prompts["attention_mask"],
        )
        return full


def train(args):
    import torch
    from peft import LoraConfig, PeftModel, TaskType, get_peft_model
    from transformers import (
        AutoModelForMultimodalLM,
        AutoProcessor,
        EarlyStoppingCallback,
        Trainer,
        TrainerCallback,
        TrainingArguments,
        set_seed,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("ASR training is restricted to CUDA; never train on Mac")
    data, manifest = verified_data(args.data)
    config = read(args.config)
    epochs = training_epochs(config)
    registry = read(args.registry)
    entry = registry["qwen3-asr"]
    pin = read(args.model / "download-manifest.json")
    if (
        pin.get("repo_id") != entry["base_model"]
        or pin.get("revision") != entry["base_revision"]
        or pin.get("conversion") != "original-ASR-to-native-Transformers-v1"
    ):
        raise ValueError("ASR must be the audited native port of the pinned base")
    for name, expected in pin["files_sha256"].items():
        if digest(args.model / name) != expected:
            raise ValueError("Converted ASR bytes changed")
    dtype = (
        torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
    )
    provenance = {
        "data_manifest_sha256": digest(args.data / "manifest.json"),
        "model_manifest_sha256": digest(args.model / "download-manifest.json"),
        "trainer_sha256": digest(__file__),
        "config": config,
        "gpu": torch.cuda.get_device_name(0),
        "dtype": str(dtype),
        "torch": torch.__version__,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("transformers", "peft", "accelerate", "tokenizers")
        },
    }
    warm_start = getattr(args, "warm_start", None)
    if warm_start:
        if args.resume:
            raise ValueError("Choose optimizer resume or ASR2 warm start, not both")
        provenance["warm_start"] = warm_start_evidence(warm_start, provenance)
    verify_resume(args.output, provenance, args.resume)
    set_seed(config["seed"])
    processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
    processor.tokenizer.padding_side = "right"
    model = AutoModelForMultimodalLM.from_pretrained(
        args.model, local_files_only=True, dtype=dtype, trust_remote_code=False
    ).to("cuda:0")
    base_count = sum(p.numel() for p in model.parameters())
    modules = decoder_modules(
        name
        for name, layer in model.named_modules()
        if isinstance(layer, torch.nn.Linear)
    )
    if warm_start:
        model = PeftModel.from_pretrained(model, warm_start, is_trainable=True)
        provenance["warm_start"]["adapted_modules"] = verify_warm_start_adapter(
            model, config, modules
        )
    else:
        model = get_peft_model(
            model,
            LoraConfig(
                task_type=TaskType.CAUSAL_LM,
                r=config["rank"],
                lora_alpha=config["alpha"],
                lora_dropout=config["dropout"],
                target_modules=modules,
                bias="none",
            ),
        )
    adapter_count = sum(p.numel() for p in model.parameters() if p.requires_grad)
    declared = (
        entry["base_parameter_count"] + registry["qwen3.5-4b"]["base_parameter_count"]
    )
    if (
        max(declared, base_count + registry["qwen3.5-4b"]["base_parameter_count"])
        + adapter_count
        >= 6_000_000_000
    ):
        raise ValueError("ASR adapter exceeds the combined parameter budget")
    model.enable_input_require_grads()
    model.config.use_cache = False
    started = time.monotonic()
    record = {
        "status": "running",
        "platform": "kaggle",
        "provenance": provenance,
        "base_parameters": base_count,
        "adapter_parameters": adapter_count,
        "modules": modules,
        "counts": manifest["counts"],
    }
    write(args.output / "run.json", record)

    class AuditCallback(TrainerCallback):
        def on_step_end(self, training_args, state, control, **kwargs):
            return smoke_control(args.stop_after, state.global_step, control)

        def on_save(self, training_args, state, control, **kwargs):
            checkpoint = (
                Path(training_args.output_dir) / f"checkpoint-{state.global_step}"
            )
            write(checkpoint / "lifemate-provenance.json", provenance)
            record["step"] = state.global_step
            record["checkpoint"] = checkpoint.name
            if state.global_step == 50:
                record["smoke50"] = {
                    "seconds_per_update": (time.monotonic() - started) / 50,
                    "estimated_epoch_seconds": (time.monotonic() - started)
                    / 50
                    * state.max_steps,
                    "peak_gib": torch.cuda.max_memory_allocated() / 2**30,
                }
                print(json.dumps(record["smoke50"]), flush=True)
            write(args.output / "run.json", record)
            return control

    class FiniteTrainer(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            result = super().compute_loss(model, inputs, return_outputs, **kwargs)
            loss = result[0] if return_outputs else result
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite ASR transcript loss")
            return result

    training = TrainingArguments(
        output_dir=str(args.output),
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=config["accumulation"],
        learning_rate=config["learning_rate"],
        num_train_epochs=epochs,
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        weight_decay=0,
        logging_steps=10,
        eval_strategy="steps",
        eval_steps=50,
        save_strategy="steps",
        save_steps=50,
        save_total_limit=3,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        bf16=dtype == torch.bfloat16,
        fp16=dtype == torch.float16,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        remove_unused_columns=False,
        dataloader_num_workers=0,
        report_to="none",
        seed=config["seed"],
        data_seed=config["seed"],
    )
    trainer = FiniteTrainer(
        model=model,
        args=training,
        train_dataset=data["train"],
        eval_dataset=data["train-heldout"],
        data_collator=Collator(processor),
        callbacks=[AuditCallback(), EarlyStoppingCallback(early_stopping_patience=3)],
    )
    try:
        trainer.train(resume_from_checkpoint=str(args.resume) if args.resume else None)
        if args.stop_after is not None:
            if trainer.state.global_step != args.stop_after:
                raise ValueError(
                    "ASR smoke did not finish the requested optimizer updates"
                )
            summary = {
                "platform": "kaggle",
                "gpu": provenance["gpu"],
                "dtype": str(dtype),
                "status": "smoke-complete",
                "steps": trainer.state.global_step,
                "elapsed_seconds": time.monotonic() - started,
                "peak_gib": torch.cuda.max_memory_allocated() / 2**30,
                "base_parameters": base_count,
                "adapter_parameters": adapter_count,
                "quality_gate_passed": False,
                "checkpoint": record.get("checkpoint"),
            }
            write(args.output / "summary.json", summary)
            record["status"] = "smoke-complete"
            return
        model.save_pretrained(args.output / "adapter", safe_serialization=True)
        # The native training/runtime layouts are identical; no adapter key port.
        merged = model.merge_and_unload(safe_merge=True)
        normalize_generation(merged.generation_config)
        merged.save_pretrained(args.output / "merged-asr", safe_serialization=True)
        processor.tokenizer.padding_side = "left"
        processor.save_pretrained(args.output / "merged-asr")
        summary = {
            "platform": "kaggle",
            "gpu": provenance["gpu"],
            "dtype": str(dtype),
            "status": "complete",
            "base_parameters": base_count,
            "adapter_parameters": adapter_count,
            "elapsed_seconds": time.monotonic() - started,
            "peak_gib": torch.cuda.max_memory_allocated() / 2**30,
            "best_loss": trainer.state.best_metric,
            "best_checkpoint": Path(trainer.state.best_model_checkpoint).name,
            "steps": trainer.state.global_step,
            "quality_gate_passed": False,
            "merged_files_sha256": {
                p.name: digest(p)
                for p in (args.output / "merged-asr").iterdir()
                if p.is_file()
            },
        }
        write(args.output / "summary.json", summary)
        record["status"] = "complete"
    except Exception as error:
        record.update(
            status="failed", error_type=type(error).__name__, error=str(error)[:1000]
        )
        raise
    finally:
        write(args.output / "run.json", record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "model", "output", "config", "registry"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--warm-start", type=Path)
    parser.add_argument("--stop-after", type=int)
    args = parser.parse_args()
    if args.stop_after is not None and args.stop_after < 1:
        parser.error("--stop-after must be positive")
    train(args)
