"""CUDA-only v22 full Whisper / encoder+decoder Qwen ASR adaptation."""

import argparse
import hashlib
import json
import math
import random
import re
import time
import wave
from collections import defaultdict
from pathlib import Path

from lifemate.asr import edit_distance, normalized_text
from lifemate.run_io import atomic_json

RECIPES = {
    "W-PL": ("vinai/PhoWhisper-large", 1e-5, 1),
    "W-L3": ("openai/whisper-large-v3", 1e-5, 1),
    "W-PM": ("vinai/PhoWhisper-medium", 2e-5, 4),
    "W-T": ("openai/whisper-large-v3-turbo", 2e-5, 4),
    "Q-X": ("Qwen/Qwen3-ASR-0.6B", 1e-4, 4),
    "ASR2": ("Qwen/Qwen3-ASR-0.6B", 1e-4, 1),
}

# Audited native rename of the released pretrained model, before any LifeMate fit.
QWEN_PRETRAINED_NATIVE_SHA256 = (
    "8188b109fdfafa2801bebe4910bd1dd48c5dc094b140ca360077f923fec0fcb3"
)


def require_crossfit_base(mode, qwen, weights_sha256):
    if mode == "crossfit" and qwen and weights_sha256 != QWEN_PRETRAINED_NATIVE_SHA256:
        raise ValueError("Crossfit cannot start from ASR2 or any in-domain checkpoint")


def evaluation_epoch(mode, epoch, epochs):
    # A fold must use the fixed B2 epoch, never select a checkpoint on that fold.
    return mode == "screen" or epoch == epochs


def training_budget_exhausted(args, elapsed):
    return not getattr(args, "finish_fixed_epochs", False) and elapsed > args.max_seconds


def select_records(rows, mode="screen", fold=None):
    if mode == "screen":
        train = [r for r in rows if r["split"] == "ASR_TRAIN"]
        dev = [r for r in rows if r["split"] == "ASR_DEV"]
    elif mode == "crossfit" and fold in (0, 1):
        train = [r for r in rows if r["fold"] != fold]
        dev = [r for r in rows if r["fold"] == fold]
    elif mode == "final":
        train, dev = rows, [r for r in rows if r["split"] == "ASR_DEV"]
    else:
        raise ValueError("Unknown split mode or missing crossfit fold")
    if not train or not dev:
        raise ValueError("Empty training or evaluation partition")
    if mode != "final":
        for key in ("clip", "source_id", "sha256"):
            if {r[key] for r in train} & {r[key] for r in dev}:
                raise ValueError(f"Train/evaluation overlap: {key}")
    return train, dev


def qwen_modules(names):
    encoder = r"model\.audio_tower\.layers\.\d+\.(self_attn\.(q|k|v|out)_proj|fc[12])"
    decoder = r"model\.language_model\.layers\.\d+\.(self_attn\.(q|k|v|o)_proj|mlp\.(gate|up|down)_proj)"
    selected = sorted(
        n for n in names if re.fullmatch(encoder, n) or re.fullmatch(decoder, n)
    )
    if not any("audio_tower" in n for n in selected) or not any(
        "language_model" in n for n in selected
    ):
        raise ValueError("LoRA must cover both acoustic encoder and decoder")
    return selected


def adapter_recipe(candidate, names):
    if candidate == "ASR2":
        from train_asr_lora_cuda import decoder_modules

        return {"r": 8, "lora_alpha": 16, "target_modules": decoder_modules(names)}
    if candidate == "Q-X":
        return {"r": 64, "lora_alpha": 128, "target_modules": qwen_modules(names)}
    raise ValueError("Unknown Qwen adaptation recipe")


def read_audio(path, speed=1.0):
    import numpy as np

    with wave.open(str(path)) as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
            16000,
            1,
            2,
        ):
            raise ValueError("Expected 16 kHz mono PCM16 audio")
        audio = (
            np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(
                np.float32
            )
            / 32768
        )
    if speed != 1:
        from scipy.signal import resample_poly

        audio = resample_poly(audio, 10, round(speed * 10)).astype(np.float32)
    return audio


