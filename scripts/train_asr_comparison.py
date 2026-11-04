"""Kaggle-only ASR comparison: mandatory preflight, two epochs, heldout selection.

Whisper uses encoder/decoder attention LoRA; Gipformer uses full pruned RNN-T
fine-tuning. No public-test records, LLM changes or portal submissions occur here.
"""

import argparse
import copy
import json
import math
import random
import shutil
import sys
import time
import wave
from pathlib import Path

from asr_comparison_common import (
    audit_gipformer_labels,
    digest,
    enforce_parameter_budget,
    gipformer_has_ctc,
    gipformer_training_text,
    normalize,
    score_transcripts,
    verified_split,
    write_json,
)


def read_audio(path):
    import numpy as np

    with wave.open(str(path)) as audio:
        return (
            np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(
                "float32"
            )
            / 32768
        )


def seed_all(seed):
    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class WhisperBackend:
    def __init__(self, model_dir, spec, scratch):
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        self.torch, self.spec, self.scratch = torch, spec, scratch
        self.processor = WhisperProcessor.from_pretrained(
            model_dir, local_files_only=True, language="vi", task="transcribe"
        )
        base = WhisperForConditionalGeneration.from_pretrained(
            model_dir,
            local_files_only=True,
            torch_dtype=torch.float16,
            attn_implementation="sdpa",
        )
        self.base_parameters = sum(p.numel() for p in base.parameters())
        if self.base_parameters != spec["expected_unique_parameters"]:
            raise ValueError(
                f"Unexpected Whisper parameter count: {self.base_parameters}"
            )
        base.config.use_cache = False
        base.generation_config.forced_decoder_ids = None
        base.generation_config.language = "vi"
        base.generation_config.task = "transcribe"
        base.generation_config.do_sample = False
        base.generation_config.num_beams = 1
        # Generic PeftModel avoids the input_ids wrapper used by text seq2seq.
        self.model = get_peft_model(
            base,
            LoraConfig(
                r=spec["rank"],
                lora_alpha=spec["alpha"],
                lora_dropout=spec["dropout"],
                target_modules=spec["target_modules"],
                bias="none",
            ),
        ).to("cuda")
        self.model.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        self.cache = {}

    def features(self, row):
        key = row["audio"]
        if key not in self.cache:
            result = self.processor.feature_extractor(
                read_audio(key),
                sampling_rate=16000,
                return_tensors="pt",
                return_attention_mask=True,
            )
            self.cache[key] = {k: v for k, v in result.items()}
        return {
            k: v.to(
                "cuda", dtype=self.torch.float16 if k == "input_features" else v.dtype
            )
            for k, v in self.cache[key].items()
        }

    def loss(self, row):
        labels = self.processor.tokenizer(
            row["text"], return_tensors="pt"
        ).input_ids.to("cuda")
        if labels[0, 0].item() == self.model.config.decoder_start_token_id:
            labels = labels[:, 1:]
        if labels.shape[-1] >= self.model.config.max_target_positions:
            raise ValueError(
                "Transcript exceeds Whisper decoder length; no silent truncation"
            )
        return self.model(**self.features(row), labels=labels).loss

    def transcribe(self, row):
        with self.torch.inference_mode():
            tokens = self.model.generate(
                **self.features(row),
                language="vi",
                task="transcribe",
                do_sample=False,
                num_beams=1,
                max_new_tokens=256,
                max_time=30,
                use_cache=True,
                return_timestamps=False,
            )
        return self.processor.batch_decode(tokens, skip_special_tokens=True)[0].strip()

    def export(self, destination):
        # Merge a copy; the original adapter and optimizer remain resumable.
        destination.mkdir(parents=True, exist_ok=True)
        merged = copy.deepcopy(self.model).to("cpu").merge_and_unload(safe_merge=True)
        merged.config.use_cache = True
        merged.generation_config.forced_decoder_ids = None
        merged.save_pretrained(destination, safe_serialization=True)
        self.processor.save_pretrained(destination)
        del merged

    def reload_probe(self, destination, row):
        from transformers import WhisperForConditionalGeneration

        model = (
            WhisperForConditionalGeneration.from_pretrained(
                destination,
                local_files_only=True,
                torch_dtype=self.torch.float16,
                attn_implementation="sdpa",
            )
            .to("cuda")
            .eval()
        )
        with self.torch.inference_mode():
            tokens = model.generate(
                **self.features(row),
                language="vi",
                task="transcribe",
                do_sample=False,
                num_beams=1,
                max_new_tokens=256,
                max_time=30,
                use_cache=True,
                return_timestamps=False,
            )
        text = self.processor.batch_decode(tokens, skip_special_tokens=True)[0].strip()
        del model
        self.torch.cuda.empty_cache()
        if not normalize(text):
            raise ValueError("Reloaded Whisper exported an empty smoke transcript")
        return {"reload_transcription_nonempty": True}


