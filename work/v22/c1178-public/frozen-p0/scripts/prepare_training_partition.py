"""Metadata-only P4 filter: original train, held-out dedup, grouped loss split.

Reads transcript metadata for deduplication, never labels or environment state.
This is not inference, gold replay, a quality measurement, or a G3 pass.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path

from lifemate.run_io import atomic_json


def normalize(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Every sample must have nonempty transcript metadata")
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()))


def trigrams(text):
    words = text.split()
    return {tuple(words[i : i + 3]) for i in range(len(words) - 2)}


def validate_manifests(original, dev_ab, available_ids):
    if original["dataset_sha256"] != dev_ab["dataset_sha256"]:
        raise ValueError("Dataset provenance differs between manifests")
    parts = original["partitions"]
    if set(parts) != {"train", "dev", "validation"}:
        raise ValueError("Expected unchanged original train/dev/validation manifest")
    combined = [sid for ids in parts.values() for sid in ids]
    if len(combined) != len(set(combined)) or set(combined) != set(available_ids):
        raise ValueError("Original partitions overlap or do not cover the dataset")
    a, b = dev_ab["partitions"]["dev-A"], dev_ab["partitions"]["dev-B"]
    if len(a + b) != len(set(a + b)) or set(a + b) != set(parts["dev"]):
        raise ValueError("dev-A/dev-B must partition the original dev exactly")


def prepare(
    metadata, original, dev_ab, threshold=0.8, holdout_fraction=0.05, seed=2026
):
    if not 0 < threshold <= 1 or not 0 < holdout_fraction < 1:
        raise ValueError("Invalid dedup threshold or training holdout fraction")
    by_id = {row["id"]: row for row in metadata}
    if len(by_id) != len(metadata):
        raise ValueError("Duplicate dataset IDs")
    validate_manifests(original, dev_ab, by_id)
    text = {sid: normalize(row["audio_text"]) for sid, row in by_id.items()}
    if not all(text.values()):
        raise ValueError("Transcript metadata normalizes to an empty string")
    heldout = {
        **{sid: "dev-A" for sid in dev_ab["partitions"]["dev-A"]},
        **{sid: "dev-B" for sid in dev_ab["partitions"]["dev-B"]},
        **{sid: "validation" for sid in original["partitions"]["validation"]},
    }
    exact, inverted = defaultdict(set), defaultdict(set)
    grams = {}
    for sid in heldout:
        exact[text[sid]].add(sid)
        grams[sid] = trigrams(text[sid])
        for gram in grams[sid]:
            inverted[gram].add(sid)
    removed = []
    groups = defaultdict(list)
    matches_by_partition = {key: set() for key in ("dev-A", "dev-B", "validation")}
    for sid in sorted(original["partitions"]["train"]):
        current = trigrams(text[sid])
        candidates = set(exact.get(text[sid], set()))
        for gram in current:
            candidates.update(inverted.get(gram, set()))
        matches = []
        for other in sorted(candidates):
            same = text[sid] == text[other]
            union = current | grams[other]
            score = len(current & grams[other]) / len(union) if union else 0
            if same or score > threshold:
                matches.append(
                    {
                        "heldout_id": other,
                        "partition": heldout[other],
                        "exact": same,
                        "jaccard": score,
                    }
                )
                matches_by_partition[heldout[other]].add(sid)
        if matches:
            removed.append({"id": sid, "matches": matches})
        else:
            groups[text[sid]].append(sid)
    if len(groups) < 2:
        raise ValueError("Fewer than two transcript groups after deduplication")
    ranked = sorted(
        groups, key=lambda t: hashlib.sha256(f"{seed}:{t}".encode()).hexdigest()
    )
    n_heldout = max(1, min(len(ranked) - 1, math.ceil(len(ranked) * holdout_fraction)))
    held_groups = set(ranked[:n_heldout])
    parts = {"train": [], "train-heldout": []}
    for group in ranked:
        partition = "train-heldout" if group in held_groups else "train"
        parts[partition].extend(sorted(groups[group]))
    manifest = {
        "version": 1,
        "source_split": "train",
        "dataset_sha256": original["dataset_sha256"],
        "seed": seed,
        "partitions": parts,
        "counts": {name: len(ids) for name, ids in parts.items()},
        "method": "Original train only; held-out last-request dedup; deterministic transcript-grouped loss split",
    }
    report = {
        "kind": "Metadata-only P4 preparation; no model evaluation, not G3",
        "read_fields": ["id", "audio_text"],
        "dedup_scope": "Current user request, NFC/casefold/word tokens; exact equality or word 3-gram Jaccard strictly above threshold",
        "threshold": threshold,
        "train_before": len(original["partitions"]["train"]),
        "removed_samples": len(removed),
        "removed_fraction": len(removed) / len(original["partitions"]["train"]),
        "matches_by_partition": {k: len(v) for k, v in matches_by_partition.items()},
        "note": "Partition match counts may overlap; texts shorter than 3 words use exact matching only",
        "transcript_groups_after": len(groups),
        "heldout_groups": n_heldout,
        "requested_heldout_group_fraction": holdout_fraction,
        "counts": manifest["counts"],
        "heldout_inference_uses": 0,
        "gate_g3_passed": False,
        "remaining": [
            "Gold tool replay and step-wise trajectories",
            "Train ASR and slot filtering",
            "Tokenizer length statistics",
            "Final leakage tests",
        ],
    }
    return manifest, report, removed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    parser.add_argument("--dev-ab", default="outputs/dev-ab.json", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--threshold", default=0.8, type=float)
    parser.add_argument("--heldout-fraction", default=0.05, type=float)
    parser.add_argument("--seed", default=2026, type=int)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("Output directory exists; use a fresh run directory")
    source = args.root / "train/train.jsonl"
    original = json.loads(args.original_manifest.read_text())
    dev_ab = json.loads(args.dev_ab.read_text())
    dataset_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    if dataset_hash != original["dataset_sha256"]:
        raise ValueError("Dataset differs from the original manifest")
    metadata = []
    with source.open() as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                metadata.append({key: row[key] for key in ("id", "audio_text")})
    manifest, report, removed = prepare(
        metadata, original, dev_ab, args.threshold, args.heldout_fraction, args.seed
    )
    provenance = {
        "dataset_sha256": dataset_hash,
        "original_manifest_sha256": hashlib.sha256(
            args.original_manifest.read_bytes()
        ).hexdigest(),
        "dev_ab_sha256": hashlib.sha256(args.dev_ab.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    manifest["provenance"] = report["provenance"] = provenance
    args.output_dir.mkdir(parents=True, exist_ok=False)
    atomic_json(args.output_dir / "manifest.json", manifest)
    atomic_json(args.output_dir / "report.json", report)
    atomic_json(args.output_dir / "dedup-details.json", removed)
    print(
        json.dumps(
            {
                "output": str(args.output_dir),
                "removed": report["removed_samples"],
                "counts": manifest["counts"],
                "g3_passed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
