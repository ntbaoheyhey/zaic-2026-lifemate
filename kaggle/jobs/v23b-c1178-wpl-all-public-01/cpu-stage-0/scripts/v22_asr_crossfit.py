"""Verify two unseen-source transcript folds before handing all train clips to A."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from v22_asr_manifest import sha256, source_fold
from v22_asr_score import transcript_traces
from v22_asr_train import require_crossfit_base, select_records

from lifemate.asr import edit_distance, normalized_text
from lifemate.run_io import atomic_bytes, atomic_json


def source_digest(rows):
    return hashlib.sha256(
        "\n".join(sorted({r["source_id"] for r in rows})).encode()
    ).hexdigest()


def verify(rows, manifest_hash, folds, reference_cer):
    if not math.isfinite(reference_cer) or reference_cer <= 0:
        raise ValueError("Require the measured held-out CER")
    if set(folds) != {0, 1} or any(
        r["fold"] != source_fold(r["source_id"]) for r in rows
    ):
        raise ValueError("Require both original deterministic source folds")
    combined, identities = [], []
    for fold in (0, 1):
        identity, complete, transcripts = folds[fold]
        train, test = select_records(rows, "crossfit", fold)
        if (
            identity.get("mode") != "crossfit"
            or identity.get("fold") != fold
            or identity.get("manifest_sha256") != manifest_hash
            or identity.get("train_clips") != len(train)
            or identity.get("dev_clips") != len(test)
            or identity.get("train_sources_sha256") != source_digest(train)
            or identity.get("evaluation_sources_sha256") != source_digest(test)
            or type(identity.get("epochs")) is not int
            or identity["epochs"] < 1
            or complete.get("epochs") != identity["epochs"]
            or complete.get("smoke_passed") is not True
        ):
            raise ValueError(
                "Fold training, source isolation or completion receipt changed"
            )
        require_crossfit_base(
            "crossfit",
            identity["candidate"] in {"Q-X", "ASR2"},
            identity["initial_weights_sha256"],
        )
        transcript_traces(test, transcripts)
        identities.append(identity)
        combined.extend(transcripts)
    for key in (
        "candidate",
        "repo",
        "revision",
        "epochs",
        "learning_rate",
        "initial_weights_sha256",
    ):
        if identities[0][key] != identities[1][key]:
            raise ValueError("The two folds used different fixed recipes")
    by_clip = {r["clip"]: r for r in combined}
    errors, chars = 0, 0
    for row in rows:
        ref = normalized_text(row["text"])
        hyp = normalized_text(by_clip[row["clip"]]["text"])
        errors += edit_distance(ref, hyp)
        chars += len(ref)
    cer = errors / chars
    if cer < reference_cer / 2:
        raise ValueError(
            "Crossfit CER is below half of held-out CER: investigate leakage"
        )
    ordered = [
        {
            key: by_clip[r["clip"]][key]
            for key in ("clip", "source_id", "turn", "text", "fold")
        }
        for r in rows
    ]
    return ordered, {
        "status": "READY",
        "asr_name": identities[0]["candidate"],
        "epochs": identities[0]["epochs"],
        "cer": cer,
        "reference_dev_cer": reference_cer,
        "clips": len(rows),
        "sources": len({r["source_id"] for r in rows}),
        "empty": sum(not r["text"].strip() for r in ordered),
        "source_disjoint": True,
        "fixed_epoch_without_fold_selection": True,
    }


def collect(data, fold_directories, output, reference_cer):
    data, output = Path(data), Path(output)
    if output.exists() or output.with_suffix(".receipt.json").exists():
        raise ValueError("Never replace delivered crossfit transcripts")
    manifest = json.loads((data / "manifest.json").read_text())
    if sha256(data / "clips.jsonl") != manifest["clips_sha256"]:
        raise ValueError("Frozen train clips changed")
    rows = list(map(json.loads, (data / "clips.jsonl").read_text().splitlines()))
    if len(rows) != 5036 or len({r["source_id"] for r in rows}) != 1545:
        raise ValueError("Require all original train clips and sources")
    folds, pins = {}, {}
    for fold, folder in enumerate(map(Path, fold_directories)):
        identity = json.loads((folder / "identity.json").read_text())
        paths = [
            folder / "identity.json",
            folder / "complete.json",
            folder / f"epoch-{identity['epochs']:02d}-transcripts.jsonl",
        ]
        folds[fold] = (
            identity,
            json.loads(paths[1].read_text()),
            list(map(json.loads, paths[2].read_text().splitlines())),
        )
        pins[str(fold)] = {p.name: sha256(p) for p in paths}
    ordered, receipt = verify(rows, manifest["clips_sha256"], folds, reference_cer)
    atomic_bytes(
        output,
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered).encode(),
    )
    receipt.update(transcripts_sha256=sha256(output), fold_files_sha256=pins)
    atomic_json(output.with_suffix(".receipt.json"), receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--fold0", required=True, type=Path)
    parser.add_argument("--fold1", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reference-cer", required=True, type=float)
    args = parser.parse_args()
    print(
        json.dumps(
            collect(
                args.data, (args.fold0, args.fold1), args.output, args.reference_cer
            )
        )
    )


if __name__ == "__main__":
    main()
