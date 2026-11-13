"""One fixed candidate dev gate; no public inputs or output prediction file."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from c_analyze_gold import analyze
from c_asr_common import lexicons, load_transcripts, read_jsonl
from c_asr_fixes import apply_fix, merge_catalogs, visible_context
from c_asr_fusion import fusion_context
from c_probe_receipts import (
    file_hash,
    registered_request,
    validate_identity,
    validated_transcripts,
)


def validate_context_receipt(args):
    if not (
        args.candidate_transcripts and args.control_transcripts and args.probe_receipt
    ):
        raise ValueError(
            "Context scoring requires candidate, paired off and GPU receipt"
        )
    runtime = json.loads(args.probe_receipt.read_text())
    request = registered_request(args.request_file, "C5-context-bias534-v1")
    identity = validate_identity(runtime, request, context=True)
    manifest = read_jsonl(args.manifest)
    validated_transcripts(args.candidate_transcripts, runtime["context_bias"], manifest)
    validated_transcripts(args.control_transcripts, runtime["off"], manifest)
    return identity | {"runtime_receipt_sha256": file_hash(args.probe_receipt)}


def assess(baseline, candidate):
    old = sum(
        baseline["classes"][k].get("broken_arguments", 0) for k in ["E1", "E2", "E3"]
    )
    new = sum(
        candidate["classes"][k].get("broken_arguments", 0) for k in ["E1", "E2", "E3"]
    )
    reduction = (old - new) / old if old else 0
    checks = {
        "cer_not_worse": candidate["cer"] <= baseline["cer"],
        "e1_e2_e3_reduction_at_least_10pct": old > 0 and reduction >= 0.10,
        "empty_not_up": candidate["empty"] <= baseline["empty"],
    }
    return old, new, reduction, checks


def evaluate(args):
    c = Path("outputs/handoff/v22/C")
    output = c / f"c5-{args.flag}-{args.name}.json"
    if output.exists():
        raise ValueError("Never overwrite a completed candidate measurement")
    identity = validate_context_receipt(args) if args.flag == "context_bias" else None
    data = args.data_root
    train_rows = read_jsonl(data / "train/train.jsonl")
    train = {r["id"]: r for r in train_rows}
    paths = [
        data / "train/train_tools_catalog.json",
        data / "public_test/public_test_tools_catalog.json",
    ]
    catalog = merge_catalogs([json.loads(p.read_text()) for p in paths])
    lex = lexicons(train_rows, paths)
    manifest = read_jsonl(args.manifest)
    base = load_transcripts(args.transcripts)
    secondary = None
    if args.flag == "fusion_context":
        if not args.secondary_transcripts or args.candidate_transcripts:
            raise ValueError(
                "Fusion requires cached secondary speech, not a candidate override"
            )
        secondary = load_transcripts(args.secondary_transcripts)
        if not {row["clip"] for row in manifest} <= set(secondary):
            raise ValueError("Secondary recognizer does not cover the manifest")
    if args.flag == "context_bias" and not args.candidate_transcripts:
        raise ValueError("Context bias requires collected GPU transcripts")
    candidate = (
        load_transcripts(args.candidate_transcripts)
        if args.candidate_transcripts
        else dict(base)
    )
    changes = []
    timings = []
    grouped = {}
    for row in manifest:
        grouped.setdefault(row["source_id"], []).append(row)
    for sid, group in grouped.items():
        sample = train[sid]
        order = [
            t["audio"] for t in sample.get("history", []) if t.get("role") == "user"
        ] + [sample["audio"]]
        for row in sorted(group, key=lambda x: order.index(x["clip"])):
            clip = row["clip"]
            start = time.perf_counter()
            if args.candidate_transcripts:
                text, edits = candidate[clip], []
            elif secondary is not None:
                text, edits = fusion_context(
                    base[clip],
                    secondary[clip],
                    visible_context(sample, clip, candidate, catalog),
                    enabled=True,
                )
                timings.append(time.perf_counter() - start)
            else:
                text, edits = apply_fix(
                    base[clip], sample, clip, candidate, catalog, flag=args.flag
                )
                timings.append(time.perf_counter() - start)
            candidate[clip] = text
            if text != base[clip]:
                changes.append(
                    {
                        "clip": clip,
                        "source_id": sid,
                        "edits": edits,
                        "before_sha256": hashlib.sha256(
                            base[clip].encode()
                        ).hexdigest(),
                        "after_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    }
                )
    baseline, _ = analyze(manifest, base, train, lex, "baseline")
    metric, _ = analyze(manifest, candidate, train, lex, args.flag)
    old, new, reduction, checks = assess(baseline, metric)
    paired = None
    if args.control_transcripts:
        control, _ = analyze(
            manifest,
            load_transcripts(args.control_transcripts),
            train,
            lex,
            "paired_control",
        )
        _, _, paired_reduction, paired_checks = assess(control, metric)
        paired = {
            "control": control,
            "relative_reduction": paired_reduction,
            "checks": paired_checks,
        }
        checks["paired_control_pass"] = all(paired_checks.values())
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "flag": args.flag,
        "baseline": baseline,
        "candidate": metric,
        "focus_baseline": old,
        "focus_candidate": new,
        "relative_reduction": reduction,
        "checks": checks,
        "gate": "PASS" if all(checks.values()) else "FAIL",
        "changed_clips": len(changes),
        "changed_samples": len({x["source_id"] for x in changes}),
        "cpu_seconds_total": sum(timings),
        "cpu_seconds_per_clip_p95": sorted(timings)[int(0.95 * (len(timings) - 1))]
        if timings
        else None,
        "source_transcripts": str(args.transcripts),
        "source_manifest": str(args.manifest),
        "candidate_transcripts_retained": bool(args.candidate_transcripts),
        "paired_control": paired,
        "probe_identity": identity,
        "source_sha256": {
            str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                args.transcripts,
                args.manifest,
                args.candidate_transcripts,
                args.control_transcripts,
                args.secondary_transcripts,
            ]
            if p is not None
        },
        "changes": changes,
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "flag",
                    "focus_baseline",
                    "focus_candidate",
                    "relative_reduction",
                    "gate",
                    "changed_clips",
                    "changed_samples",
                    "cpu_seconds_total",
                    "cpu_seconds_per_clip_p95",
                ]
            }
        )
    )
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument(
        "--flag",
        choices=["off", "runtime_snap", "context_bias", "fusion_context"],
        default="off",
    )
    p.add_argument("--candidate-transcripts", type=Path)
    p.add_argument("--control-transcripts", type=Path)
    p.add_argument("--probe-receipt", type=Path)
    p.add_argument(
        "--request-file", type=Path, default=Path("outputs/handoff/v22/C2B.json")
    )
    p.add_argument("--secondary-transcripts", type=Path)
    p.add_argument(
        "--manifest",
        type=Path,
        default=Path("outputs/handoff/v22/asr-data/asr_dev.jsonl"),
    )
    p.add_argument(
        "--transcripts",
        type=Path,
        default=Path(
            "outputs/kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/epoch-04-transcripts.jsonl"
        ),
    )
    p.add_argument("--name", default="dev")
    args = p.parse_args()
    evaluate(args)


if __name__ == "__main__":
    main()
