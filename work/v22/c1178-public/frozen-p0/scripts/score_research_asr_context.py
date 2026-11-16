"""Score paired Kaggle transcripts locally; references never enter inference."""

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

from asr_slot_audit import normalize_tokens, present
from audio_gap import surface_counts, surface_summary
from kaggle_inputs import verify_files
from prepare_asr_hf import digest
from prepare_research_asr_context import read_jsonl_audio

from lifemate.run_io import atomic_json

ARMS = ("asr2", "asr2-context")


def summarize(requests, references, predictions):
    expected = [r["audio"] for r in requests]
    if len(set(expected)) != len(expected) or set(expected) != set(references):
        raise ValueError("Require one frozen reference per unique audio")
    if [p["audio"] for p in predictions] != expected:
        raise ValueError("Incomplete, duplicate or reordered paired predictions")
    surfaces = {arm: Counter() for arm in ARMS}
    slots = {arm: Counter() for arm in ARMS}
    timing = {arm: [] for arm in ARMS}
    for request, prediction in zip(requests, predictions, strict=True):
        if prediction["source_id"] != request["source_id"]:
            raise ValueError("Context must come from the same source environment")
        if set(prediction["arms"]) != set(ARMS):
            raise ValueError("Both paired arms are required")
        gold = references[request["audio"]]
        names = {
            name.casefold(): name
            for name in request["entities"]
            if present(name, [gold])
        }
        numbers = {
            t for t in normalize_tokens(gold) if re.fullmatch(r"[+-]?\d+(\.\d+)?", t)
        }
        for arm in ARMS:
            result = prediction["arms"][arm]
            text, seconds = result["text"], result["seconds"]
            tokens = result["context_tokens"]
            if not isinstance(text, str) or not math.isfinite(seconds) or seconds < 0:
                raise ValueError("Invalid transcript or latency")
            if type(tokens) is not int or not 0 <= tokens <= 200:
                raise ValueError("Context exceeds the frozen 200-token budget")
            if arm == "asr2" and tokens:
                raise ValueError("Control must have no context")
            surfaces[arm].update(surface_counts(gold, text))
            slots[arm].update(
                names=len(names),
                names_found=sum(present(n, [text]) for n in names.values()),
                numbers=len(numbers),
                numbers_found=sum(present(n, [text]) for n in numbers),
                empty=not bool(text.strip()),
                with_context=tokens > 0,
            )
            timing[arm].append(seconds)
    summary = {}
    for arm in ARMS:
        count = slots[arm]
        summary[arm] = {
            "surface": surface_summary(surfaces[arm]),
            **count,
            "name_recall": count["names_found"] / count["names"]
            if count["names"]
            else None,
            "number_recall": count["numbers_found"] / count["numbers"]
            if count["numbers"]
            else None,
            "p95_seconds": sorted(timing[arm])[math.ceil(len(requests) * 0.95) - 1],
        }
    old, new = (summary[a] for a in ARMS)
    delta = (
        new["name_recall"] - old["name_recall"]
        if old["name_recall"] is not None
        else None
    )
    checks = {
        "name_recall_gain_at_least_5pp": delta is not None
        and (delta >= 0.05 or math.isclose(delta, 0.05, abs_tol=1e-12)),
        "cer_not_worse": new["surface"]["cer"] <= old["surface"]["cer"],
    }
    return {
        "samples": len(requests),
        "arms": summary,
        "name_recall_delta_pp": None if delta is None else 100 * delta,
        "checks": checks,
        "passed": all(checks.values()),
        "metric_definition": "Micro recall per unique audio: environment names present in reference, and unique numeric tokens after Vietnamese number normalization. CER is NFC/lowercase with punctuation removed. Name recall is distinct from historical name-or-other-text label-slot recall; only compare these paired arms.",
    }


def score(bundle, result, training):
    verify_files(bundle, "research-manifest.json")
    config = json.loads((bundle / "config.json").read_text())
    run = json.loads((result / "run.json").read_text())
    if (
        config["partition"] != "train-heldout"
        or config["heldout_sha256"] != digest(training / "train-heldout.jsonl")
        or config["training_manifest_sha256"] != digest(training / "manifest.json")
        or run["status"] != "complete"
        or run["platform"] != "kaggle"
        or run["partition"] != "train-heldout"
        or run["smoke"]
        or run["samples"] != 350
        or run["completed"] != 350
        or run["input_manifest_sha256"] != digest(bundle / "research-manifest.json")
        or run["predictions_sha256"] != digest(result / "predictions.jsonl")
        or run["gpu"] != ["Tesla T4", "Tesla T4"]
        or run["dtype"] != "torch.float16"
        or run["context_budget"] != 200
        or run["asr_context_from_env"] is not True
    ):
        raise ValueError("Require complete paired heldout350 with frozen provenance")
    requests = json.loads((bundle / "requests.json").read_text())
    predictions = [
        json.loads(line)
        for line in (result / "predictions.jsonl").read_text().splitlines()
    ]
    report = summarize(
        requests, read_jsonl_audio(training / "train-heldout.jsonl"), predictions
    )
    report.update(
        platform="kaggle",
        gpu=run["gpu"],
        dtype=run["dtype"],
        packages=run["packages"],
        run_sha256=digest(result / "run.json"),
        scoring_source_sha256=digest(__file__),
        input_manifest_sha256=run["input_manifest_sha256"],
        predictions_sha256=run["predictions_sha256"],
        partition="train-heldout",
        agent_evaluation_required=True,
    )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--result", type=Path, required=True)
    p.add_argument(
        "--training",
        type=Path,
        default=Path("outputs/kaggle/k5-asr-lora-v5-01/training-data"),
    )
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Preserve previous scoring outputs")
    report = score(args.bundle, args.result, args.training)
    atomic_json(args.output, report)
    print(json.dumps(report, ensure_ascii=False))
