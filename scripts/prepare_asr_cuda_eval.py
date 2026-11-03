"""Prepare audio-only ASR evaluation inputs from frozen source partitions."""

import argparse
import json
import os
import shutil
from pathlib import Path

from asr_cuda_eval import audio_requests, digest, verified_requests
from asr_slot_audit import check_selection
from train_asr_lora_cuda import verified_data

from lifemate.asr import audio_path
from lifemate.data import select_rows
from lifemate.run_io import atomic_json


def prepare(root, training_data, partition, output):
    root, training_data, output = map(Path, (root, training_data, output))
    if output.exists() or output.is_absolute():
        raise ValueError("Use a fresh relative evaluation directory")
    original = Path("outputs/splits.json")
    original_manifest = json.loads(original.read_text())
    _, training_manifest = verified_data(training_data)
    if training_manifest["original_manifest_sha256"] != digest(
        original
    ) or training_manifest["dataset_sha256"] != digest(root / "train/train.jsonl"):
        raise ValueError("Training provenance differs from the original dataset")
    if partition == "train-heldout":
        source_ids = json.loads((training_data / "source-partitions.json").read_text())[
            "train-heldout"
        ]
        rows = {r["id"]: r for r in select_rows(root, "train", original, "train")}
        selected = [rows[sid] for sid in source_ids]
    elif partition == "dev-A":
        selection = Path("outputs/dev-ab.json")
        check_selection(json.loads(selection.read_text()), original_manifest, "dev-A")
        selected = select_rows(root, "train", selection, "dev-A")
        if len(selected) != 152:
            raise ValueError("CUDA dev-A requires the complete 152 source IDs")
    else:
        raise ValueError("Validation and dev-B are not available to ASR evaluation")
    requests = audio_requests(selected)
    paths = {
        ref: audio_path(root, "train", ref)
        for request in requests
        for ref in request["audio"]
    }
    if partition == "train-heldout":
        heldout = [
            json.loads(line)
            for line in (training_data / "train-heldout.jsonl").read_text().splitlines()
        ]
        expected = {Path(row["audio"]).stem for row in heldout}
        if {digest(path) for path in paths.values()} != expected:
            raise ValueError(
                "Heldout source audio differs from the frozen training split"
            )
    output.mkdir(parents=True)
    for ref, source in paths.items():
        target = output / ref
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    atomic_json(output / "requests.json", requests)
    manifest = {
        "kind": "cuda-asr-eval-v1",
        "partition": partition,
        "ids": [r["id"] for r in requests],
        "original_manifest_sha256": digest(original),
        "dataset_sha256": training_manifest["dataset_sha256"],
        "training_manifest_sha256": digest(training_data / "manifest.json"),
        "files_sha256": {
            str(p.relative_to(output)): digest(p)
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    }
    atomic_json(output / "manifest.json", manifest)
    verified_requests(output)
    return {"partition": partition, "sources": len(requests), "audio": len(paths)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=os.getenv("LIFEMATE_DATA_ROOT"))
    parser.add_argument("--training-data", required=True)
    parser.add_argument(
        "--partition", choices=("train-heldout", "dev-A"), required=True
    )
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if not args.root:
        parser.error("Set LIFEMATE_DATA_ROOT or --root")
    print(
        json.dumps(prepare(args.root, args.training_data, args.partition, args.output))
    )
