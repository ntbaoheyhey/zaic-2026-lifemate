"""Score a complete C1b probe locally; keep gold labels off the GPU."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from c_analyze_gold import analyze
from c_asr_common import lexicons, read_jsonl
from c_audio_preproc import VARIANTS
from c_eval_text_fix import assess
from c_probe_receipts import (
    registered_request,
    validate_identity,
    validated_transcripts,
)


def keep_checks(control, candidate, added_seconds):
    return {
        "cer_drop_at_least_0_3_points": control["cer"] - candidate["cer"]
        >= 0.003 - 1e-12,
        "broken_arguments_not_up": candidate["broken_arguments"]
        <= control["broken_arguments"],
        "empty_not_up": candidate["empty"] <= control["empty"],
        "added_a30_estimate_p95_at_most_one_second": added_seconds <= 1.0,
    }


def c5_against_baselines(control, shipping, candidate):
    """The paired control cannot replace the actual shipping dev baseline."""
    _, _, reduction, checks = assess(control, candidate)
    _, _, shipping_reduction, shipping_checks = assess(shipping, candidate)
    checks.update({"shipping_" + key: value for key, value in shipping_checks.items()})
    return reduction, shipping_reduction, checks


def completed_variants(runtime, *, allow_partial=False):
    """A terminal timeboxed run may retain complete variants, never partial clips."""
    names = set(runtime.get("variants", {}))
    if "none" not in names or not names <= set(VARIANTS):
        raise ValueError("Require the paired none control and known variants")
    if not allow_partial and (
        runtime.get("status") != "complete" or names != set(VARIANTS)
    ):
        raise ValueError(
            "All seven variants must complete, or explicitly allow a terminal partial run"
        )
    for name in names:
        if runtime["variants"][name].get("clips") != 534:
            raise ValueError(
                "Every scored variant must have a receipt for all534 clips"
            )
    return [name for name in VARIANTS if name in names]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--probe", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument(
        "--request-file", type=Path, default=Path("outputs/handoff/v22/C2B.json")
    )
    p.add_argument(
        "--allow-partial",
        action="store_true",
        help="After B confirms the run ended, score only complete receipted variants with a paired control",
    )
    p.add_argument(
        "--baseline-summary",
        type=Path,
        default=Path("outputs/handoff/v22/C/c1-summary.json"),
    )
    p.add_argument("--baseline-model", default="wpm_e4_dev")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Never overwrite completed C1b scoring")
    runtime = json.loads((args.probe / "metrics.json").read_text())
    identity = validate_identity(
        runtime, registered_request(args.request_file, "C1b-preproc534-v1")
    )
    variants = completed_variants(runtime, allow_partial=args.allow_partial)
    retained = json.loads(args.baseline_summary.read_text())
    source = retained["sources"][args.baseline_model]
    if (
        hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest()
        != source["sha256"]
    ):
        raise ValueError("Shipping baseline transcript source has changed")
    shipping = retained["models"][args.baseline_model]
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
    sources = {row["source_id"] for row in dev}
    measured = {}
    for variant in variants:
        if set(runtime["variants"][variant]["sample_times"]) != sources:
            raise ValueError(
                "Runtime timing coverage must match all development sources"
            )
        path = args.probe / f"{variant}-transcripts.jsonl"
        metric, _ = analyze(
            dev,
            validated_transcripts(path, runtime["variants"][variant], dev),
            train,
            lex,
            variant,
        )
        measured[variant] = metric
    control_times = runtime["variants"]["none"]["sample_times"]
    results = {}
    for variant in variants:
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
        reduction, shipping_reduction, c5_checks = c5_against_baselines(
            measured["none"], shipping, measured[variant]
        )
        results[variant] = {
            "metrics": measured[variant],
            "t4_seconds_per_clip": speeds["t4_seconds_per_clip"],
            "added_a30_seconds_p95_estimate": added,
            "c1b_checks": checks,
            "c1b_keep": variant != "none" and all(checks.values()),
            "c5_checks": c5_checks,
            "c5_focus_relative_reduction": reduction,
            "shipping_focus_relative_reduction": shipping_reduction,
            "c5_dev_pass": variant != "none"
            and all(checks.values())
            and all(c5_checks.values()),
        }
    report = {
        "status": "complete"
        if runtime.get("status") == "complete" and set(variants) == set(VARIANTS)
        else "partial",
        "unmeasured_variants": [v for v in VARIANTS if v not in measured],
        "probe_identity": identity,
        "runtime_receipt_sha256": hashlib.sha256(
            (args.probe / "metrics.json").read_bytes()
        ).hexdigest(),
        "shipping_baseline": {
            "name": args.baseline_model,
            "metrics": shipping,
            "source": source,
        },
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