class GipformerBackend:
    def __init__(self, model_dir, spec, scratch, icefall):
        import torch

        self.torch, self.scratch, self.spec, self.model_dir = (
            torch,
            scratch,
            spec,
            Path(model_dir),
        )
        recipe = icefall / "egs/librispeech/ASR/zipformer"
        sys.path[:0] = [str(recipe), str(recipe.parent), str(icefall)]
        # Only use upstream path setup; real lhotse is installed for training.
        import k2
        import kaldifeat
        import sentencepiece as spm
        from train import add_model_arguments, get_model, get_params, set_batch_count

        self.k2, self.get_model, self.set_batch_count = k2, get_model, set_batch_count
        table = k2.SymbolTable.from_file(str(self.model_dir / "tokens.txt"))
        parser = argparse.ArgumentParser()
        add_model_arguments(parser)
        params = get_params()
        params.update(vars(parser.parse_args([])))
        params.context_size = 2
        params.blank_id, params.unk_id = table["<blk>"], table["<unk>"]
        params.vocab_size = sum(not s.startswith("#") for s in table.symbols)
        params.causal = False
        params.chunk_size = "-1"
        checkpoint = torch.load(
            self.model_dir / "model.pt", map_location="cpu", weights_only=False
        )
        state = checkpoint.get("model", checkpoint)
        params.use_ctc = gipformer_has_ctc(state)
        self.params = params
        self.model = get_model(params)
        missing, unexpected = self.model.load_state_dict(state, strict=False)
        # Some inference releases omit training-only simple-loss projections.
        allowed = ("simple_am_proj.", "simple_lm_proj.")
        critical_missing = [key for key in missing if not key.startswith(allowed)]
        if critical_missing or unexpected:
            raise ValueError(
                f"Gipformer architecture mismatch: missing={critical_missing}, unexpected={unexpected}"
            )
        self.load_audit = {
            "missing_training_only": missing,
            "unexpected": unexpected,
            "retained_frozen_ctc": params.use_ctc,
        }
        if params.use_ctc:
            # This experiment optimizes RNN-T. Preserve the pretrained CTC head
            # byte-for-byte, include it in parameter/export audits, and avoid
            # computing an unused auxiliary objective on each training sample.
            self.model.ctc_output.requires_grad_(False)
            self.model.use_ctc = False
        self.base_parameters = sum(p.numel() for p in self.model.parameters())
        if self.base_parameters != spec["expected_unique_parameters"]:
            raise ValueError(
                f"Unexpected Gipformer architecture size: {self.base_parameters}"
            )
        self.model.to("cuda")
        self.set_batch_count(self.model, 200000)
        self.sp = spm.SentencePieceProcessor(
            model_file=str(self.model_dir / "bpe.model")
        )
        options = kaldifeat.FbankOptions()
        options.device = torch.device("cpu")
        options.frame_opts.dither = 0
        options.frame_opts.snip_edges = False
        options.frame_opts.samp_freq = 16000
        options.mel_opts.num_bins = 80
        options.mel_opts.high_freq = -400
        self.fbank = kaldifeat.Fbank(options)
        self.cache = {}

    def features(self, row):
        key = row["audio"]
        if key not in self.cache:
            with self.torch.no_grad():
                self.cache[key] = self.fbank([self.torch.from_numpy(read_audio(key))])[
                    0
                ]
        features = self.cache[key].unsqueeze(0).to("cuda")
        return features, self.torch.tensor(
            [features.shape[1]], device="cuda", dtype=self.torch.int64
        )

    def loss(self, row):
        features, lengths = self.features(row)
        labels = self.sp.encode(gipformer_training_text(row["text"]), out_type=int)
        if not labels or self.params.blank_id in labels:
            raise ValueError("Gipformer label is empty or contains a blank token")
        targets = self.k2.RaggedTensor([labels])
        simple, pruned, *_ = self.model(
            x=features,
            x_lens=lengths,
            y=targets,
            prune_range=5,
            am_scale=0.0,
            lm_scale=0.0,
        )
        # icefall returns losses summed over the batch; batch size is one.
        return 0.5 * simple + pruned

    def transcribe(self, row):
        from beam_search import greedy_search_batch

        features, lengths = self.features(row)
        with (
            self.torch.inference_mode(),
            self.torch.autocast("cuda", dtype=self.torch.float16),
        ):
            encoded, encoded_lengths = self.model.forward_encoder(features, lengths)
            tokens = greedy_search_batch(
                model=self.model, encoder_out=encoded, encoder_out_lens=encoded_lengths
            )
        return self.sp.decode(tokens[0]).strip()

    def export(self, destination):
        destination.mkdir(parents=True, exist_ok=True)
        state = {
            key: value.detach().cpu() for key, value in self.model.state_dict().items()
        }
        self.torch.save({"model": state}, destination / "model.pt")
        for name in ("bpe.model", "tokens.txt", "config.json"):
            shutil.copy2(self.model_dir / name, destination / name)
        write_json(
            destination / "architecture.json",
            {
                key: value
                for key, value in self.params.items()
                if isinstance(value, (str, int, float, bool))
            },
        )

    def reload_probe(self, destination, row):
        # Reload exact exported tensors into the same declared architecture.
        state = self.torch.load(
            destination / "model.pt", map_location="cpu", weights_only=True
        )["model"]
        self.model.load_state_dict(state, strict=True)
        self.model.eval()
        text = self.transcribe(row)
        if not normalize(text):
            raise ValueError("Reloaded Gipformer exported an empty smoke transcript")
        return {
            "reload_transcription_nonempty": True,
            "checkpoint_load": self.load_audit,
        }


