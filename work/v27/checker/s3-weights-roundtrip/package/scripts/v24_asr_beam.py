"""Bounded paired Whisper decoding; labels and argument scoring stay on the Mac."""

import argparse
import json
import os
import random
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from v23_asr_inputs import digest, pinned_asr_data

from lifemate.run_io import atomic_json


def quality_checks(greedy, beam):
    """The registered quality alternative does not imply a latency pass."""
    if greedy["clips"] != 534 or beam["clips"] != 534:
        raise ValueError("Both arms must cover the complete development panel")
    return {
        "cer_drop_at_least_0_3_points": greedy["cer"] - beam["cer"] >= 0.003 - 1e-12,
        "fewer_broken_arguments": beam["broken_arguments"] < greedy["broken_arguments"],
        "empty_not_up": beam["empty"] <= greedy["empty"],
    }


def pilot_verdict(greedy, beam, *, measured_over_30=None):
    checks = quality_checks(greedy, beam)
    quality = (checks["cer_drop_at_least_0_3_points"]
               or checks["fewer_broken_arguments"]) and checks["empty_not_up"]
    if not quality:
        value = "fail"
    elif measured_over_30 is None:
        value = "pending_latency"
    else:
        value = "pass" if measured_over_30 <= 14 else "fail"
    return {"value": value, "quality_pass": quality, "checks": checks,
            "measured_over_30": measured_over_30,
            "latency_verified": measured_over_30 is not None}


def paired_decode(asr, rows, data, output, deadline, synchronize, reseed):
    """Use the shipping batched decoder; change only num_beams between arms."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["source_id"]].append(row)
    if len(rows) != 534 or len(groups) != 152:
        raise ValueError("Expected the pinned 534 clips from 152 sources")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    generate = asr.model.generate
    result = {}
    try:
        for beams in (1, 5):
            reseed()

            def generate_with_beams(*args, _beams=beams, **kwargs):
                if kwargs.get("num_beams") != 1 or kwargs.get("do_sample") is not False:
                    raise ValueError("The baseline deterministic decoder changed")
                kwargs["num_beams"] = _beams
                return generate(*args, **kwargs)

            asr.model.generate = generate_with_beams
            name = "greedy" if beams == 1 else "beam5"
            path = output / (name + "-transcripts.jsonl")
            times, empties, clips = {}, 0, 0
            with path.open("x") as stream:
                for source, group in groups.items():
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Beam pilot budget exhausted")
                    synchronize()
                    started = time.monotonic()
                    paths = [Path(data) / row["audio"] for row in group]
                    texts = asr.decode(paths, deadline, "")
                    synchronize()
                    elapsed = time.monotonic() - started
                    if len(texts) != len(group) or any(not isinstance(t, str) for t in texts):
                        raise ValueError("ASR returned the wrong batch shape")
                    times[source] = {"seconds": elapsed, "clips": len(group)}
                    for row, text in zip(group, texts, strict=True):
                        empties += not text.strip()
                        clips += 1
                        stream.write(json.dumps({"clip": row["clip"], "source_id": source,
                                                 "turn": row["turn"], "text": text,
                                                 "elapsed_seconds": elapsed / len(group)},
                                                ensure_ascii=False) + "\n")
                    stream.flush()
                    atomic_json(output / "progress.json", {"arm": name, "clips": clips,
                                                            "samples": len(times)})
            seconds = sum(t["seconds"] for t in times.values())
            result[name] = {"clips": clips, "sources": len(times), "empty": empties,
                            "sample_times": times, "seconds": seconds,
                            "seconds_per_clip": seconds / clips,
                            "seconds_per_sample": seconds / len(times),
                            "transcripts_sha256": digest(path)}
            atomic_json(output / "partial-metrics.json", result)
    finally:
        asr.model.generate = generate
    return result


def run(plan, stage):
    if (plan["heldout"] is not True or plan["training_clips"] != 4502
            or plan["wall_seconds"] > 1800 or plan["physical_gpu_hour_cap"] > 1
            or plan["beams"] != [1, 5]):
        raise ValueError("Require the registered held-out export and one-GPU-hour cap")
    started = time.monotonic()
    deadline = started + plan["wall_seconds"] - 60
    stage, work = Path(stage), Path("/kaggle/working")
    for name, expected in plan["source_sha256"].items():
        if digest(stage / name) != expected:
            raise ValueError("Probe source differs from the frozen snapshot")
    roots = sorted({p.parent.resolve() for p in Path("/kaggle/input").rglob("model.safetensors")
                    if digest(p) == plan["model_sha256"]})
    if len(roots) != 1:
        raise ValueError("Expected exactly the held-out W-PL epoch-four export")
    model = roots[0]
    for name, expected in plan["model_files_sha256"].items():
        if digest(model / name) != expected:
            raise ValueError("ASR export hash mismatch")
    data, rows, data_receipt = pinned_asr_data(
        "/kaggle/input", plan["manifest_sha256"], plan["selection"], "ASR_DEV", stage / "unpack")
    # Discard all gold text after validating clip identity; scoring is local only.
    rows = [{key: row[key] for key in ("clip", "source_id", "turn", "audio")} for row in rows]
    with (work / "install.log").open("x") as log:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"],
                       check=False, stdout=log, stderr=subprocess.STDOUT, timeout=120)
        subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                        "torch==2.11.0", "transformers==5.13.0", "accelerate==1.12.0",
                        "safetensors==0.8.0", "huggingface-hub==1.10.1",
                        "tokenizers==0.22.2", "numpy==2.1.3"], check=True,
                       stdout=log, stderr=subprocess.STDOUT, timeout=600)
    os.environ.update(CUDA_VISIBLE_DEVICES="0", HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    import numpy as np
    import torch
    from v22_release_asr import BatchedASR

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError("Exactly one visible CUDA GPU is required")
    torch.set_num_threads(2)

    def seed():
        random.seed(2026)
        np.random.seed(2026)
        torch.manual_seed(2026)
        torch.cuda.manual_seed_all(2026)
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True

    seed()
    asr = BatchedASR(model, "whisper")
    atomic_json(work / "provenance.json", {
        "source_sha256": plan["source_sha256"], "source_commit": plan["source_commit"],
        "model_sha256": plan["model_sha256"], "input_receipt": data_receipt,
        "heldout": True, "optimization_steps": 0, "labels_used_for_decoding": False,
        "gpu": torch.cuda.get_device_name(0), "visible_gpus": torch.cuda.device_count(),
        "dtype": str(asr.model.dtype), "beams": [1, 5], "seed": 2026})
    measurements = paired_decode(asr, rows, data, work / "beam", deadline,
                                 torch.cuda.synchronize, seed)
    atomic_json(work / "metrics.json", {"status": "complete", "arms": measurements,
                                        "elapsed_seconds": time.monotonic() - started,
                                        "physical_gpu_hour_cap": 1})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    run(json.loads(args.plan.read_text()), args.stage)
