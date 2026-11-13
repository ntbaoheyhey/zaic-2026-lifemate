"""CUDA-only, inference-only paired Whisper context probe for lane C."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from c_asr_common import read_jsonl
from c_asr_fixes import context_prompt, merge_catalogs, sanitize_sample, visible_context


def validate_inputs(clips, samples):
    if not clips or not samples:
        raise ValueError("Nonempty clip manifest and samples required")
    if len({r["clip"] for r in clips}) != len(clips):
        raise ValueError("Duplicate clips")
    byid = {r["id"]: r for r in samples}
    if len(byid) != len(samples):
        raise ValueError("Duplicate sample IDs")
    for sample in samples:
        if sample != sanitize_sample(sample):
            raise ValueError("Only explicitly sanitized runtime fields allowed")
    for row in clips:
        if set(row) != {"clip", "source_id", "turn"}:
            raise ValueError("Only clip/source_id/turn allowed in GPU manifest")
        if row["source_id"] not in byid:
            raise ValueError("Missing sample")
        if Path(row["clip"]).is_absolute() or ".." in Path(row["clip"]).parts:
            raise ValueError("Unsafe audio path")
        sample = byid[row["source_id"]]
        allowed = {sample["audio"]} | {
            t["audio"] for t in sample.get("history", []) if t["role"] == "user"
        }
        if row["clip"] not in allowed:
            raise ValueError("Clip not owned by specified sample")
        if (row["turn"] == "current") != (row["clip"] == sample["audio"]):
            raise ValueError("Current/history designation mismatch")
    return byid


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--model-sha256", required=True)
    p.add_argument("--clips", type=Path, required=True)
    p.add_argument("--samples", type=Path, required=True)
    p.add_argument("--catalog", type=Path, nargs="+", required=True)
    p.add_argument("--audio-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--flag", choices=["off", "context_bias"], default="off")
    p.add_argument("--paired-control", action="store_true")
    p.add_argument("--budget-seconds", type=int, default=2700)
    p.add_argument("--sample-watchdog-seconds", type=int, default=50)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.budget_seconds <= 0 or not 0 < args.sample_watchdog_seconds <= 50:
        raise ValueError("Positive budget and watchdog at most 50 seconds required")
    started = time.monotonic()
    clips = read_jsonl(args.clips)
    samples = read_jsonl(args.samples)
    byid = validate_inputs(clips, samples)
    catalog = merge_catalogs([json.loads(x.read_text()) for x in args.catalog])
    ordered = []
    for sid in sorted({r["source_id"] for r in clips}):
        sample = byid[sid]
        audio_order = [
            t["audio"] for t in sample.get("history", []) if t.get("role") == "user"
        ] + [sample["audio"]]
        group = [r for r in clips if r["source_id"] == sid]
        ordered.extend(sorted(group, key=lambda r: audio_order.index(r["clip"])))
    if args.dry_run:
        print(
            json.dumps(
                {
                    "clips": len(clips),
                    "samples": len(byid),
                    "gold_excluded": True,
                    "flag": args.flag,
                    "paired_control": args.paired_control,
                    "model_loaded": False,
                    "max_prompt_tokens": 128,
                }
            )
        )
        return
    if args.output.exists():
        raise ValueError("Never overwrite an existing probe attempt")
    import torch
    from transformers import (
        LogitsProcessorList,
        StoppingCriteria,
        StoppingCriteriaList,
        WhisperForConditionalGeneration,
        WhisperProcessor,
    )
    from v22_asr_train import read_audio

    from lifemate.numerics import FiniteLogits

    if not torch.cuda.is_available():
        raise RuntimeError("Models run on Kaggle CUDA only; never download/load on Mac")
    if torch.cuda.device_count() < 1:
        raise RuntimeError("A single CUDA GPU is required")
    torch.manual_seed(2026)
    digest = hashlib.sha256()
    with (args.model / "model.safetensors").open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != args.model_sha256:
        raise ValueError("Model hash differs from the selected export")
    processor = WhisperProcessor.from_pretrained(args.model, local_files_only=True)
    model = (
        WhisperForConditionalGeneration.from_pretrained(
            args.model,
            dtype=torch.float16,
            local_files_only=True,
            attn_implementation="sdpa",
        )
        .to("cuda:0")
        .eval()
    )
    model.generation_config.forced_decoder_ids = None
    args.output.mkdir(parents=True, exist_ok=True)
    passes = (
        ["off", args.flag]
        if args.paired_control and args.flag != "off"
        else [args.flag]
    )
    results = {}
    for flag in passes:
        recognized = {}
        rows = []
        sample_seconds = []
        sample_start = None
        last_sid = None
        for row in ordered:
            if time.monotonic() - started >= args.budget_seconds:
                raise TimeoutError(
                    "Probe GPU budget reached; incomplete gate cannot pass"
                )
            sid = row["source_id"]
            clip = row["clip"]
            if sid != last_sid:
                if sample_start is not None:
                    sample_seconds.append(time.monotonic() - sample_start)
                sample_start = time.monotonic()
                last_sid = sid
            deadline = sample_start + args.sample_watchdog_seconds
            deadline = min(deadline, started + args.budget_seconds)
            if time.monotonic() >= deadline:
                raise TimeoutError("No ASR sample budget remains")
            context = visible_context(byid[sid], clip, recognized, catalog)
            prompt = context_prompt(context, enabled=flag == "context_bias")
            options = {}
            if prompt:
                ids = processor.get_prompt_ids(prompt, return_tensors="pt")
                options["prompt_ids"] = ids[:128].to("cuda:0")
            audio_path = (args.audio_root / clip).resolve()
            if not audio_path.is_relative_to(args.audio_root.resolve()):
                raise ValueError("Audio escapes requested input root")
            audio = read_audio(audio_path)
            batch = processor.feature_extractor(
                [audio],
                sampling_rate=16000,
                return_tensors="pt",
                return_attention_mask=True,
            ).to("cuda:0", torch.float16)

            class Deadline(StoppingCriteria):
                def __init__(self, expires):
                    self.expires = expires

                def __call__(self, input_ids, scores, **kwargs):
                    return time.monotonic() >= self.expires

            torch.cuda.synchronize()
            tick = time.monotonic()
            with torch.inference_mode():
                generated = model.generate(
                    **batch,
                    **options,
                    max_new_tokens=256,
                    num_beams=1,
                    do_sample=False,
                    use_cache=True,
                    language="vi",
                    task="transcribe",
                    return_timestamps=False,
                    stopping_criteria=StoppingCriteriaList([Deadline(deadline)]),
                    logits_processor=LogitsProcessorList([FiniteLogits()]),
                )
            torch.cuda.synchronize()
            elapsed = time.monotonic() - tick
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    "ASR sample watchdog fired; candidate gate is incomplete"
                )
            text = processor.batch_decode(generated, skip_special_tokens=True)[
                0
            ].strip()
            recognized[clip] = text
            rows.append(
                {
                    **row,
                    "text": text,
                    "elapsed_seconds": elapsed,
                    "prompt_tokens": len(options.get("prompt_ids", [])),
                }
            )
        sample_seconds.append(time.monotonic() - sample_start)
        dest = args.output / f"{flag}-transcripts.jsonl"
        dest.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        results[flag] = {
            "clips": len(rows),
            "empty": sum(not r["text"] for r in rows),
            "decode_seconds": sum(r["elapsed_seconds"] for r in rows),
            "sample_seconds_max": max(sample_seconds),
            "sample_seconds_p95": sorted(sample_seconds)[
                int(0.95 * (len(sample_seconds) - 1))
            ],
            "prompted_clips": sum(r["prompt_tokens"] > 0 for r in rows),
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        }
    results["wall_seconds"] = time.monotonic() - started
    results["gold_labels_loaded"] = False
    results["device"] = "cuda:0"
    results["model_sha256"] = digest.hexdigest()
    results["dtype"] = "float16"
    results["parameters"] = sum(p.numel() for p in model.parameters())
    results["peak_cuda_memory_bytes"] = torch.cuda.max_memory_allocated()
    results["input_hashes"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [args.clips, args.samples, *args.catalog]
    }
    (args.output / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
