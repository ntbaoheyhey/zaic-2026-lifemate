"""Freeze v22 train-only ASR clips, A152 holdout and source-level crossfit folds."""

import argparse
import hashlib
import json
import os
import shutil
import wave
from collections import Counter
from pathlib import Path

from lifemate.asr import audio_path
from lifemate.run_io import atomic_json


def sha256(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def source_fold(source_id):
    return int(hashlib.sha1(source_id.encode()).hexdigest(), 16) % 2


def records(rows, dev_ids):
    sources, clips, result = set(), set(), []
    for row in rows:
        source = row["id"]
        if not source.startswith("train_") or source in sources:
            raise ValueError("Only unique original train sources are allowed")
        sources.add(source)
        turns = [
            (i, t)
            for i, t in enumerate(row.get("history", []))
            if t.get("role") == "user"
        ]
        turns.append(("current", row))
        for turn, item in turns:
            clip, text = item["audio"], item["audio_text"]
            if clip in clips or not isinstance(text, str) or not text.strip():
                raise ValueError("Duplicate clip or missing original transcript")
            clips.add(clip)
            result.append(
                {
                    "clip": clip,
                    "source_id": source,
                    "turn": turn,
                    "text": text,
                    "fold": source_fold(source),
                    "split": "ASR_DEV" if source in dev_ids else "ASR_TRAIN",
                }
            )
    if not dev_ids <= sources:
        raise ValueError("A152 contains an unknown source")
    return result


def build(root, dev_manifest, output, copy_audio=False):
    root, output = Path(root), Path(output)
    source = root / "train/train.jsonl"
    dev = json.loads(Path(dev_manifest).read_text())
    if dev["dataset_sha256"] != sha256(source):
        raise ValueError("A152 manifest refers to a different train kit")
    rows = [
        json.loads(line) for line in source.read_text().splitlines() if line.strip()
    ]
    result = records(rows, set(dev["partitions"]["dev-A"]))
    counts = Counter(r["split"] for r in result)
    if len(rows) != 1545 or counts != {"ASR_DEV": 534, "ASR_TRAIN": 4502}:
        raise ValueError(f"Unexpected v22 source/clip coverage: {len(rows)}, {counts}")
    if output.exists():
        raise ValueError("Use a fresh manifest output")
    output.mkdir(parents=True)
    hash_splits, duration = {}, 0
    for item in result:
        path = audio_path(root, "train", item["clip"])
        digest = sha256(path)
        if digest in hash_splits and hash_splits[digest] != item["split"]:
            raise ValueError("Byte-identical audio crosses the A152 holdout")
        hash_splits[digest] = item["split"]
        with wave.open(str(path)) as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
                16000,
                1,
                2,
            ):
                raise ValueError("Expected 16 kHz mono PCM16 train audio")
            seconds = wav.getnframes() / 16000
        item.update(audio=item["clip"], sha256=digest, seconds=seconds)
        duration += seconds
        if copy_audio:
            target = output / item["audio"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    for name, selected in [
        ("clips", result),
        *[(s.lower(), [r for r in result if r["split"] == s]) for s in counts],
    ]:
        (output / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in selected)
        )
    manifest = {
        "kind": "v22-original-train-asr",
        "sources": len(rows),
        "clips": len(result),
        "counts": dict(counts),
        "audio_hours": duration / 3600,
        "source_sha256": sha256(source),
        "a152_manifest_sha256": sha256(dev_manifest),
        "clips_sha256": sha256(output / "clips.jsonl"),
        "fold_rule": "int(sha1(source_id),16) mod 2",
        "audio_copied": copy_audio,
        "fold_clips": dict(Counter(r["fold"] for r in result)),
        "text_policy": "audio_text preserved exactly; no public data, labels or final states",
    }
    atomic_json(output / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not os.getenv("LIFEMATE_DATA_ROOT"),
    )
    parser.add_argument("--dev-manifest", default="outputs/dev-ab.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--copy-audio", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.dev_manifest, args.output, args.copy_audio)))


if __name__ == "__main__":
    main()
