"""Freeze v8 agent evaluation IDs not seen by the current LLM or its few-shot bank."""

import argparse
import hashlib
import json
from pathlib import Path

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def select_ids(original, rows, excluded, size=150, seed=2026):
    """Group exact normalized requests so duplicate text cannot cross the boundary."""
    import unicodedata

    def group(row):
        return " ".join(
            unicodedata.normalize("NFC", row["audio_text"]).casefold().split()
        )

    by_id = {row["id"]: row for row in rows}
    if not set(excluded) <= set(original) or not set(original) <= by_id.keys():
        raise ValueError("Holdout provenance is outside original train")
    exposed_text = {group(by_id[sid]) for sid in excluded}
    eligible = [
        sid
        for sid in original
        if sid not in excluded and group(by_id[sid]) not in exposed_text
    ]
    eligible.sort(
        key=lambda sid: hashlib.sha256(f"v8-R:{seed}:{sid}".encode()).hexdigest()
    )
    if len(eligible) < size:
        raise ValueError("Insufficient independent original-train sources")
    return eligible[:size], len(eligible)


def prepare(root, output):
    if output.exists() or output.is_absolute() or ".." in output.parts:
        raise ValueError("Use a fresh repository-relative output")
    manifest_path = Path("outputs/splits.json")
    manifest = json.loads(manifest_path.read_text())
    raw_path = root / "train/train.jsonl"
    if digest(raw_path) != manifest["dataset_sha256"]:
        raise ValueError("Original source bytes differ")
    original = manifest["partitions"]["train"]
    if len(original) != 1081:
        raise ValueError("Require original train1081")
    sources = [
        Path("outputs/kaggle/v6-ft-fast-epoch-01/dataset/train.jsonl"),
        Path("outputs/kaggle/v6-ft-main-epoch-01/dataset/train.jsonl"),
        Path("outputs/e5-fewshot-bank-v4-02/examples.jsonl"),
    ]
    trained = {row["source_id"] for p in sources[:2] for row in read_jsonl(p)}
    demonstrations = {row["id"] for row in read_jsonl(sources[2])}
    selected, eligible = select_ids(
        original, read_jsonl(raw_path), trained | demonstrations
    )
    record = {
        "schema_version": 1,
        "partition": "train-heldout-agent",
        "ids": selected,
        "ids_sha256": hashlib.sha256("\n".join(selected).encode()).hexdigest(),
        "samples": len(selected),
        "eligible": eligible,
        "excluded_trained_sources": len(trained),
        "excluded_fewshot_sources": len(demonstrations),
        "overlap": 0,
        "dataset_sha256": manifest["dataset_sha256"],
        "original_manifest_sha256": digest(manifest_path),
        "exposure_sha256": {str(p): digest(p) for p in sources},
        "scope": "Current fast/main LLM train and E5 bank; gold agent evaluation. ASR exposure is separate.",
        "policy": "Never add these IDs to future training or few-shot. No dev/validation/public IDs. No quality claims.",
    }
    output.mkdir(parents=True)
    atomic_json(output / "manifest.json", record)
    return {k: record[k] for k in ("samples", "eligible", "overlap", "ids_sha256")}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(prepare(args.root, args.output)))
