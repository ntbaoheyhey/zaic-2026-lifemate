"""Prepare runtime-only probe inputs; leave all gold text and audio in place."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from c_asr_common import read_jsonl
from c_asr_decode_probe import validate_inputs
from c_asr_fixes import sanitize_sample


def prepare(data_root, manifest, output):
    rows = read_jsonl(manifest)
    clips = [{k: r[k] for k in ["clip", "source_id", "turn"]} for r in rows]
    wanted = {r["source_id"] for r in clips}
    samples = [
        sanitize_sample(r)
        for r in read_jsonl(data_root / "train/train.jsonl")
        if r["id"] in wanted
    ]
    validate_inputs(clips, samples)
    output.mkdir(parents=True, exist_ok=False)
    for name, values in [("clips.jsonl", clips), ("samples.jsonl", samples)]:
        (output / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in values)
        )
    # This is the tool specification, never test samples, predictions or labels.
    for split in ["train", "public_test"]:
        name = f"{split}_tools_catalog.json"
        (output / name).write_bytes((data_root / split / name).read_bytes())
    receipt = {
        "clips": len(clips),
        "samples": len(samples),
        "audio_copied": False,
        "gold_included": False,
        "files": {
            p.name: {
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "bytes": p.stat().st_size,
            }
            for p in sorted(output.iterdir())
        },
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "files"}))
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.data_root, args.manifest, args.output)


if __name__ == "__main__":
    main()