def evaluate(backend, rows, path):
    import torch

    backend.model.eval()
    predictions, durations = [], []
    with path.open("w", encoding="utf-8") as handle:
        for index, row in enumerate(rows):
            torch.cuda.synchronize()
            started = time.monotonic()
            text = backend.transcribe(row)
            torch.cuda.synchronize()
            elapsed = time.monotonic() - started
            durations.append(elapsed)
            predictions.append((row["text"], text))
            # Private heldout predictions, never include labels in exported runtime.
            handle.write(
                json.dumps(
                    {"index": index, "hypothesis": text, "seconds": elapsed},
                    ensure_ascii=False,
                )
                + "\n"
            )
            if (index + 1) % 50 == 0:
                print(
                    json.dumps(
                        {"stage": "heldout", "done": index + 1, "total": len(rows)}
                    ),
                    flush=True,
                )
    durations.sort()
    return {
        **score_transcripts(predictions),
        "samples": len(rows),
        "empty_normalized_predictions": sum(
            not normalize(hypothesis) for _, hypothesis in predictions
        ),
        "mean_seconds": sum(durations) / len(durations),
        "p95_seconds": durations[math.ceil(0.95 * len(durations)) - 1],
        "asr_over_30_seconds": sum(value > 30 for value in durations),
    }


def trainable_state(model):
    return {
        name: value.detach().cpu().clone()
        for name, value in model.named_parameters()
        if value.requires_grad
    }


def restore_trainable(model, state):
    import torch

    with torch.no_grad():
        for name, value in model.named_parameters():
            if value.requires_grad:
                value.copy_(state[name].to(value.device))