class Collator:
    def __init__(self, processor, root, qwen, decoder_start=None, augmentation=True,
                 waveform_augmentation=None):
        self.processor, self.root, self.qwen = processor, Path(root), qwen
        self.decoder_start = decoder_start
        self.augmentation = augmentation
        self.waveform_augmentation = waveform_augmentation

    def __call__(self, rows, training=True, labels=True):

        audios = [
            read_audio(
                self.root / r["audio"],
                random.choice([0.9, 1.0, 1.1])
                if training and self.augmentation and self.waveform_augmentation is None
                else 1,
            )
            for r in rows
        ]
        if training and self.waveform_augmentation is not None:
            audios = [self.waveform_augmentation(audio) for audio in audios]
        if not self.qwen:
            batch = dict(
                self.processor.feature_extractor(
                    audios,
                    sampling_rate=16000,
                    return_tensors="pt",
                    return_attention_mask=True,
                )
            )
            if labels:
                target = self.processor.tokenizer(
                    [r["text"] for r in rows], padding=True, return_tensors="pt"
                )
                tokens = target.input_ids.masked_fill(target.attention_mask.ne(1), -100)
                if (tokens[:, 0] == self.decoder_start).all():
                    tokens = tokens[:, 1:]
                batch["labels"] = tokens
            return batch
        from train_asr_lora_cuda import transcript_labels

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
        common = {
            "audio": audios,
            "return_tensors": "pt",
            "padding": True,
            "truncation": False,
            "audio_kwargs": {"sampling_rate": 16000},
        }
        prompts = self.processor(text=[prefix] * len(rows), **common)
        batch = prompts
        if labels:
            batch = self.processor(
                text=[
                    prefix + r["text"] + self.processor.tokenizer.eos_token
                    for r in rows
                ],
                **common,
            )
            batch["labels"] = transcript_labels(
                batch["input_ids"],
                batch["attention_mask"],
                prompts["input_ids"],
                prompts["attention_mask"],
            )
        if training and self.augmentation:
            features = batch["input_features"].clone()
            # Qwen packs features along its final time axis; mask only that axis.
            width = features.shape[-1]
            for _ in range(max(1, round(width * 0.05 / 10))):
                start = random.randrange(max(1, width - 10 + 1))
                features[..., start : start + 10] = 0
            batch["input_features"] = features
        return dict(batch)


def evaluate(model, processor, collate, rows, output, qwen, beams=1):
    import torch

    model.eval()
    groups = defaultdict(list)
    for row in rows:
        groups[row["source_id"]].append(row)
    result, errors, chars, seconds = [], 0, 0, 0.0
    for source, group in groups.items():
        batch = {
            k: v.to("cuda")
            for k, v in collate(group, training=False, labels=False).items()
        }
        torch.cuda.synchronize()
        start = time.monotonic()
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
            if qwen:
                ids = model.generate(
                    **batch,
                    max_new_tokens=256,
                    do_sample=False,
                    num_beams=beams,
                    use_cache=True,
                )
                texts = processor.batch_decode(
                    ids[:, batch["input_ids"].shape[1] :], skip_special_tokens=True
                )
            else:
                ids = model.generate(
                    **batch,
                    max_new_tokens=256,
                    do_sample=False,
                    num_beams=beams,
                    use_cache=True,
                    language="vi",
                    task="transcribe",
                    return_timestamps=False,
                )
                texts = processor.batch_decode(ids, skip_special_tokens=True)
        torch.cuda.synchronize()
        elapsed = time.monotonic() - start
        seconds += elapsed
        for row, text in zip(group, texts, strict=True):
            text = text.split("<asr_text>")[-1].strip() if qwen else text.strip()
            ref, hyp = normalized_text(row["text"]), normalized_text(text)
            errors += edit_distance(ref, hyp)
            chars += len(ref)
            result.append(
                {
                    "clip": row["clip"],
                    "source_id": source,
                    "turn": row["turn"],
                    "text": text,
                    "fold": row["fold"],
                    "elapsed_seconds": elapsed / len(group),
                }
            )
    output = Path(output)
    output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in result))
    model.train()
    return {
        "cer": errors / chars,
        "clips": len(rows),
        "sources": len(groups),
        "decode_seconds_per_clip": seconds / len(rows),
        "decode_seconds_per_sample": seconds / len(groups),
        "empty": sum(not r["text"] for r in result),
    }


