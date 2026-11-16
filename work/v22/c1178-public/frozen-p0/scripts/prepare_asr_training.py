"""Freeze original-train audio/text for CUDA ASR LoRA; never run ASR locally."""

import argparse
import hashlib
import json
import os
import shutil
from collections import defaultdict
from pathlib import Path

from lifemate.asr import audio_path, audio_references
from lifemate.data import select_rows
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def split_sources(rows, hashes, fraction=0.1, seed=2026):
    """Keep source histories and any byte-identical audio in the same partition."""
    if not 0 < fraction < 1 or len(rows) < 2:
        raise ValueError("Need at least two sources and a heldout fraction in (0, 1)")
    parents = {r["id"]: r["id"] for r in rows}
    if len(parents) != len(rows):
        raise ValueError("Duplicate source IDs")

    def find(value):
        while parents[value] != value:
            parents[value] = parents[parents[value]]
            value = parents[value]
        return value

    owners = {}
    for row in rows:
        for ref in audio_references(row):
            h = hashes[ref]
            if h in owners:
                parents[find(row["id"])] = find(owners[h])
            else:
                owners[h] = row["id"]
    groups = defaultdict(list)
    for row in rows:
        groups[find(row["id"])].append(row["id"])
    ranked = sorted(
        (sorted(group) for group in groups.values()),
        key=lambda group: hashlib.sha256(
            f"{seed}:{json.dumps(group)}".encode()
        ).hexdigest(),
    )
    if len(ranked) < 2:
        raise ValueError("All sources share audio; no disjoint heldout is possible")
    target = max(1, round(len(rows) * fraction))
    heldout = set()
    for group in ranked[:-1]:
        if len(heldout) >= target:
            break
        heldout.update(group)
    return {
        "train": sorted(set(parents) - heldout),
        "train-heldout": sorted(heldout),
    }


def gold_by_hash(rows, hashes):
    result = {}
    for row in rows:
        turns = [t for t in row.get("history", []) if t.get("role") == "user"]
        for turn in [*turns, row]:
            text = turn["audio_text"]
            h = hashes[turn["audio"]]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Missing original-train transcript")
            if h in result and result[h] != text:
                raise ValueError(
                    "Byte-identical audio has conflicting gold transcripts"
                )
            result[h] = text
    return result


def prepare(root, output, original, accepted):
    output, original, accepted = map(Path, (output, original, accepted))
    if (
        output.exists()
        or output.is_absolute()
        or not output.resolve().is_relative_to(Path("outputs").resolve())
    ):
        raise ValueError("Use a fresh relative directory under outputs/")
    report = json.loads(accepted.read_text())
    provenance = report["provenance"]
    if (
        report["status"] != "complete"
        or provenance["original_manifest_sha256"] != digest(original)
        or provenance["dataset_sha256"] != digest(Path(root) / "train/train.jsonl")
    ):
        raise ValueError("T009 provenance does not match original train")
    all_rows = select_rows(root, "train", original, "train")
    hashes = provenance["audio_sha256"]
    rows = [r for r in all_rows if set(audio_references(r)) <= hashes.keys()]
    references = {ref for row in rows for ref in audio_references(row)}
    if len(rows) != provenance["samples"] or references != set(hashes):
        raise ValueError("Accepted T009 source coverage changed")
    partitions = split_sources(rows, hashes)
    gold = gold_by_hash(rows, hashes)
    paths = {ref: audio_path(root, "train", ref) for ref in references}
    if any(digest(path) != hashes[ref] for ref, path in paths.items()):
        raise ValueError("Audio bytes changed since accepted T009")
    output.mkdir(parents=True)
    (output / "audio").mkdir()
    for ref, path in sorted(paths.items()):
        target = output / "audio" / f"{hashes[ref]}.wav"
        if not target.exists():
            shutil.copyfile(path, target)
    counts, audio_sets = {}, {}
    for name, ids in partitions.items():
        selected = set(ids)
        audio_set = {
            hashes[ref]
            for row in rows
            if row["id"] in selected
            for ref in audio_references(row)
        }
        audio_sets[name] = audio_set
        records = [
            {"audio": f"audio/{h}.wav", "text": gold[h]} for h in sorted(audio_set)
        ]
        (output / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        )
        counts[name] = {"sources": len(ids), "audio": len(records)}
    if audio_sets["train"] & audio_sets["train-heldout"]:
        raise ValueError("Train/heldout audio overlap")
    atomic_json(output / "source-partitions.json", partitions)
    manifest = {
        "kind": "original-train-only-asr-v5",
        "original_manifest_sha256": digest(original),
        "accepted_T009_report_sha256": digest(accepted),
        "dataset_sha256": provenance["dataset_sha256"],
        "builder_sha256": digest(__file__),
        "original_train_sources": len(all_rows),
        "accepted_sources": len(rows),
        "split": "seed 2026; 10% by source, joining byte-identical audio",
        "counts": counts,
        "files_sha256": {
            str(p.relative_to(output)): digest(p)
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
        "model_inference": False,
    }
    atomic_json(output / "manifest.json", manifest)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=os.getenv("LIFEMATE_DATA_ROOT"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--original", default="outputs/splits.json")
    parser.add_argument("--accepted", default="outputs/p4-train-asr-01/report.json")
    args = parser.parse_args()
    if not args.root:
        parser.error("Set LIFEMATE_DATA_ROOT or --root")
    print(json.dumps(prepare(args.root, args.output, args.original, args.accepted)))
