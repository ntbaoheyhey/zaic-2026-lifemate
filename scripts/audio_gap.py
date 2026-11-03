"""Offline dev-A audio diagnosis; raw details stay in ignored outputs/."""

import argparse
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from asr_slot_audit import audit_sample, check_selection, present
from diagnose_runs import effective, percentile

from lifemate.asr import audio_references, edit_distance, normalized_text
from lifemate.data import read_jsonl, select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def slot_type(slot):
    """Surface categories, never a semantic repair or inference-time policy."""
    text = str(slot["value"])
    path = ".".join(map(str, slot["path"])).lower()
    if re.search(r"money|amount|price|cost|balance|currency", path) or re.search(
        r"đồng|vnd|usd|₫|\$", text, re.IGNORECASE
    ):
        return "currency"
    if re.search(r"date|time|start|end|day|month|year", path) or re.search(
        r"\d{1,4}[-/:]\d{1,2}", text
    ):
        return "date-time"
    if isinstance(slot["value"], (int, float)) or re.fullmatch(r"[+-]?[\d.,]+", text):
        return "number"
    return "name-or-other-text"


def surface_counts(gold, predicted):
    ref, hyp = normalized_text(gold), normalized_text(predicted)
    return Counter(
        turns=1,
        words=len(ref.split()),
        chars=len(ref),
        word_errors=edit_distance(ref.split(), hyp.split()),
        char_errors=edit_distance(ref, hyp),
    )


def surface_summary(counts):
    return {
        **dict(counts),
        "wer": counts["word_errors"] / counts["words"] if counts["words"] else None,
        "cer": counts["char_errors"] / counts["chars"] if counts["chars"] else None,
    }


def asr_measurements(rows, traces, catalog):
    """Score only after inference, with each sample's own observed transcripts."""
    by_id = {t["id"]: t for t in traces}
    if len(by_id) != len(traces) or set(by_id) != {r["id"] for r in rows}:
        raise ValueError("ASR traces must match the selected IDs exactly")
    surfaces = defaultdict(Counter)
    slots = defaultdict(Counter)
    losses, details, files = {}, [], set()
    segment_times, sample_times, counts = [], [], []
    duplicate_calls = expected_refs = 0
    missing = Counter()
    for row in rows:
        trace = by_id[row["id"]]
        segments = trace["asr_segments"]
        transcripts = {s["audio"]: s["text"] for s in segments}
        refs = audio_references(row)
        expected_refs += len(refs)
        duplicate_calls += len(segments) - len(transcripts)
        if set(transcripts) - set(refs):
            raise ValueError("Unexpected audio in sample ASR trace")
        counts.append(len(segments))
        segment_times.extend(s["elapsed_seconds"] for s in segments)
        sample_times.append(
            trace.get("asr_seconds", sum(s["elapsed_seconds"] for s in segments))
        )
        turns = [t for t in row.get("history", []) if t.get("role") == "user"] + [row]
        for index, turn in enumerate(turns):
            role = "current" if index == len(turns) - 1 else "history"
            audio = turn["audio"]
            if audio not in transcripts:
                missing[role] += 1
                continue
            count = surface_counts(turn["audio_text"], transcripts[audio])
            surfaces[role].update(count)
            surfaces["all_occurrences"].update(count)
            if audio not in files:
                surfaces["unique_audio"].update(count)
                files.add(audio)
        if set(refs) - transcripts.keys():
            losses[row["id"]] = {
                "current": [],
                "history": [],
                "missing_transcripts": True,
            }
            continue
        audit = audit_sample(row, catalog, transcripts)
        current, history = [], []
        for slot in audit["slots"]:
            stats = slots[slot_type(slot)]
            stats["total"] += 1
            stats["gold_present"] += slot["in_gold"]
            stats["gold_absent"] += not slot["in_gold"]
            stats["asr_lost"] += slot["lost_by_asr"]
            if slot["lost_by_asr"]:
                if present(slot["value"], [row["audio_text"]]):
                    current.append(slot)
                else:
                    history.append(slot)
        losses[row["id"]] = {
            "current": current,
            "history": history,
            "missing_transcripts": False,
        }
        details.append(audit)
    for stats in slots.values():
        stats["recall_gold_present"] = (
            (stats["gold_present"] - stats["asr_lost"]) / stats["gold_present"]
            if stats["gold_present"]
            else None
        )
    summary = {
        "surface": {k: surface_summary(v) for k, v in surfaces.items()},
        "normalization": "NFC, lowercase, word characters; punctuation removed; written numbers remain different from digits.",
        "slots": dict(slots),
        "missing_turns": dict(missing),
        "timing": {
            "samples": len(rows),
            "transcribed_segments": len(segment_times),
            "expected_unique_per_sample": expected_refs,
            "unique_files": len(files),
            "duplicate_calls_within_sample": duplicate_calls,
            "segments_per_sample_p50": percentile(counts, 0.5),
            "segments_per_sample_p95": percentile(counts, 0.95),
            "per_segment_p50_seconds": percentile(segment_times, 0.5),
            "per_segment_p95_seconds": percentile(segment_times, 0.95),
            "per_sample_p50_seconds": percentile(sample_times, 0.5),
            "per_sample_p95_seconds": percentile(sample_times, 0.95),
        },
        "limitations": "Surface error and exact scalar presence are heuristics. Gold-absent slots are not ASR losses; name-or-other-text includes non-name strings. Missing turns are excluded and counted explicitly.",
    }
    return summary, losses, details


