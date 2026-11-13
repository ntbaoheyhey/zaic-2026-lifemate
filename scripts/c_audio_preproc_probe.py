"""One bounded GPU inference run for the seven preregistered C1b variants."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from collections import defaultdict
from pathlib import Path

from c_asr_common import read_jsonl
from c_audio_preproc import RATE, VARIANTS, preprocess
from v22_asr_train import read_audio


def validate_clips(clips):
    if len(clips) != 534 or len({r["clip"] for r in clips}) != 534:
        raise ValueError("Require the exact unique534-clip ASR_DEV panel")
    if len({r["source_id"] for r in clips}) != 152:
        raise ValueError("Require152 development sources")
    for row in clips:
        if set(row) != {"clip", "source_id", "turn"}:
            raise ValueError("Only runtime clip identifiers allowed; no gold text")
        if Path(row["clip"]).is_absolute() or ".." in Path(row["clip"]).parts:
            raise ValueError("Unsafe audio path")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--model-sha256", required=True)
    p.add_argument("--clips", type=Path, required=True)
    p.add_argument("--clips-sha256", required=True)
    p.add_argument("--audio-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--audio-preproc", choices=[*VARIANTS, "all"], default="none")
    p.add_argument("--budget-seconds", type=int, default=3300)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if not 0 < args.budget_seconds <= 3600:
        raise ValueError("C1b budget must be positive and at most1GPU-hour")
    clips = read_jsonl(args.clips)
    validate_clips(clips)
    if hashlib.sha256(args.clips.read_bytes()).hexdigest() != args.clips_sha256:
        raise ValueError("Development panel hash mismatch")
    variants = VARIANTS if args.audio_preproc == "all" else [args.audio_preproc]
    if args.dry_run:
        print(
            json.dumps(
                {
                    "clips": len(clips),
                    "variants": list(variants),
                    "gold_excluded": True,
                    "model_loaded": False,
                }
            )
        )
        return
    if args.output.exists():
        raise ValueError("Never overwrite a probe attempt")
    import torch
    from transformers import (
        LogitsProcessorList,
        StoppingCriteria,
        StoppingCriteriaList,
        WhisperForConditionalGeneration,
        WhisperProcessor,
    )

    from lifemate.numerics import FiniteLogits

    if not torch.cuda.is_available():
        raise RuntimeError("Inference runs on Kaggle CUDA only")
    started = time.monotonic()
    budget_deadline = started + args.budget_seconds
    digest = hashlib.sha256()
    with (args.model / "model.safetensors").open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != args.model_sha256:
        raise ValueError("Selected W-PM export hash mismatch")
    torch.manual_seed(2026)
    processor = WhisperProcessor.from_pretrained(args.model, local_files_only=True)
    model = (
        WhisperForConditionalGeneration.from_pretrained(
            args.model,
            dtype=torch.float16,
            attn_implementation="sdpa",
            local_files_only=True,
        )
        .to("cuda:0")
        .eval()
    )
    model.generation_config.forced_decoder_ids = None
    groups = defaultdict(list)
    for row in clips:
        groups[row["source_id"]].append(row)
    args.output.mkdir(parents=True)
    results = {
        "model_sha256": digest.hexdigest(),
        "clips_sha256": args.clips_sha256,
        "dtype": "float16",
        "device": "cuda:0",
        "gold_loaded": False,
        "ffmpeg": subprocess.check_output(
            ["ffmpeg", "-version"], text=True
        ).splitlines()[0],
        "parameters": sum(p.numel() for p in model.parameters()),
        "variants": {},
    }

    class Deadline(StoppingCriteria):
        def __init__(self, expires):
            self.expires = expires

        def __call__(self, input_ids, scores, **kwargs):
            return time.monotonic() >= self.expires

    for variant in variants:
        sample_times, preprocessing, decoding, empty = [], [], [], 0
        destination = args.output / f"{variant}-transcripts.jsonl"
        with destination.open("x") as out:
            for group in groups.values():
                tick = time.monotonic()
                deadline = min(budget_deadline, tick + 50)
                if tick >= deadline:
                    raise TimeoutError(
                        "C1b GPU budget reached; incomplete variant cannot pass"
                    )
                audios, receipts, costs = [], [], []
                for row in group:
                    path = (args.audio_root / row["clip"]).resolve()
                    if not path.is_relative_to(args.audio_root.resolve()):
                        raise ValueError("Audio outside mounted root")
                    audio = read_audio(path)
                    pre_start = time.monotonic()
                    transformed, metadata = preprocess(
                        audio, variant=variant, deadline=deadline
                    )
                    costs.append(time.monotonic() - pre_start)
                    audios.append(transformed)
                    receipts.append(
                        {
                            "before_seconds": len(audio) / RATE,
                            "after_seconds": len(transformed) / RATE,
                            "preprocess": metadata,
                        }
                    )
                inputs = processor.feature_extractor(
                    audios,
                    sampling_rate=RATE,
                    return_tensors="pt",
                    return_attention_mask=True,
                ).to("cuda:0", torch.float16)
                if time.monotonic() >= deadline:
                    raise TimeoutError("Preprocessing exhausted sample budget")
                torch.cuda.synchronize()
                decode_start = time.monotonic()
                with torch.inference_mode():
                    tokens = model.generate(
                        **inputs,
                        do_sample=False,
                        num_beams=1,
                        max_new_tokens=256,
                        use_cache=True,
                        language="vi",
                        task="transcribe",
                        return_timestamps=False,
                        stopping_criteria=StoppingCriteriaList([Deadline(deadline)]),
                        logits_processor=LogitsProcessorList([FiniteLogits()]),
                    )
                torch.cuda.synchronize()
                decode_seconds = time.monotonic() - decode_start
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "ASR sample watchdog fired; incomplete variant cannot pass"
                    )
                texts = processor.batch_decode(tokens, skip_special_tokens=True)
                for row, text, receipt, cost in zip(
                    group, texts, receipts, costs, strict=True
                ):
                    text = text.strip()
                    empty += not text
                    out.write(
                        json.dumps(
                            {
                                **row,
                                "text": text,
                                **receipt,
                                "preprocess_seconds": cost,
                                "decode_seconds": decode_seconds / len(group),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                out.flush()
                elapsed = time.monotonic() - tick
                sample_times.append(elapsed)
                preprocessing.append(sum(costs))
                decoding.append(decode_seconds)
        p95 = lambda xs: sorted(xs)[int(0.95 * (len(xs) - 1))]
        results["variants"][variant] = {
            "clips": len(clips),
            "empty": empty,
            "t4_seconds_per_clip": sum(sample_times) / len(clips),
            "sample_seconds_p95": p95(sample_times),
            "sample_seconds_max": max(sample_times),
            "preprocess_seconds_p95_per_sample": p95(preprocessing),
            "decode_seconds_p95_per_sample": p95(decoding),
            "a30_asr_seconds_p95_estimate": p95(
                [
                    pre + decode / 2.5
                    for pre, decode in zip(preprocessing, decoding, strict=True)
                ]
            ),
            "sample_times": {
                sid: {
                    "preprocess_seconds": pre,
                    "decode_seconds": decode,
                    "total_seconds": total,
                }
                for sid, pre, decode, total in zip(
                    groups, preprocessing, decoding, sample_times, strict=True
                )
            },
            "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        }
        results["wall_seconds"] = time.monotonic() - started
        (args.output / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")
        print(
            json.dumps(
                {
                    "variant": variant,
                    "clips": len(clips),
                    "empty": empty,
                    "wall_seconds": results["wall_seconds"],
                }
            ),
            flush=True,
        )
    results["status"] = "complete"
    results["peak_cuda_memory_bytes"] = torch.cuda.max_memory_allocated()
    (args.output / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