def train(args):
    from v22_asr_parallel import FinalParallel

    world_size = getattr(args, "world_size", 1)
    if world_size != 1 and (
        args.mode != "final" or not args.candidate.startswith("W-")
    ):
        raise ValueError("Parallel fitting is only for the final Whisper recipe")
    parallel = FinalParallel(
        getattr(args, "rank", 0), world_size, getattr(args, "rendezvous", None)
    )
    try:
        return train_replica(args, parallel)
    finally:
        parallel.close()


def train_replica(args, parallel):
    import torch
    from transformers import (
        Adafactor,
        AutoModelForMultimodalLM,
        AutoProcessor,
        WhisperForConditionalGeneration,
        WhisperProcessor,
        get_cosine_schedule_with_warmup,
        get_linear_schedule_with_warmup,
    )

    started = time.monotonic()
    if getattr(args, "wpl_all_stage", None):
        from v23_asr_wpl import validate_stage

        validate_stage(args)
    augmentation_profile = None
    if getattr(args, "augmentation_profile", None):
        from v23_asr_augmentation import load_profile, validate_arguments

        training_scope = validate_arguments(args)
        augmentation_profile = load_profile(
            args.augmentation_profile,
            receipt_path=Path(args.output) / "augmentation-receipts.jsonl",
            training_scope=training_scope,
        )
        # Whisper's model-side SpecAugment uses the NumPy global RNG.
        import numpy as np

        np.random.seed(2026)
    if args.candidate == "ASR2" and args.mode != "crossfit":
        raise ValueError("The unchanged ASR2 recipe is only a crossfit fallback")
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Expose exactly one CUDA GPU per ASR process")
    random.seed(2026 + parallel.rank)
    torch.manual_seed(2026)
    torch.set_num_threads(2)
    output = Path(args.output)
    if parallel.primary:
        output.mkdir(parents=True, exist_ok=False)
    parallel.barrier()
    data = Path(args.data)
    manifest = json.loads((data / "manifest.json").read_text())
    with (data / "clips.jsonl").open("rb") as handle:
        if (
            hashlib.file_digest(handle, "sha256").hexdigest()
            != manifest["clips_sha256"]
        ):
            raise ValueError("Frozen clip manifest changed")
    rows = [
        json.loads(line) for line in (data / "clips.jsonl").read_text().splitlines()
    ]
    train_rows, dev = select_records(rows, args.mode, args.fold)
    resume = None
    resume_checkpoint = getattr(args, "resume_checkpoint", None)
    final_stage = getattr(args, "final_stage_continuation", False)
    wpl_stage = getattr(args, "wpl_all_stage", None)
    if wpl_stage and resume_checkpoint:
        from v23_asr_wpl import parent

        resume = parent(resume_checkpoint, manifest["clips_sha256"], args.revision, wpl_stage)
    elif final_stage:
        from v22_asr_resume import read_final_stage

        if (not resume_checkpoint or args.mode != "final" or args.candidate != "W-PM"
                or args.epochs != 6 or args.lr_multiplier != 0.5
                or parallel.world_size != 1):
            raise ValueError("Final continuation requires W-PM epochs five-six at LR1e-5")
        resume = read_final_stage(resume_checkpoint, manifest["clips_sha256"], args.revision)
    elif resume_checkpoint:
        from v22_asr_resume import read_parent

        if args.mode != "screen" or args.candidate not in {"W-PM", "W-PL"} or parallel.world_size != 1:
            raise ValueError("Continuation is for the two approved held-out Whisper arms")
        resume = read_parent(resume_checkpoint, args.candidate, manifest["clips_sha256"],
                             getattr(args, "allow_weights_only", False))
        if not resume["epoch"] <= args.epochs <= 8:
            raise ValueError("Require remaining approved epochs")
    if resume and resume["identity"].get("augmentation_profile") != (
        augmentation_profile.identity if augmentation_profile else None
    ):
        raise ValueError("Exact resume cannot add, remove or change augmentation")
    repo, lr, default_batch = RECIPES[args.candidate]
    lr *= args.lr_multiplier
    batch_size = args.batch_size or default_batch
    effective_batch = 8 if args.candidate == "ASR2" else 16
    if effective_batch % (batch_size * parallel.world_size):
        raise ValueError("Microbatch must divide the declared effective batch")
    if len(train_rows) % parallel.world_size:
        raise ValueError("Do not pad or omit final-fit clips across replicas")
    qwen = args.candidate in {"Q-X", "ASR2"}
    initial_weights = None
    if qwen:
        if not args.qwen_model:
            raise ValueError("Q-X requires the pinned ASR2 native checkpoint")
        if args.mode == "crossfit" and not args.crossfit_base_only:
            raise ValueError(
                "Crossfit must start from the pretrained base, never full-train ASR2"
            )
        with (Path(args.qwen_model) / "model.safetensors").open("rb") as handle:
            initial_weights = hashlib.file_digest(handle, "sha256").hexdigest()
        require_crossfit_base(args.mode, qwen, initial_weights)
        from peft import LoraConfig, get_peft_model

        processor = AutoProcessor.from_pretrained(
            args.qwen_model, local_files_only=True
        )
        model = AutoModelForMultimodalLM.from_pretrained(
            args.qwen_model,
            dtype=torch.float16,
            attn_implementation="sdpa",
            local_files_only=True,
        ).cuda()
        adapter = adapter_recipe(args.candidate, [n for n, _ in model.named_modules()])
        model = get_peft_model(
            model,
            LoraConfig(
                lora_dropout=0.05,
                bias="none",
                **adapter,
            ),
        )
        optimizer_name = "AdamW"
    else:
        source = resume_checkpoint or repo
        options = {"local_files_only": True} if resume else {"revision": args.revision}
        processor = WhisperProcessor.from_pretrained(
            source, **options, language="vi", task="transcribe"
        )
        model = WhisperForConditionalGeneration.from_pretrained(
            source,
            **options,
            dtype=torch.float32,
            attn_implementation="sdpa",
        ).cuda()
        model.config.apply_spec_augment = True
        model.config.mask_time_prob = 0.05
        model.config.mask_time_length = 10
        model.config.mask_feature_prob = 0.0
        if augmentation_profile:
            for name, value in augmentation_profile.identity["specaugment"].items():
                setattr(model.config, name, value)
        model.generation_config.forced_decoder_ids = None
        optimizer_name = (
            "Adafactor fixed LR; factored states fit full FP32 parameters on T4"
        )
    model.config.use_cache = False
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    if parallel.primary:
        processor.save_pretrained(output / "processor")
    parameters = [p for p in model.parameters() if p.requires_grad]
    optimizer = (
        torch.optim.AdamW(
            parameters, lr=lr, weight_decay=0 if args.candidate == "ASR2" else 0.01
        )
        if qwen
        else Adafactor(
            parameters,
            lr=lr,
            scale_parameter=False,
            relative_step=False,
            warmup_init=False,
        )
    )
    updates_per_epoch = math.ceil(len(train_rows) / effective_batch)
    first_epoch = resume["epoch"] if resume else 1
    total_updates = (args.epochs - first_epoch + 1) * updates_per_epoch
    if resume and resume["resume_mode"] == "exact":
        if resume["identity"]["learning_rate"] != lr or resume["identity"]["epochs"] != args.epochs:
            raise ValueError("Exact resume cannot silently change LR or epoch target")
        total_updates = resume["identity"]["schedule_total_updates"]
    fallback = args.candidate == "ASR2"
    scheduler_factory = (
        get_cosine_schedule_with_warmup if fallback else get_linear_schedule_with_warmup
    )
    scheduler = scheduler_factory(
        optimizer, math.ceil(total_updates * (0.05 if fallback else 0.1)), total_updates
    )
    scaler = torch.amp.GradScaler("cuda", init_scale=128)
    collate = Collator(
        processor,
        data,
        qwen,
        getattr(model.config, "decoder_start_token_id", None),
        augmentation=args.candidate != "ASR2",
        waveform_augmentation=augmentation_profile,
    )
    identity = {
        "candidate": args.candidate,
        "repo": repo,
        "revision": args.revision,
        "mode": args.mode,
        "fold": args.fold,
        "epochs": args.epochs,
        "learning_rate": lr,
        "batch_size": batch_size,
        "effective_batch": effective_batch,
        "world_size": parallel.world_size,
        "optimizer": optimizer_name,
        "scheduler": "cosine-5pct-warmup" if fallback else "linear-10pct-warmup",
        "schedule_total_updates": total_updates,
        "resume_mode": resume["resume_mode"] if resume else None,
        "resume_epoch": first_epoch if resume else None,
        "parent_resume_sha256": resume.get("parent_resume_sha256") if resume else None,
        "augmentation": not fallback,
        "autocast_weight_cache": False,
        "train_clips": len(train_rows),
        "dev_clips": len(dev),
        "manifest_sha256": manifest["clips_sha256"],
        "params": sum(p.numel() for p in model.parameters()),
        "trainable_params": sum(p.numel() for p in parameters),
        "gpu": torch.cuda.get_device_name(),
        "max_seconds": None if getattr(args, "finish_fixed_epochs", False) else args.max_seconds,
        "initial_weights_sha256": initial_weights,
        "train_sources_sha256": hashlib.sha256(
            "\n".join(sorted({r["source_id"] for r in train_rows})).encode()
        ).hexdigest(),
        "evaluation_sources_sha256": hashlib.sha256(
            "\n".join(sorted({r["source_id"] for r in dev})).encode()
        ).hexdigest(),
    }
    if augmentation_profile:
        identity["augmentation_profile"] = augmentation_profile.identity
    if wpl_stage:
        identity["wpl_all_stage"] = wpl_stage
    if parallel.primary:
        atomic_json(output / "identity.json", identity)
        print(json.dumps(identity), flush=True)
    best, step, skipped, smoke_done = float("inf"), 0, 0, False
    coverage = {"encoder": False, "decoder": False}
    required_coverage = {"decoder"} if args.candidate == "ASR2" else set(coverage)
    model.train()
    training_model = parallel.wrap(model)
    # Keep the same global order on both replicas despite different augmentations.
    order_rng = random.Random(2026) if parallel.world_size > 1 else random
    optimizer.zero_grad(set_to_none=True)
    cursor = 0
    if resume:
        best, step, skipped = resume["best_cer"], resume["step"], resume.get("skipped", 0)
        cursor = resume["cursor"]
        if resume["resume_mode"] == "exact":
            from v22_asr_resume import restore

            train_rows, restored = restore(resume_checkpoint, optimizer, scheduler, scaler, train_rows)
            smoke_done, coverage = restored["smoke_done"], restored["coverage"]
            if augmentation_profile:
                augmentation_profile.load_state_dict(restored.get("augmentation_state"))
        if not final_stage and args.mode == "screen":
            # Held-out continuation retains its starting best if later epochs regress.
            import shutil

            shutil.copytree(resume_checkpoint, output / "best")
            parent_best = Path(resume_checkpoint).parent / "best.json"
            if parent_best.exists():
                shutil.copyfile(parent_best, output / "best.json")
    for epoch in range(first_epoch, args.epochs + 1):
        if not (resume and epoch == first_epoch and resume.get("shuffled", False)):
            order_rng.shuffle(train_rows)
        for start in range(cursor if epoch == first_epoch else 0, len(train_rows), effective_batch):
            if parallel.flag(training_budget_exhausted(args, time.monotonic() - started)):
                if parallel.primary:
                    if getattr(args, "save_resume", False):
                        from v22_asr_resume import save

                        save(output / "latest", model, processor, optimizer, scheduler, scaler, identity,
                             epoch=epoch, cursor=start, step=step, best=best, skipped=skipped,
                             order=train_rows, smoke_done=smoke_done, coverage=coverage, shuffled=True,
                             augmentation_state=augmentation_profile.state_dict() if augmentation_profile else None)
                    atomic_json(
                        output / "budget-stop.json",
                        {
                            "epoch": epoch,
                            "step": step,
                            "elapsed": time.monotonic() - started,
                            "best_cer": best if math.isfinite(best) else None,
                        },
                    )
                return
            chunk = train_rows[start : start + effective_batch]
            from v22_asr_parallel import partition

            local_chunk = partition(chunk, parallel.rank, parallel.world_size)
            losses = []
            for offset in range(0, len(local_chunk), batch_size):
                micro = local_chunk[offset : offset + batch_size]
                batch = {k: v.cuda() for k, v in collate(micro).items()}
                # Full FP32 parameters and gradients already occupy about 12 GB
                # for large Whisper. Do not retain another FP16 weight copy
                # across checkpointed layers and accumulation microbatches.
                with parallel.accumulation(
                    training_model, offset + batch_size >= len(local_chunk)
                ):
                    with torch.autocast(
                        "cuda", dtype=torch.float16, cache_enabled=False
                    ):
                        loss = training_model(**batch).loss
                    if not torch.isfinite(loss):
                        raise FloatingPointError("Non-finite ASR training loss")
                    losses.append(float(loss.detach()))
                    # DDP averages ranks; recover the original global-batch weight.
                    weight = len(micro) * parallel.world_size / len(chunk)
                    scaler.scale(loss * weight).backward()
            scaler.unscale_(optimizer)
            for name, p in (
                []
                if all(coverage[k] for k in required_coverage)
                else model.named_parameters()
            ):
                if (
                    p.grad is not None
                    and torch.isfinite(p.grad).all()
                    and bool(p.grad.abs().max() > 0)
                ):
                    if "encoder" in name or "audio_tower" in name:
                        coverage["encoder"] = True
                    if "decoder" in name or "language_model" in name:
                        coverage["decoder"] = True
            torch.nn.utils.clip_grad_norm_(parameters, 1.0)
            old_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            if scaler.get_scale() < old_scale:
                skipped += 1
            else:
                scheduler.step()
                step += 1
            optimizer.zero_grad(set_to_none=True)
            elapsed = time.monotonic() - started
            progress = {
                "epoch": epoch,
                "step": step,
                "loss": sum(losses) / len(losses),
                "elapsed": elapsed,
                "skipped": skipped,
                "gradient_coverage": coverage,
                "peak_gib": torch.cuda.max_memory_allocated() / 1024**3,
            }
            if step % 10 == 0 and parallel.primary:
                atomic_json(output / "progress.json", progress)
                print(json.dumps(progress), flush=True)
            if parallel.flag(
                not smoke_done and elapsed >= args.smoke_seconds and step >= 2
            ):
                if parallel.primary:
                    smoke = evaluate(
                        model,
                        processor,
                        collate,
                        train_rows[:20] if wpl_stage else dev[:8],
                        output / "smoke-transcripts.jsonl",
                        qwen,
                    )
                    if (
                        not all(coverage[k] for k in required_coverage)
                        or smoke["empty"]
                    ):
                        raise ValueError(
                            "Smoke failed encoder/decoder gradients or non-empty decoding"
                        )
                    atomic_json(
                        output / "smoke.json", {"passed": True, **progress, **smoke}
                    )
                parallel.barrier()
                smoke_done = True
        if wpl_stage == "initial" and epoch == 1:
            from v22_asr_resume import save

            save(output / "latest", model, processor, optimizer, scheduler, scaler, identity,
                 epoch=2, cursor=0, step=step, best=best, skipped=skipped,
                 order=train_rows, smoke_done=smoke_done, coverage=coverage)
            atomic_json(output / "stage-complete.json",
                        {"epoch": 1, "schedule_epochs": 8, "smoke_passed": smoke_done})
            return
        if not evaluation_epoch(args.mode, epoch, args.epochs):
            continue
        if not parallel.primary:
            parallel.barrier()
            continue
        metric = evaluate(
            model,
            processor,
            collate,
            dev,
            output / f"epoch-{epoch:02d}-transcripts.jsonl",
            qwen,
        )
        metric.update(
            epoch=epoch, step=step, elapsed=time.monotonic() - started, skipped=skipped
        )
        with (output / "metrics.jsonl").open("a") as handle:
            handle.write(json.dumps(metric) + "\n")
        print(json.dumps(metric), flush=True)
        improved = metric["cer"] < best
        if improved:
            best = metric["cer"]
            model.save_pretrained(
                output / "best", safe_serialization=True, max_shard_size="4GB"
            )
            processor.save_pretrained(output / "best")
            atomic_json(output / "best.json", {**identity, **metric})
        if getattr(args, "save_resume", False):
            from v22_asr_resume import save

            save(output / "latest", model, processor, optimizer, scheduler, scaler, identity,
                 epoch=epoch + 1, cursor=0, step=step, best=best, skipped=skipped,
                 order=train_rows, smoke_done=smoke_done, coverage=coverage,
                 augmentation_state=augmentation_profile.state_dict() if augmentation_profile else None)
            if improved:
                import shutil

                # The resume hashes cover the exact saved model bytes as well.
                shutil.copytree(output / "latest", output / "best", dirs_exist_ok=True)
        parallel.barrier()
    if parallel.primary:
        atomic_json(
            output / "complete.json",
            {
                "epochs": args.epochs,
                "best_cer": best,
                "elapsed": time.monotonic() - started,
                "smoke_passed": smoke_done,
            },
        )
    parallel.barrier()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--candidate", choices=RECIPES, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--qwen-model")
    parser.add_argument(
        "--mode", choices=["screen", "crossfit", "final"], default="screen"
    )
    parser.add_argument("--fold", type=int, choices=[0, 1])
    parser.add_argument("--crossfit-base-only", action="store_true")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--world-size", type=int, choices=[1, 2], default=1)
    parser.add_argument("--rank", type=int, choices=[0, 1], default=0)
    parser.add_argument("--rendezvous")
    parser.add_argument("--lr-multiplier", type=float, default=1.0)
    parser.add_argument("--resume-checkpoint")
    parser.add_argument("--final-stage-continuation", action="store_true")
    parser.add_argument("--wpl-all-stage", choices=["initial", "continuation", "low_lr"])
    parser.add_argument("--allow-weights-only", action="store_true")
    parser.add_argument("--save-resume", action="store_true")
    parser.add_argument("--augmentation-profile")
    parser.add_argument("--smoke-seconds", type=float, default=600)
    parser.add_argument("--max-seconds", type=float, default=13500)
    parser.add_argument("--finish-fixed-epochs", action="store_true")
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