def update(backend, rows, optimizer, scaler):
    import numpy as np
    import torch

    backend.model.train()
    rng = (
        random.getstate(),
        np.random.get_state(),
        torch.get_rng_state(),
        torch.cuda.get_rng_state_all(),
    )
    buffers = {
        name: value.detach().clone() for name, value in backend.model.named_buffers()
    }
    for attempt in range(16):
        if attempt:
            random.setstate(rng[0])
            np.random.set_state(rng[1])
            torch.set_rng_state(rng[2])
            torch.cuda.set_rng_state_all(rng[3])
            with torch.no_grad():
                for name, value in backend.model.named_buffers():
                    value.copy_(buffers[name])
        optimizer.zero_grad(set_to_none=True)
        losses = []
        for row in rows:
            with torch.autocast("cuda", dtype=torch.float16):
                loss = backend.loss(row)
            if not torch.isfinite(loss):
                raise FloatingPointError(
                    "Non-finite ASR loss; no sample or optimizer update was skipped"
                )
            losses.append(float(loss.detach()))
            scaler.scale(loss / len(rows)).backward()
        scaler.unscale_(optimizer)
        norm = torch.nn.utils.clip_grad_norm_(
            [p for p in backend.model.parameters() if p.requires_grad], 5.0
        )
        if not torch.isfinite(norm):
            previous = scaler.get_scale()
            scaler.update(new_scale=previous * 0.5)
            print(
                json.dumps(
                    {
                        "stage": "amp-retry",
                        "attempt": attempt + 1,
                        "old_scale": previous,
                        "new_scale": scaler.get_scale(),
                        "batch_examples": len(rows),
                        "skipped_examples": 0,
                    }
                ),
                flush=True,
            )
            continue
        scaler.step(optimizer)
        scaler.update()
        return sum(losses) / len(losses)
    raise FloatingPointError(
        "Gradient still non-finite after 16 lower-scale retries of the same batch"
    )


def save_resume(backend, optimizer, scaler, path, progress, provenance):
    import torch

    path.mkdir(parents=True, exist_ok=True)
    temporary = path / "checkpoint.pt.tmp"
    torch.save(
        {
            "trainable": trainable_state(backend.model),
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "progress": progress,
            "provenance": provenance,
            "python_rng": random.getstate(),
            "torch_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all(),
        },
        temporary,
    )
    temporary.replace(path / "checkpoint.pt")
    write_json(path / "progress.json", progress)


