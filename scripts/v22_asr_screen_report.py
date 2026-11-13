"""Score collected ASR epochs locally without downloading or selecting new weights."""

import argparse
import json
from pathlib import Path

from v22_asr_pair import screened_checkpoint
from v22_asr_score import choose, score
from v22_asr_train import RECIPES

from lifemate.run_io import atomic_json


def measure_collection(root, data, directory):
    directory = Path(directory)
    receipt = json.loads((directory / "collection.json").read_text())
    if receipt["remote_status"] not in {"COMPLETE", "ERROR"}:
        raise ValueError("Only score immutable terminal notebook outputs")
    if receipt["model_weights_downloaded"] is not False:
        raise ValueError("ASR screen weights must remain on Kaggle")
    rows, retained = [], []
    for folder in sorted((directory / "asr-screen").glob("*")):
        if not folder.is_dir():
            continue
        if folder.name not in RECIPES or folder.name == "ASR2":
            raise ValueError("Unexpected screen candidate")
        epochs = {}
        for transcript in sorted(folder.glob("epoch-*-transcripts.jsonl")):
            epoch = int(transcript.name.split("-")[1])
            if epoch < 1 or epoch in epochs:
                raise ValueError("Duplicate or invalid completed epoch")
            audit = transcript.with_name(f"epoch-{epoch:02d}-audit.json")
            measured = score(root, data, transcript, folder.name, epoch, receipt["job"])
            if audit.exists():
                if json.loads(audit.read_text()) != measured:
                    raise ValueError("A previously collected epoch changed")
            else:
                atomic_json(audit, measured)
            compact = {k: v for k, v in measured.items() if k != "measurements"}
            epochs[epoch] = compact
            rows.append(compact)
        best_path = folder / "best.json"
        if not best_path.exists():
            if epochs:
                raise ValueError("Completed epochs lack their retained checkpoint")
            continue
        best = json.loads(best_path.read_text())
        if best["epoch"] not in epochs:
            raise ValueError("Retained checkpoint has no complete transcript audit")
        measured = epochs[best["epoch"]]
        # A failed notebook can still contain a complete, valid earlier epoch.
        screened_checkpoint(best, measured)
        retained.append({**measured, "best_receipt": str(best_path)})
    return rows, retained


def report(rows, retained):
    keys = [(r["job"], r["model"], r["epoch"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("The same collected epoch was supplied twice")
    selected = choose(retained)
    second = None
    if selected:
        second = choose(
            [
                r
                for r in retained
                if r["model"] != selected["model"]
                and r["cer"] <= selected["cer"] + 0.01 + 1e-12
            ]
        )
    lines = [
        "# ASR screen",
        "",
        (
            "Collected epochs are scored locally on all 534 held-out clips. "
            "Only checkpoints retained by the training job can enter B3. "
            "This report does not mark B2 complete or promote an ASR."
        ),
        "",
        (
            "| Candidate | Epoch | CER | Names lost / 26 | Numbers lost / 17 | "
            "T4 s/clip | T4 s/sample | Screen | Job |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for r in sorted(rows, key=lambda r: (r["model"], r["job"], r["epoch"])):
        lines.append(
            f"| {r['model']} | {r['epoch']} | {r['cer']:.4%} | "
            f"{r['name_slots_lost']} | {r['number_slots_lost']} | "
            f"{r['decode_seconds_per_clip']:.4f} | "
            f"{r['decode_seconds_per_sample']:.4f} | "
            f"{'PASS' if r['passes_screen'] else 'FAIL'} | {r['job']} |"
        )
    lines.extend(
        [
            "",
            "Retained passing checkpoint: "
            + (
                f"{selected['model']} epoch {selected['epoch']} ({selected['cer']:.4%} CER)."
                if selected
                else "none in the supplied collections."
            ),
        ]
    )
    if second:
        lines.append(
            f"Second candidate within 1.0 CER point: {second['model']} "
            f"epoch {second['epoch']} ({second['cer']:.4%} CER)."
        )
    return "\n".join(lines) + "\n", {"selected": selected, "second": second}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "data", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--collection", type=Path, action="append", required=True)
    args = parser.parse_args()
    rows, retained = [], []
    for collection in args.collection:
        epochs, checkpoints = measure_collection(args.root, args.data, collection)
        rows.extend(epochs)
        retained.extend(checkpoints)
    markdown, selection = report(rows, retained)
    args.output.write_text(markdown)
    atomic_json(
        args.output.with_suffix(".json"),
        {"epochs": rows, "retained": retained, **selection},
    )
    print(json.dumps({"epochs": len(rows), **selection}))


if __name__ == "__main__":
    main()