def loss_group(gold, audio, slot_loss):
    if audio.get("timed_out") and not gold.get("timed_out"):
        return "c_audio_only_timeout"
    if slot_loss["current"]:
        return "a_current_entity_lost"
    if slot_loss["history"]:
        return "d_history_entity_lost"
    if gold["predicted_calls"] and not audio["predicted_calls"]:
        return "b_audio_no_calls"
    return "e_other"


def diagnose(rows, gold_metrics, audio_metrics, traces, catalog):
    ids = {r["id"] for r in rows}
    gold = {d["id"]: d for d in gold_metrics["details"]}
    audio = {d["id"]: d for d in audio_metrics["details"]}
    if gold.keys() != ids or audio.keys() != ids:
        raise ValueError("Gold/audio metrics must have the same selected IDs")
    summary, losses, details = asr_measurements(rows, traces, catalog)
    groups = defaultdict(lambda: {"samples": 0, "lost_score_points": 0.0})
    assignment = []
    for ident, gold_detail in gold.items():
        delta = 100 * (effective(audio[ident]) - effective(gold_detail))
        if delta >= 0:
            continue
        name = loss_group(gold_detail, audio[ident], losses[ident])
        groups[name]["samples"] += 1
        groups[name]["lost_score_points"] += -delta / len(rows)
        assignment.append({"id": ident, "group": name, "delta_points": delta})
    zero_calls = [
        t
        for t in traces
        if not audio[t["id"]]["predicted_calls"] and gold[t["id"]]["predicted_calls"]
    ]
    summary.update(
        kind="Offline diagnosis of existing dev-A runs; no model evaluation or held-out use",
        samples=len(rows),
        gold_score=sum(effective(d) for d in gold.values()) * 100 / len(rows),
        audio_score=sum(effective(d) for d in audio.values()) * 100 / len(rows),
        losing_samples=len(assignment),
        primary_loss_groups=dict(groups),
        classification="Mutually exclusive heuristic priority: audio-only timeout, current gold-present slot lost, history-only gold-present slot lost, no audio calls while gold has calls, other. These are supported hypotheses, not proven causes.",
        no_calls_vs_gold={
            "samples": len(zero_calls),
            "stop_reasons": dict(Counter(t["stop_reason"] for t in zero_calls)),
            "samples_with_validation_errors": sum(
                any(e.get("validation_error") for e in t["trace"]) for t in zero_calls
            ),
        },
        cache_observation="transcribe_row deduplicates audio references within each sample and transcribes history once before the agent loop; no cross-sample cache.",
    )
    return summary, {"classification": assignment, "slot_audits": details}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--manifest", default="outputs/dev-ab.json")
    p.add_argument("--gold", default="outputs/e5-v4-dev-a-gold-01.metrics.json")
    p.add_argument("--audio", default="outputs/e5-v4-dev-a-audio-01.metrics.json")
    p.add_argument("--traces", default="outputs/e5-v4-dev-a-audio-01.traces.jsonl")
    p.add_argument("--output", default="research/lifemate/audio-gap-v5.json")
    p.add_argument("--details", default="outputs/audio-gap-v5-details.json")
    args = p.parse_args()
    if Path(args.output).exists() or Path(args.details).exists():
        raise ValueError("Never overwrite a diagnosis")
    if not Path(args.details).resolve().is_relative_to(Path("outputs").resolve()):
        raise ValueError("Raw details must stay in local outputs/")
    check_selection(
        json.loads(Path(args.manifest).read_text()),
        json.loads(Path("outputs/splits.json").read_text()),
        "dev-A",
    )
    rows = select_rows(args.root, "train", args.manifest, "dev-A")
    if len(rows) != 152:
        raise ValueError("M1 requires all 152 dev-A IDs")
    summary, details = diagnose(
        rows,
        json.loads(Path(args.gold).read_text()),
        json.loads(Path(args.audio).read_text()),
        read_jsonl(args.traces),
        tools_from_catalog(args.root, "train"),
    )
    summary["sha256"] = {
        s: hashlib.sha256(Path(s).read_bytes()).hexdigest()
        for s in [
            args.manifest,
            args.gold,
            args.audio,
            args.traces,
            "outputs/splits.json",
        ]
    }
    atomic_json(args.output, summary)
    atomic_json(args.details, details)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