def run(args):
    import torch

    started = time.monotonic()
    if not torch.cuda.is_available() or not Path("/kaggle").exists():
        raise RuntimeError("Model training and export are restricted to Kaggle CUDA")
    torch.set_num_threads(2)
    config = json.loads(args.config.read_text())
    spec = config["models"][args.model_key]
    args.output.mkdir(parents=True, exist_ok=True)
    scratch = args.scratch
    scratch.mkdir(parents=True, exist_ok=True)
    records = verified_split(args.data, config)
    label_audit = None
    if spec["family"] == "gipformer":
        import sentencepiece as spm

        tokenizer = spm.SentencePieceProcessor(model_file=str(args.model / "bpe.model"))
        label_audit = {
            split: audit_gipformer_labels(
                rows, tokenizer, spec["maximum_unknown_fraction"]
            )
            for split, rows in records.items()
        }
        write_json(args.output / "label-audit.json", label_audit)
        print(json.dumps({"stage": "label-audit", **label_audit}), flush=True)
    seed_all(config["seed"])
    backend = (
        WhisperBackend(args.model, spec, scratch)
        if spec["family"] == "whisper"
        else GipformerBackend(args.model, spec, scratch, args.icefall)
    )
    trainable = sum(p.numel() for p in backend.model.parameters() if p.requires_grad)
    # Check before merge as well, allowing for an unmerged adapter at runtime.
    deployed = backend.base_parameters + (
        trainable if spec["family"] == "whisper" else 0
    )
    total = enforce_parameter_budget(deployed, config)
    provenance = {
        "model_key": args.model_key,
        "repo_id": spec["repo_id"],
        "revision": spec["revision"],
        "data_manifest_sha256": config["data_manifest_sha256"],
        "config_sha256": digest(args.config),
        "trainer_sha256": digest(__file__),
        "common_sha256": digest(Path(__file__).with_name("asr_comparison_common.py")),
        "source_split_counts": {name: len(rows) for name, rows in records.items()},
        "base_parameters": backend.base_parameters,
        "trainable_parameters": trainable,
        "llm_parameters_conservative": config["llm_parameters_conservative"],
        "total_parameters_before_merge": total,
        "gpu": torch.cuda.get_device_name(0),
        "torch": torch.__version__,
        "model_spec": spec,
        "epochs": config["epochs"],
        "accumulation": config["accumulation"],
        "amp_initial_loss_scale": spec.get("loss_scale", 65536.0),
        "seed": config["seed"],
        "label_audit": label_audit,
    }
    write_json(args.output / "provenance.json", provenance)
    parameters = [p for p in backend.model.parameters() if p.requires_grad]

    def optimizer_new():
        return torch.optim.AdamW(
            parameters, lr=spec["learning_rate"], weight_decay=0.01
        )

    def scaler_new():
        # icefall's Zipformer recipe starts AMP at scale 1.0, unlike the
        # default Transformer scale. Keep that upstream numerical safeguard.
        return torch.amp.GradScaler("cuda", init_scale=spec.get("loss_scale", 65536.0))

    # Full uses this exact preflight too. Smoke updates are rolled back before
    # full training so changing MODE cannot change the training trajectory.
    initial = trainable_state(backend.model)
    optimizer = optimizer_new()
    scaler = scaler_new()
    extremes = sorted(records["train"], key=lambda row: row["seconds"])
    first_order = list(range(len(records["train"])))
    random.Random(config["seed"]).shuffle(first_order)
    smoke_rows = [
        extremes[0],
        extremes[-1],
        *[records["train"][index] for index in first_order[:14]],
    ]
    before = sum(float(value.float().square().sum()) for value in initial.values())
    for step in range(2):
        loss = update(backend, smoke_rows[step * 8 : (step + 1) * 8], optimizer, scaler)
        print(
            json.dumps({"stage": "preflight", "step": step + 1, "loss": loss}),
            flush=True,
        )
    changed = any(
        not torch.equal(value.detach().cpu(), initial[name])
        for name, value in backend.model.named_parameters()
        if value.requires_grad
    )
    if not changed or not math.isfinite(before):
        raise ValueError("Preflight did not produce a finite parameter update")
    backend.model.eval()
    smoke_export = scratch / "smoke-export"
    backend.export(smoke_export)
    smoke = backend.reload_probe(smoke_export, records["train-heldout"][0])
    write_json(
        args.output / "preflight.json",
        {
            "status": "passed",
            "optimizer_steps": 2,
            "changed_parameters": changed,
            "longest_audio_seconds": extremes[-1]["seconds"],
            "parameter_budget_passed": True,
            **smoke,
        },
    )
    restore_trainable(backend.model, initial)
    del initial, optimizer, scaler
    torch.cuda.empty_cache()
    shutil.rmtree(smoke_export)
    seed_all(config["seed"])
    if args.mode == "preflight":
        write_json(
            args.output / "summary.json",
            {
                "status": "preflight-complete",
                "training_completed": False,
                "provenance": provenance,
                "elapsed_seconds": time.monotonic() - started,
            },
        )
        return

    optimizer, scaler = optimizer_new(), scaler_new()
    history, best, progress = [], None, {"epoch": 0, "offset": 0, "steps": 0}
    if args.resume:
        checkpoint_dir = (
            args.resume / "resume" if (args.resume / "resume").is_dir() else args.resume
        )
        prior = torch.load(
            checkpoint_dir / "checkpoint.pt", map_location="cpu", weights_only=False
        )
        if prior["provenance"] != provenance:
            raise ValueError("Resume provenance differs; do not silently restart")
        restore_trainable(backend.model, prior["trainable"])
        optimizer.load_state_dict(prior["optimizer"])
        scaler.load_state_dict(prior["scaler"])
        progress = prior["progress"]
        random.setstate(prior["python_rng"])
        torch.set_rng_state(prior["torch_rng"])
        torch.cuda.set_rng_state_all(prior["cuda_rng"])
        history_path = checkpoint_dir / "history.json"
        history = json.loads(history_path.read_text()) if history_path.exists() else []
        if history:
            prior_best = checkpoint_dir.parent / "best-runtime"
            if not prior_best.is_dir():
                raise ValueError(
                    "Resume after epoch selection requires the prior best-runtime"
                )
            shutil.copytree(
                prior_best, args.output / "best-runtime", dirs_exist_ok=True
            )
            best = min(history, key=lambda value: (value["wer"], value["cer"]))
        elif progress["epoch"]:
            raise ValueError("Completed epoch is missing selection history")
    else:
        baseline = evaluate(
            backend, records["train-heldout"], args.output / "baseline-heldout.jsonl"
        )
        write_json(args.output / "baseline-metrics.json", baseline)

    total_steps = config["epochs"] * math.ceil(
        len(records["train"]) / config["accumulation"]
    )
    for epoch in range(progress["epoch"], config["epochs"]):
        order = list(range(len(records["train"])))
        random.Random(config["seed"] + epoch).shuffle(order)
        offset = progress["offset"] if epoch == progress["epoch"] else 0
        while offset < len(order):
            batch = [
                records["train"][index]
                for index in order[offset : offset + config["accumulation"]]
            ]
            step = progress["steps"] + 1
            warmup = min(1.0, step / 40)
            decay = max(0.1, 1 - max(0, step - 40) / max(1, total_steps - 40))
            for group in optimizer.param_groups:
                group["lr"] = spec["learning_rate"] * warmup * decay
            loss = update(backend, batch, optimizer, scaler)
            offset += len(batch)
            progress = {"epoch": epoch, "offset": offset, "steps": step}
            if step % 10 == 0:
                print(
                    json.dumps(
                        {
                            "stage": "train",
                            **progress,
                            "total_steps": total_steps,
                            "loss": loss,
                            "elapsed_seconds": time.monotonic() - started,
                        }
                    ),
                    flush=True,
                )
            if step % 100 == 0:
                save_resume(
                    backend,
                    optimizer,
                    scaler,
                    args.output / "resume",
                    progress,
                    provenance,
                )
                write_json(args.output / "resume/history.json", history)
            if time.monotonic() - started > args.budget_hours * 3600:
                save_resume(
                    backend,
                    optimizer,
                    scaler,
                    args.output / "resume",
                    progress,
                    provenance,
                )
                write_json(args.output / "resume/history.json", history)
                write_json(
                    args.output / "summary.json",
                    {
                        "status": "budget-exhausted",
                        "training_completed": False,
                        "progress": progress,
                        "provenance": provenance,
                    },
                )
                raise TimeoutError("Training budget reached; resume checkpoint saved")
        measured = evaluate(
            backend,
            records["train-heldout"],
            args.output / f"epoch-{epoch + 1}-heldout.jsonl",
        )
        measured.update(epoch=epoch + 1, steps=progress["steps"])
        history.append(measured)
        write_json(args.output / "history.json", history)
        if measured["empty_normalized_predictions"] >= 0.95 * measured["samples"]:
            save_resume(
                backend, optimizer, scaler, args.output / "resume", progress, provenance
            )
            write_json(args.output / "resume/history.json", history)
            write_json(
                args.output / "summary.json",
                {
                    "status": "quality-rejected",
                    "training_completed": False,
                    "reason": "At least 95% of heldout transcripts are empty after normalization",
                    "steps": progress["steps"],
                    "history": history,
                    "provenance": provenance,
                },
            )
            raise RuntimeError(
                "ASR decoding collapsed; stop before wasting another epoch"
            )
        if best is None or (measured["wer"], measured["cer"]) < (
            best["wer"],
            best["cer"],
        ):
            best = measured
            backend.export(args.output / "best-runtime")
            backend.reload_probe(
                args.output / "best-runtime", records["train-heldout"][0]
            )
        progress = {"epoch": epoch + 1, "offset": 0, "steps": progress["steps"]}
        save_resume(
            backend, optimizer, scaler, args.output / "resume", progress, provenance
        )
        write_json(args.output / "resume/history.json", history)
        print(json.dumps({"stage": "epoch-complete", **measured}), flush=True)
    if progress["steps"] != total_steps:
        raise ValueError("Incomplete training cannot be marked complete")
    runtime = args.output / "best-runtime"
    files = {
        str(path.relative_to(runtime)): digest(path)
        for path in sorted(runtime.rglob("*"))
        if path.is_file()
    }
    write_json(
        runtime / "ASR_RUNTIME.json",
        {
            "model_key": args.model_key,
            "family": spec["family"],
            "sample_rate": 16000,
            "language": "vi",
            "fine_tuned": True,
            "selected_epoch": best["epoch"],
            "provenance": provenance,
            "files_sha256": files,
        },
    )
    summary = {
        "status": "complete",
        "training_completed": True,
        "steps": total_steps,
        "selected_epoch": best["epoch"],
        "selected_heldout": best,
        "history": history,
        "elapsed_seconds": time.monotonic() - started,
        "peak_gpu_gib": torch.cuda.max_memory_allocated() / 2**30,
        "provenance": provenance,
        "runtime_files_sha256": files,
        "next": "Hold LLM, prompts, tools, data order and watchdog constant for paired pipeline evaluations",
    }
    write_json(args.output / "summary.json", summary)
    print(
        json.dumps(
            {
                "status": "complete",
                "selected_epoch": best["epoch"],
                "wer": best["wer"],
                "cer": best["cer"],
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-key", required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--icefall", type=Path)
    parser.add_argument("--mode", choices=["preflight", "full"], required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--budget-hours", type=float, default=9)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
