"""Prepare and decode twenty public clips only after the final ASR fit is frozen."""

import argparse
import hashlib
import json
import math
import shutil
import time
from collections import defaultdict
from pathlib import Path

from lifemate.asr import audio_path, audio_references
from lifemate.run_io import atomic_json

MANIFEST = "v22-asr-public-sanity.json"


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def prepare(root, output):
    """Copy audio only, with no reference text, environments or task labels."""
    root, output = Path(root), Path(output)
    if output.exists():
        raise ValueError("Never replace a final-ASR sanity input")
    source = root / "public_test/public_test.jsonl"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    selected, seen = [], set()
    for row in rows:
        for reference in audio_references(row):
            if reference in seen:
                continue
            path = audio_path(root, "public_test", reference)
            seen.add(reference)
            selected.append((row["id"], path))
            if len(selected) == 20:
                break
        if len(selected) == 20:
            break
    if len(selected) != 20:
        raise ValueError("Require twenty distinct public audio clips")
    (output / "audio").mkdir(parents=True)
    clips = []
    for index, (source_id, path) in enumerate(selected):
        target = output / "audio" / f"{index:02d}.wav"
        shutil.copyfile(path, target)
        clips.append(
            {
                "source_id": source_id,
                "audio": str(target.relative_to(output)),
                "sha256": digest(target),
            }
        )
    manifest = {
        "kind": "v22-final-asr-public-inference-only",
        "training": False,
        "selection": "First twenty unique clips in original public row order",
        "source_sha256": digest(source),
        "clips": clips,
    }
    atomic_json(output / MANIFEST, manifest)
    return digest(output / MANIFEST)


def verify(root, expected):
    root = Path(root).resolve()
    if digest(root / MANIFEST) != expected:
        raise ValueError("Public sanity input changed")
    manifest = json.loads((root / MANIFEST).read_text())
    if (
        manifest.get("kind") != "v22-final-asr-public-inference-only"
        or manifest.get("training") is not False
        or len(manifest["clips"]) != 20
        or len({row["audio"] for row in manifest["clips"]}) != 20
    ):
        raise ValueError("Require exactly twenty inference-only audio clips")
    for row in manifest["clips"]:
        path = (root / row["audio"]).resolve()
        if (
            set(row) != {"source_id", "audio", "sha256"}
            or not path.is_relative_to(root / "audio")
            or path.suffix != ".wav"
            or digest(path) != row["sha256"]
        ):
            raise ValueError("Public sanity audio changed or contains other fields")
    return manifest


def measure(root, manifest, asr, clock=time.monotonic):
    groups = defaultdict(list)
    for row in manifest["clips"]:
        groups[row["source_id"]].append(row)
    transcripts, total = [], 0.0
    for source, rows in groups.items():
        paths = [Path(root) / row["audio"] for row in rows]
        asr.begin_sample(paths)
        started = clock()
        texts = [asr.transcribe(path, deadline=started + 30) for path in paths]
        elapsed = clock() - started
        if (
            not math.isfinite(elapsed)
            or elapsed < 0
            or any(not isinstance(text, str) or not text.strip() for text in texts)
        ):
            raise ValueError("Final ASR produced empty text or invalid timing")
        total += elapsed
        transcripts.extend(
            {
                "source_id": source,
                "audio": row["audio"],
                "text": text,
                "seconds": elapsed / len(rows),
            }
            for row, text in zip(rows, texts, strict=True)
        )
    return transcripts, total


def run(model, root, expected, output):
    from v22_release_asr import BatchedASR

    model, root, output = map(Path, (model, root, output))
    if output.exists():
        raise ValueError("Never replace a final-ASR sanity result")
    manifest = verify(root, expected)
    export = json.loads((model / "export.json").read_text())
    if export["status"] != "EXPORTED_SANITY_PENDING":
        raise ValueError("Sanity must use a completed, frozen final ASR export")
    for name, expected_hash in export["files_sha256"].items():
        path = (model / name).resolve()
        if not path.is_relative_to(model.resolve()) or digest(path) != expected_hash:
            raise ValueError("Final ASR export changed")
    asr = BatchedASR(model, export["kind"])
    transcripts, seconds = measure(root, manifest, asr)
    output.mkdir(parents=True)
    target = output / "transcripts.jsonl"
    target.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in transcripts)
    )
    result = {
        "status": "NONEMPTY_PASS_LANGUAGE_REVIEW_PENDING",
        "clips": len(transcripts),
        "empty": 0,
        "decoding": "sample-batched, greedy, Vietnamese, no timestamps",
        "decode_seconds_per_clip": seconds / len(transcripts),
        "public_input_sha256": expected,
        "export_sha256": digest(model / "export.json"),
        "transcripts_sha256": digest(target),
        "training": False,
    }
    atomic_json(output / "sanity.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "root", "expected", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.model, args.root, args.expected, args.output)))
