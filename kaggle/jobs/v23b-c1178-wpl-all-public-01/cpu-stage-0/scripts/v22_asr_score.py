"""Score frozen ASR_DEV transcripts locally with the existing CER and slot audit."""

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from audio_gap import asr_measurements
from v22_asr_manifest import sha256

from lifemate.data import tools_from_catalog
from lifemate.run_io import atomic_json


def transcript_traces(clips, transcripts):
    expected = {row["clip"]: row for row in clips}
    if len(expected) != len(clips):
        raise ValueError("Duplicate reference clip")
    observed, groups = set(), defaultdict(list)
    for row in transcripts:
        clip = row["clip"]
        if clip in observed or clip not in expected:
            raise ValueError("Duplicate or unexpected transcript clip")
        observed.add(clip)
        ref = expected[clip]
        if any(row[key] != ref[key] for key in ("source_id", "turn", "fold")):
            raise ValueError("Transcript source, turn or fold changed")
        seconds = row["elapsed_seconds"]
        if (
            not isinstance(row["text"], str)
            or not isinstance(seconds, (int, float))
            or not math.isfinite(seconds)
            or seconds < 0
        ):
            raise ValueError("Invalid transcript or decode duration")
        groups[row["source_id"]].append(
            {"audio": clip, "text": row["text"], "elapsed_seconds": seconds}
        )
    if observed != expected.keys():
        raise ValueError("Incomplete transcript coverage")
    return [
        {
            "id": source,
            "asr_segments": segments,
            "asr_seconds": sum(r["elapsed_seconds"] for r in segments),
        }
        for source, segments in groups.items()
    ]


def passes(cer, name_losses):
    """Exactly the two B2 alternatives; A152 promotion is a separate B3 step."""
    return cer <= 0.09 or (cer <= 0.11 and name_losses <= 5)


def choose(records, passing_only=True):
    pool = [r for r in records if r["passes_screen"] or not passing_only]
    if not pool:
        return None
    minimum = min(r["cer"] for r in pool)
    tied = [r for r in pool if r["cer"] <= minimum + 0.005 + 1e-12]
    return min(
        tied,
        key=lambda r: (
            r["name_slots_lost"] + r["number_slots_lost"],
            r["decode_seconds_per_clip"],
            r["cer"],
            r["epoch"],
            r["model"],
        ),
    )


def score(root, data, transcripts, model, epoch, job):
    root, data, transcripts = map(Path, (root, data, transcripts))
    manifest = json.loads((data / "manifest.json").read_text())
    if (
        sha256(data / "clips.jsonl") != manifest["clips_sha256"]
        or sha256(root / "train/train.jsonl") != manifest["source_sha256"]
    ):
        raise ValueError("Frozen ASR source changed")
    clips = [
        r
        for r in map(json.loads, (data / "clips.jsonl").read_text().splitlines())
        if r["split"] == "ASR_DEV"
    ]
    ids = {r["source_id"] for r in clips}
    if len(clips) != 534 or len(ids) != 152:
        raise ValueError("Require the complete ASR_DEV panel")
    rows = [
        r
        for r in map(json.loads, (root / "train/train.jsonl").read_text().splitlines())
        if r["id"] in ids
    ]
    observed = list(map(json.loads, transcripts.read_text().splitlines()))
    traces = transcript_traces(clips, observed)
    measured, _, _ = asr_measurements(rows, traces, tools_from_catalog(root, "train"))
    name, number = [measured["slots"][key] for key in ("name-or-other-text", "number")]
    if (name["gold_present"], number["gold_present"]) != (26, 17):
        raise ValueError("Frozen slot-audit denominators changed")
    cer = measured["surface"]["unique_audio"]["cer"]
    seconds = sum(r["asr_seconds"] for r in traces)
    return {
        "model": model,
        "epoch": epoch,
        "job": job,
        "clips": len(clips),
        "sources": len(ids),
        "cer": cer,
        "name_slots_lost": name["asr_lost"],
        "name_slots_total": 26,
        "number_slots_lost": number["asr_lost"],
        "number_slots_total": 17,
        "decode_seconds_per_clip": seconds / len(clips),
        "decode_seconds_per_sample": seconds / len(ids),
        "passes_screen": passes(cer, name["asr_lost"]),
        "empty": sum(not r["text"].strip() for r in observed),
        "transcripts_sha256": sha256(transcripts),
        "manifest_sha256": sha256(data / "manifest.json"),
        "source_ids_sha256": hashlib.sha256(
            "\n".join(sorted(ids)).encode()
        ).hexdigest(),
        "measurements": measured,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "data", "transcripts", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--epoch", type=int, required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    if args.output.exists() or args.epoch < 1:
        parser.error("Require a fresh result path and a completed positive epoch")
    result = score(
        args.root, args.data, args.transcripts, args.model, args.epoch, args.job
    )
    atomic_json(args.output, result)
    print(json.dumps({k: v for k, v in result.items() if k != "measurements"}))


if __name__ == "__main__":
    main()
