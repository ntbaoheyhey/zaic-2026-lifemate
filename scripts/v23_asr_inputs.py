"""Resolve duplicated Kaggle ASR mounts while retaining exact train-audio pins."""

import hashlib
import json
import tarfile
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned_asr_data(inputs, manifest_sha256, selection, split, unpack):
    if split not in {"ASR_TRAIN", "ASR_DEV"} or not selection:
        raise ValueError("Require a nonempty original-train selection")
    if any(set(row) != {"clip", "source_id", "turn"} for row in selection):
        raise ValueError("Selections contain only clip, source and turn")
    if len({row["clip"] for row in selection}) != len(selection):
        raise ValueError("Duplicate requested clip")

    def matching(root):
        return sorted({path.resolve() for path in Path(root).rglob("clips.jsonl")
                       if digest(path) == manifest_sha256})

    manifests = matching(inputs)
    if not manifests:
        archives = sorted({p.resolve() for p in Path(inputs).rglob("v22-asr-bundle.tar.gz")})
        if len(archives) != 1:
            raise ValueError("No pinned ASR manifest or unique original archive")
        unpack = Path(unpack)
        unpack.mkdir(parents=True, exist_ok=False)
        with tarfile.open(archives[0]) as archive:
            archive.extractall(unpack, filter="data")
        manifests = matching(unpack)
    for rejected, manifest in enumerate(manifests):
        data = manifest.parent.resolve()
        records = [json.loads(line) for line in manifest.read_text().splitlines()]
        by_clip = {row["clip"]: row for row in records}
        if len(by_clip) != len(records):
            raise ValueError("Pinned manifest has duplicate clip records")
        selected = []
        for requested in selection:
            row = by_clip.get(requested["clip"])
            if (row is None or row["split"] != split
                    or any(row[key] != value for key, value in requested.items())):
                raise ValueError("Requested clip differs from pinned source or split")
            selected.append(row)
        valid = True
        for row in selected:
            audio = (data / row["audio"]).resolve()
            if (not audio.is_relative_to(data) or not audio.is_file()
                    or digest(audio) != row["sha256"]):
                valid = False
                break
        if valid:
            return data, selected, {
                "manifest_sha256": manifest_sha256,
                "matching_manifests": len(manifests),
                "rejected_audio_roots": rejected,
                "verified_audio_clips": len(selected),
                "split": split,
            }
    raise ValueError("No complete ASR mount with the pinned selected audio")
