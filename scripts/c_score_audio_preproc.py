"""Score a complete C1b probe locally; keep gold labels off the GPU."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from c_analyze_gold import analyze
from c_asr_common import lexicons, load_transcripts, read_jsonl
from c_audio_preproc import VARIANTS
from c_eval_text_fix import assess


def keep_checks(control, candidate, added_seconds):
    return {
        "cer_drop_at_least_0_3_points": control["cer"] - candidate["cer"]
        >= 0.003 - 1e-12,
        "broken_arguments_not_up": candidate["broken_arguments"]
        <= control["broken_arguments"],
        "empty_not_up": candidate["empty"] <= control["empty"],
        "added_a30_estimate_p95_at_most_one_second": added_seconds <= 1.0,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--probe", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Never overwrite completed C1b scoring")
    runtime = json.loads((args.probe / "metrics.json").read_text())
    if runtime.get("status") != "complete" or set(runtime["variants"]) != set(VARIANTS):
        raise ValueError("All seven variants must complete within the single run")
    rows = read_jsonl(args.data_root / "train/train.jsonl")
    train = {r["id"]: r for r in rows}
    lex = lexicons(
        rows,
        [
            args.data_root / "train/train_tools_catalog.json",
            args.data_root / "public_test/public_test_tools_catalog.json",
        ],
    )
    dev = read_jsonl("outputs/handoff/v22/asr-data/asr_dev.jsonl")
    measured = {}
    for variant in VARIANTS:
        metric, _ = analyze(
            dev,
            load_transcripts(args.probe / f"{variant}-transcripts.jsonl"),
            train,
            lex,
            variant,
        )
        measured[variant] = metric
    control_times = runtime["variants"]["none"]["sample_times"]
    results = {}
    for variant in VARIANTS:
        speeds = runtime["variants"][variant]
        increments = []
        for sid, t in speeds["sample_times"].items():
            base = control_times[sid]
            increments.append(
                t["preprocess_seconds"]
                - base["preprocess_seconds"]
                + (t["decode_seconds"] - base["decode_seconds"]) / 2.5
            )
        added = sorted(increments)[int(0.95 * (len(increments) - 1))]
        checks = keep_checks(measured["none"], measured[variant], added)
        _, _, reduction, c5_checks = assess(measured["none"], measured[variant])
        results[variant] = {
            "metrics": measured[variant],
            "t4_seconds_per_clip": speeds["t4_seconds_per_clip"],
            "added_a30_seconds_p95_estimate": added,
            "c1b_checks": checks,
            "c1b_keep": variant != "none" and all(checks.values()),
            "c5_checks": c5_checks,
            "c5_focus_relative_reduction": reduction,
            "c5_dev_pass": variant != "none"
            and all(checks.values())
            and all(c5_checks.values()),
        }
    report = {
        "status": "complete",
        "variants": results,
        "latency_estimate": "CPU preprocessing remains at measured host time; only CUDA decode is divided by2.5. Added p95<=1s is the preregistered meaning of small. A30 total30s proof remains required before adoption.",
        "public_test_authorized": False,
        "reason": "Only passing C5 candidates may proceed through the unchanged LLM subset protocol; a dev result alone cannot authorize shipping.",
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                v: {
                    "cer": x["metrics"]["cer"],
                    "broken_arguments": x["metrics"]["broken_arguments"],
                    "empty": x["metrics"]["empty"],
                    "c1b_keep": x["c1b_keep"],
                    "c5_dev_pass": x["c5_dev_pass"],
                }
                for v, x in results.items()
            }
        )
    )


if __name__ == "__main__":
    main()
