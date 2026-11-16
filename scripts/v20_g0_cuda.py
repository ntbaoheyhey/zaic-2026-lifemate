"""Bounded v20 whole-trajectory fitting and shipped unmerged-FP16 measurement."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import random
import time
from pathlib import Path

from submission_runtime import CudaSubmissionSample, HardWatchdog
from v20_train_core import all_assistant_labels, cosine_lr, fit_recipe

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


def exact_action(prediction, target, catalog, protocol):
    from lifemate.native_agent import parse_native_plan

    if not prediction.endswith("<|im_end|>"):
        return False
    try:
        proposed, text = parse_native_plan(
            prediction.removesuffix("<|im_end|>").strip(), catalog, protocol=protocol
        )
        expected, gold_text = parse_native_plan(
            target.removesuffix("<|im_end|>").strip(), catalog, protocol=protocol
        )
    except (ValueError, TypeError):
        return False
    return proposed == expected and (bool(expected) or text == gold_text)


def loss_positions(labels):
    positions = [i for i, value in enumerate(labels) if value != -100]
    if not positions or positions[0] == 0:
        raise ValueError("Assistant targets need a causal predecessor")
    return [i - 1 for i in positions], [labels[i] for i in positions]


def assistant_logits(model, row, *, forward_model=None):
    import torch

    positions, labels = loss_positions(row["labels"])
    device = model.get_input_embeddings().weight.device
    ids = torch.tensor(row["input_ids"], device=device)[None, :-1]
    forward = model if forward_model is None else forward_model
    output = forward(
        input_ids=ids,
        # A Python index list stays device-neutral through Accelerate hooks.
        # The final hidden states can be on a different GPU from embeddings.
        logits_to_keep=positions,
        use_cache=False,
    )
    logits = output.logits[0]
    if logits.shape[0] != len(labels):
        raise ValueError("Model did not select all assistant target positions")
    return logits, torch.tensor(labels, device=logits.device)


def module_names(named_modules):
    """Every language linear, including recurrent projections and output head."""
    return sorted(
        name
        for name in named_modules
        if ".layers." in name and ".visual." not in name or name == "lm_head"
    )


def align_adapter_inputs(model):
    """Route the entire LoRA branch with its base layer after adapter injection.

    A pre-existing Accelerate hook on base_layer only moves that branch's input.
    At a shard boundary, LoRA otherwise consumes the original remote tensor.
    Keep the existing base hooks and align the new enclosing layer as well.
    """
    from accelerate.hooks import AlignDevicesHook, add_hook_to_module
    from peft.tuners.lora.layer import LoraLayer

    aligned = []
    for name, layer in model.named_modules():
        if isinstance(layer, LoraLayer):
            device = layer.get_base_layer().weight.device
            add_hook_to_module(
                layer, AlignDevicesHook(execution_device=device), append=True
            )
            aligned.append(name)
    return aligned


def restore_adapter(model, directory):
    """Reject partial or wrong LoRA states before a resume or warm start."""
    from peft import get_peft_model_state_dict, set_peft_model_state_dict
    from safetensors.torch import load_file

    saved = load_file(Path(directory) / "adapter_model.safetensors")
    expected = get_peft_model_state_dict(model)
    if set(saved) != set(expected) or any(
        saved[name].shape != expected[name].shape for name in saved
    ):
        raise ValueError("Retained adapter does not cover the complete training model")
    set_peft_model_state_dict(model, saved)


def train(bundle, base, output, seconds):
    import torch
    from p2_train_lora_cuda import layer_device_map
    from p2_training_runtime import configure_training_attention
    from peft import LoraConfig, TaskType, get_peft_model
    from peft.helpers import disable_input_dtype_casting
    from transformers import AutoConfig, AutoModelForCausalLM, AutoModelForMultimodalLM

    started = time.monotonic()
    cfg = json.loads((bundle / "config.json").read_text())
    rows = read_jsonl(bundle / "training.jsonl")
    recipe = fit_recipe(cfg, rows)
    if output.exists() or seconds <= 0:
        raise ValueError("Require fresh output and a positive training budget")
    if cfg["variant"] in {"G1", "G3"} and seconds > cfg["hard_wall_seconds"]:
        raise ValueError("Training budget exceeds registered fit wall cap")
    single = cfg.get("authorization") in {
        "USER-APPROVED v20.8",
        "USER-APPROVED v20.10",
        "USER-APPROVED v21",
    } or (
        cfg.get("initiative") in {"I13", "I17"}
        and cfg.get("authorization") == "USER PRE-APPROVED v20.6"
    )
    if torch.cuda.device_count() != (1 if single else 2):
        raise ValueError("GPU visibility differs from the registered training layout")
    random.seed(2026)
    torch.manual_seed(2026)
    torch.cuda.manual_seed_all(2026)
    configuration = AutoConfig.from_pretrained(base, local_files_only=True)
    hybrid = configuration.model_type == "qwen3_5"
    depth = (
        configuration.text_config.num_hidden_layers
        if hybrid
        else configuration.num_hidden_layers
    )
    placement = (
        layer_device_map(depth, 2)
        if hybrid
        else {
            "model.embed_tokens": 0,
            "model.rotary_emb": 0,
            "model.norm": 1,
            "lm_head": 0,
            **{f"model.layers.{i}": int(i >= depth // 2) for i in range(depth)},
        }
    )
    if single:
        if hybrid:
            raise ValueError("v20.8 closes new hybrid-base training")
        placement = {"": 0}
    cls = AutoModelForMultimodalLM if hybrid else AutoModelForCausalLM
    model = cls.from_pretrained(
        base,
        local_files_only=True,
        dtype=torch.float16,
        device_map=placement,
        **configure_training_attention("memory-efficient"),
    )
    modules = module_names(
        [
            name
            for name, layer in model.named_modules()
            if isinstance(layer, torch.nn.Linear)
        ]
    )
    covered = {
        int(n.split(".layers.")[1].split(".")[0]) for n in modules if ".layers." in n
    }
    if covered != set(range(depth)):
        raise ValueError("Every language layer must be covered")
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=64,
            lora_alpha=128,
            lora_dropout=0,
            target_modules=modules,
            bias="none",
        ),
    )
    resume = Path(cfg["resume_directory"]) if cfg.get("resume_directory") else None
    warm_start = (
        Path(cfg["warm_start_directory"]) if cfg.get("warm_start_directory") else None
    )
    if resume is not None and warm_start is not None:
        raise ValueError("Use either a segment resume or a fresh G3 warm start")
    if resume is not None or warm_start is not None:
        adapter = resume / "adapter" if resume is not None else warm_start
        restore_adapter(model, adapter)
        if warm_start is not None and cfg.get("fit_arm") == "G3-lite":
            from v21_g3_lite import scale_initial_delta

            scale_initial_delta(model, cfg["warm_start_spec"]["alpha"])
    if cfg.get("initiative") == "I23":
        from v2010_head import freeze_head

        freeze_head(model)
    aligned = align_adapter_inputs(model)
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if any(p.dtype != torch.float32 for p in trained.values()):
        raise ValueError("Dynamic scaling requires FP32 trainable adapters")
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    model.train()
    parameters = trained.values()
    if cfg.get("initiative") == "I25":
        from v2010_rates import parameter_groups

        parameters = parameter_groups(trained, cfg["lora_b_to_a_ratio"])
    optimizer = torch.optim.AdamW(parameters, lr=2e-4, weight_decay=0)
    scaler = torch.amp.GradScaler("cuda")
    output.mkdir(parents=True)
    if cfg.get("initiative") == "I17":
        from v2010_preference import train_pairs

        train_pairs(
            model,
            optimizer,
            scaler,
            trained,
            cfg,
            rows,
            output,
            seconds - (time.monotonic() - started),
        )
        del optimizer, model, trained
        gc.collect()
        torch.cuda.empty_cache()
        return
    if cfg.get("authorization") in {"USER-APPROVED v20.10", "USER-APPROVED v21"}:
        from v2010_stable import train_segment

        train_segment(
            model,
            optimizer,
            scaler,
            trained,
            cfg,
            rows,
            recipe,
            output,
            seconds - (time.monotonic() - started),
            resume,
        )
        del optimizer, model, trained
        gc.collect()
        torch.cuda.empty_cache()
        return
    updates = skips = attempts = 0
    history = []
    stopped = "epoch-limit"
    start_epoch = 0
    if resume is not None:
        saved = torch.load(
            resume / "optimizer.pt", map_location="cpu", weights_only=True
        )
        if not saved["complete"] or saved["recipe_epochs"] != recipe["epochs"]:
            raise ValueError(
                "Continuation requires a complete epoch and unchanged schedule"
            )
        optimizer.load_state_dict(saved["optimizer"])
        scaler.load_state_dict(saved["scaler"])
        updates, skips, attempts = saved["updates"], saved["skips"], saved["attempts"]
        start_epoch = saved["epoch"]
        torch.set_rng_state(saved["cpu_rng"])
        torch.cuda.set_rng_state_all(saved["cuda_rng"])
        del saved
    end_epoch = min(recipe["epochs"], start_epoch + 1) if single else recipe["epochs"]
    for epoch in range(start_epoch, end_epoch):
        order = list(range(len(rows)))
        random.Random(2026 + epoch).shuffle(order)
        if "ordered_source_ids" in recipe:
            by_id = {row["id"]: index for index, row in enumerate(rows)}
            order = [by_id[sid] for sid in recipe["ordered_source_ids"]]
        losses = []
        for index in order:
            if time.monotonic() - started >= seconds - 90:
                stopped = "wall-budget"
                break
            row = rows[index]
            lr = cosine_lr(
                updates,
                recipe.get("schedule_total_updates", len(rows) * recipe["epochs"]),
                peak=cfg.get("learning_rate", 2e-4),
            )
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.zero_grad(set_to_none=True)
            # AMP already handles Linear input/weight dtypes. Avoid PEFT's
            # full-sequence FP32 copy, including checkpoint recomputation.
            # The adapter parameters and their optimizer state stay FP32.
            with disable_input_dtype_casting(
                model, active=cfg.get("lora_input_autocast", False)
            ):
                with torch.autocast("cuda", dtype=torch.float16):
                    logits, targets = assistant_logits(model, row)
                    loss = torch.nn.functional.cross_entropy(logits.float(), targets)
                scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            norm = torch.nn.utils.clip_grad_norm_(list(trained.values()), 1.0)
            previous_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            skipped = scaler.get_scale() < previous_scale
            skips += int(skipped)
            updates += int(not skipped)
            attempts += 1
            losses.append(float(loss.detach()))
            record = {
                "epoch": epoch + 1,
                "source": row["id"],
                "attempt": attempts,
                "updates": updates,
                "skipped": skipped,
                "loss": losses[-1],
                "lr": lr,
                "grad_norm": float(norm),
                "scale": scaler.get_scale(),
                "seconds": time.monotonic() - started,
                "peak_cuda_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
            }
            with (output / "steps.jsonl").open("a") as stream:
                stream.write(json.dumps(record) + "\n")
            del logits, targets, loss
        history.append(
            {
                "epoch": epoch + 1,
                "sources": len(losses),
                "mean_train_loss": sum(losses) / len(losses) if losses else None,
            }
        )
        if stopped == "wall-budget":
            break
        if recipe["epoch_checkpoints"]:
            checkpoint = output / f"epoch-{epoch + 1:03d}"
            model.save_pretrained(checkpoint, safe_serialization=True)
            atomic_json(
                checkpoint / "progress.json",
                {
                    "epoch": epoch + 1,
                    "sources": len(losses),
                    "complete": len(losses) == len(rows),
                    "updates": updates,
                    "skipped_steps": skips,
                    "seconds": time.monotonic() - started,
                    "adapter_sha256": {
                        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in checkpoint.iterdir()
                        if p.is_file()
                    },
                },
            )
        if (
            recipe["stop_loss"] is not None
            and history[-1]["mean_train_loss"] < recipe["stop_loss"]
        ):
            stopped = "loss-below-0.05"
            break
    if single:
        torch.save(
            {
                "optimizer": optimizer.state_dict(),
                "scaler": scaler.state_dict(),
                "updates": updates,
                "skips": skips,
                "attempts": attempts,
                "epoch": epoch + 1,
                "recipe_epochs": recipe["epochs"],
                "complete": len(losses) == len(rows),
                "cpu_rng": torch.get_rng_state(),
                "cuda_rng": torch.cuda.get_rng_state_all(),
            },
            output / "optimizer.pt",
        )
    adapter = output / "adapter"
    model.save_pretrained(adapter, safe_serialization=True)
    norms = {n: float(p.detach().float().norm()) for n, p in trained.items()}
    record = {
        "status": stopped,
        "epochs": history,
        "updates": updates,
        "skipped_steps": skips,
        "attempts": attempts,
        "modules": modules,
        "adapter_input_alignment": aligned,
        "adapter_norms": norms,
        "seconds": time.monotonic() - started,
        "base_precision": "FP16",
        "evaluation_stack": "FP16 base + unmerged FP32 LoRA",
        "max_sequence_length": 16384,
        "source_config": cfg,
        "adapter_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in adapter.iterdir()
            if p.is_file()
        },
    }
    atomic_json(output / "training.json", record)
    del optimizer, model, trained
    gc.collect()
    torch.cuda.empty_cache()


class FittedGoldSample(CudaSubmissionSample):
    def __init__(self, settings):
        super().__init__(settings)
        from peft import PeftModel

        model = PeftModel.from_pretrained(self.backend.model, settings["adapter"])
        align_adapter_inputs(model)
        self.backend.model = model.eval()
        self.backend.model.config.use_cache = True
        self.tensor_count = sum(p.numel() for p in self.backend.model.parameters())
        self.backend.model.gradient_checkpointing_disable()

    def __call__(self, row, publish):
        if "teacher_forced" not in row:
            return super().__call__(row, publish)
        import torch

        from lifemate.native_agent import native_protocol

        source = row["teacher_forced"]
        with torch.inference_mode():
            logits, target = assistant_logits(self.backend.model, source)
        predicted = logits.argmax(-1).tolist()
        positions = [i for i, x in enumerate(source["labels"]) if x != -100]
        guesses = dict(zip(positions, predicted, strict=True))
        spans = []
        for span in source["spans"]:
            a, b = span["start"], span["end"]
            exact = all(guesses[i] == source["input_ids"][i] for i in range(a, b))
            target_text = self.backend.tokenizer.decode(source["input_ids"][a:b])
            prediction_text = self.backend.tokenizer.decode(
                [guesses[i] for i in range(a, b)]
            )
            spans.append(
                {
                    "message_index": span["message_index"],
                    "exact_tokens": exact,
                    "exact_action": exact_action(
                        prediction_text,
                        target_text,
                        self.catalog,
                        native_protocol(self.backend.tokenizer.chat_template),
                    ),
                    "current": span["message_index"] >= source["first_current_message"],
                    "target": target_text,
                    "prediction": prediction_text,
                }
            )
        return {
            "prediction": {"id": row["id"], "tool_calls": [], "state_hash": None},
            "trace": {
                "teacher_forced": spans,
                "tokens_correct": int((logits.argmax(-1) == target).sum()),
                "tokens": len(target),
            },
        }


def evaluation_runtime(cfg, settings, output):
    """Only an explicit retained-checkpoint evaluation may adopt measured I10."""
    transform = cfg.get("inference_transform", "unmerged")
    if transform == "unmerged":
        return FittedGoldSample, settings, "FP16 base + unmerged FP32 LoRA"
    if not (
        transform == "untied-merge-cache-i10"
        and cfg.get("authorization") == "USER-APPROVED v20.8"
        and cfg.get("evaluation_only") is True
    ):
        raise ValueError("Unapproved fit-checkpoint inference transform")
    from v208_cache_probe import MergedCachedProbeSample

    return (
        MergedCachedProbeSample,
        {**settings, "merge": True, "startup_receipt": str(output / "startup.jsonl")},
        "FP16 untied I08 merge + sample-local I09 cache (I10)",
    )


def evaluate(bundle, base, adapter, output, shard, *, panels=None, num_shards=2):
    cfg = json.loads((bundle / "config.json").read_text())
    visible = {
        r["id"]: r for r in read_jsonl(bundle / "evaluation/data/train/train.jsonl")
    }
    train_rows = read_jsonl(bundle / "training.jsonl")
    # The initiative may mask history during training, never in the fixed G0
    # teacher metric. Keep the original complete assistant denominator.
    train_rows = [{**row, "labels": all_assistant_labels(row)} for row in train_rows]
    eval_cfg = json.loads((bundle / "evaluation/config.json").read_text())
    settings = {
        "root": str(bundle / "evaluation/data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": cfg["controller"],
        "initial_state_hashes": eval_cfg["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
    }
    output.mkdir(parents=True, exist_ok=False)
    sample, settings, stack = evaluation_runtime(cfg, settings, output)
    watchdog = HardWatchdog(sample, settings, startup=600)
    try:
        watchdog.start()
        panels = panels or cfg.get(
            "evaluation_panels", ["teacher-forced", "train100", "h50", "a152-speed"]
        )
        if panels not in (
            ["teacher-forced", "train100", "h50", "a152-speed"],
            ["teacher-forced", "train100", "h50"],
        ) and not (
            cfg.get("authorization") == "USER-APPROVED v20.8"
            and panels == ["teacher-forced"]
        ):
            raise ValueError("Fixed G0 teacher/train100/H50 panels must be retained")
        for panel in panels:
            rows = (
                [{"id": r["id"], "teacher_forced": r} for r in train_rows]
                if panel == "teacher-forced"
                else [visible[sid] for sid in eval_cfg["panels"][panel]]
            )[shard::num_shards]
            with RunStore(
                output / (panel + ".jsonl"),
                {
                    "panel": panel,
                    "mode": "gold",
                    "stack": stack,
                    "status": "running",
                },
                [r["id"] for r in rows],
                resume=False,
            ) as store:
                for index, row in enumerate(rows):
                    result = watchdog.run(
                        row, output / (panel + "-attempts") / f"{index:04d}"
                    )
                    store.append(result["prediction"], result["trace"])
                store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["train", "evaluate"])
    for name in ("bundle", "base", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=3000)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--shard", type=int, choices=[0, 1])
    args = parser.parse_args()
    if args.mode == "train":
        train(args.bundle, args.base, args.output, args.seconds)
    else:
        evaluate(args.bundle, args.base, args.adapter, args.output, args.shard)


if __name__ == "__main__":
    main()
