"""C1b waveform diagnostics joined to retained C1 metrics, without ASR reruns."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from itertools import pairwise
from pathlib import Path

import numpy as np
from c_asr_common import normalized_text, read_jsonl
from c_audio_preproc import energy_profile
from scipy.stats import spearmanr
from v22_asr_train import read_audio

REGIONAL = {"nghen", "hổng", "dùm", "mô", "ni", "chi", "rứa", "tê", "nớ", "bển", "hen"}
RESTARTS = ("à không", "à mà thôi", "ý tôi là", "ý mình là", "à nhầm")


def trait_tags(text, vocabulary):
    tokens = normalized_text(text).split()
    value = " ".join(tokens)
    return {
        "regional": bool(set(tokens) & (REGIONAL & vocabulary)),
        "disfluent": any(p in value for p in RESTARTS)
        or any(a == b for a, b in pairwise(tokens)),
    }


def summary(rows):
    if not rows:
        return {
            "clips": 0,
            "cer_percent": None,
            "broken_arguments": 0,
            "eligible_arguments": 0,
            "broken_samples": 0,
        }
    return {
        "clips": len(rows),
        "cer_percent": 100
        * sum(r["char_errors"] for r in rows)
        / sum(r["chars"] for r in rows),
        "broken_arguments": sum(r["broken_arguments"] for r in rows),
        "eligible_arguments": sum(r["eligible_arguments"] for r in rows),
        "broken_samples": len({r["source_id"] for r in rows if r["broken_arguments"]}),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("outputs/handoff/v22/C"))
    parser.add_argument("--public-sheet", type=Path)
    args = parser.parse_args()
    c = args.output
    if (c / "c1b-profile.json").exists():
        raise ValueError("C1b profile already complete; reuse it")
    train = read_jsonl(args.data_root / "train/train.jsonl")
    vocabulary = {
        w
        for r in train
        for t in [*r.get("history", []), r]
        for w in normalized_text(t.get("audio_text", "")).split()
    }
    dev = read_jsonl("outputs/handoff/v22/asr-data/asr_dev.jsonl")
    retained = {
        r["clip"]: r
        for r in read_jsonl(c / "c1-dev-errors.jsonl")
        if r["dataset"] == "wpm_e4_dev"
    }
    if set(retained) != {r["clip"] for r in dev}:
        raise ValueError("Retained C1 coverage mismatch")
    rows = []
    for r in dev:
        source = retained[r["clip"]]
        profile = energy_profile(read_audio(args.data_root / "train" / r["clip"]))
        rows.append(
            {
                "clip": r["clip"],
                "source_id": r["source_id"],
                "turn": r["turn"],
                **profile,
                **trait_tags(r["text"], vocabulary),
                "gold_characters_per_voiced_second": source["chars"]
                / max(0.01, profile["voiced_seconds"]),
                "char_errors": source["char_errors"],
                "chars": source["chars"],
                "cer": source["char_errors"] / max(1, source["chars"]),
                "eligible_arguments": len(source["eligible_arguments"]),
                "broken_arguments": len(source["broken_arguments"]),
                "name_error": "E1" in source["classes"],
            }
        )
    rms_q25 = float(np.percentile([r["rms_dbfs"] for r in rows], 25))
    fast_q75 = float(
        np.percentile([r["gold_characters_per_voiced_second"] for r in rows], 75)
    )
    error_q75 = float(np.percentile([r["cer"] for r in rows], 75))
    subsets = {
        "all": rows,
        "current": [r for r in rows if r["turn"] == "current"],
        "history": [r for r in rows if r["turn"] != "current"],
        "quiet_below_minus30_dbfs": [r for r in rows if r["rms_dbfs"] < -30],
        "quietest_quartile": [r for r in rows if r["rms_dbfs"] <= rms_q25],
        "other_three_loudness_quartiles": [r for r in rows if r["rms_dbfs"] > rms_q25],
        "fastest_quartile": [
            r for r in rows if r["gold_characters_per_voiced_second"] >= fast_q75
        ],
        "slower_three_quartiles": [
            r for r in rows if r["gold_characters_per_voiced_second"] < fast_q75
        ],
        "long_edge_silence_over_half_second": [
            r
            for r in rows
            if r["leading_silence_seconds"] + r["trailing_silence_seconds"] > 0.5
        ],
        "activity_at_either_edge": [
            r for r in rows if r["edge_start_active"] or r["edge_end_active"]
        ],
        "no_edge_activity": [
            r for r in rows if not r["edge_start_active"] and not r["edge_end_active"]
        ],
        "any_full_scale_samples": [r for r in rows if r["clipped_share"] > 0],
        "regional": [r for r in rows if r["regional"]],
        "not_regional": [r for r in rows if not r["regional"]],
        "disfluent": [r for r in rows if r["disfluent"]],
        "not_disfluent": [r for r in rows if not r["disfluent"]],
        "name_error": [r for r in rows if r["name_error"]],
        "high_error_quartile": [r for r in rows if r["cer"] >= error_q75],
    }
    features = [
        "rms_dbfs",
        "peak_dbfs",
        "clipped_share",
        "leading_silence_seconds",
        "trailing_silence_seconds",
        "gold_characters_per_voiced_second",
        "duration_seconds",
    ]
    correlations = {}
    for feature in features:
        correlations[feature] = {}
        for target in ["cer", "broken_arguments"]:
            cohort = (
                rows
                if target == "cer"
                else [r for r in rows if r["eligible_arguments"]]
            )
            x, y = [r[feature] for r in cohort], [r[target] for r in cohort]
            correlations[feature][target] = (
                float(spearmanr(x, y).statistic)
                if len(set(x)) > 1 and len(set(y)) > 1
                else None
            )
    high = subsets["high_error_quartile"]
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "subsets": {k: summary(v) for k, v in subsets.items()},
        "thresholds": {
            "quietest_quartile_rms_dbfs": rms_q25,
            "fastest_quartile_chars_per_voiced_second": fast_q75,
            "highest_error_quartile_cer": error_q75,
        },
        "spearman": correlations,
        "high_error_vs_rest_median": {
            k: {
                "high": float(np.median([r[k] for r in high])),
                "rest": float(np.median([r[k] for r in rows if r["cer"] < error_q75])),
            }
            for k in features
        },
        "notes": [
            "Speech activity is20ms frame RMS above max(-65dBFS,95th-percentile frame RMS-35dB),10ms hop.",
            "Edge activity is not proof of truncation. Silence and voiced rate are energy proxies.",
            "Regional/disfluency tags are train-gold lexical heuristics, not accent labels or manual fluency judgements.",
            "Broken-argument correlations use only current clips with eligible gold argument values; histories have no current tool label.",
            "Descriptive associations, not causal estimates; CER and argument metrics are retained C1 outputs.",
        ],
    }
    (c / "c1b-profile.json").write_text(json.dumps(report, indent=2) + "\n")
    (c / "c1b-dev-profile.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows)
    )
    train_manifest = read_jsonl("outputs/handoff/v22/asr-data/asr_train.jsonl")
    train_tags = [
        {
            "clip": r["clip"],
            "source_id": r["source_id"],
            **trait_tags(r["text"], vocabulary),
        }
        for r in train_manifest
    ]
    (c / "c1b-train-traits.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in train_tags)
    )
    if args.public_sheet:
        clips = re.findall(
            r"^## \d+\. (\S+\.wav)$", args.public_sheet.read_text(), flags=re.MULTILINE
        )
        if len(set(clips)) != 25:
            raise ValueError("Listening sheet must select exactly25 unique clips")
        records = [
            {
                "clip": clip,
                **energy_profile(read_audio(args.data_root / "public_test" / clip)),
            }
            for clip in clips
        ]
        dest = c / "analysis-public/c1b-listening-profile.jsonl"
        dest.write_text("".join(json.dumps(r) + "\n" for r in records))
    print(
        json.dumps(
            {
                "subsets": report["subsets"],
                "thresholds": report["thresholds"],
                "spearman": correlations,
            }
        )
    )


if __name__ == "__main__":
    main()
