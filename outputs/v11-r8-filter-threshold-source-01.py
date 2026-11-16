"""Exploratory train-heldout-only threshold-set audit; never edit the R1 bank."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import expit

from r11_rationalize import digest
from r11_tool_filter_benchmark import metrics

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp
from lifemate.tool_filter import ToolSetPredictor, available_tools, feature_text, matrix


def threshold_set(scores, names, allowed, reads, threshold):
    chosen = {
        name
        for name, score in zip(names, scores)
        if score >= threshold and name in allowed
    }
    chosen.update({"sys.ask_missing_info"} & allowed)
    for name in list(chosen):
        chosen.update(reads.get(name, set()))
    return chosen & allowed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Use a fresh relative output")
    held_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    bank_path = Path("outputs/v11-r1-tool-filter-cpu-01")
    held = json.loads(held_path.read_text())
    if digest(args.root / "train/train.jsonl") != held["dataset_sha256"]:
        raise ValueError("Dataset fingerprint changed")
    ids = sorted(
        held["ids"], key=lambda sid: hashlib.sha256(f"R11-CRC:{sid}".encode()).digest()
    )
    catalog = tools_from_catalog(args.root, "train")
    predictor = ToolSetPredictor.load(bank_path, catalog)
    if len(ids) != 150 or set(ids) & {r["id"] for r in predictor.examples}:
        raise ValueError("Expected150 independent heldout sources")
    rows = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in ids
    }
    vocab, idf, weights, bias, names = predictor.classifier
    text, gold, allowed = [], [], []
    for sid in ids:
        row = rows[sid]
        item = make_input(row, "train")
        initial = json.loads(
            (args.root / "train/train_environment" / sid / "state.json").read_text()
        )
        text.append(feature_text(item, initial))
        allowed.append(available_tools(item, catalog))
        gold.append({c["name"] for c in row["label"]["tool_calls"]})
    scores = expit(matrix(text, vocab, idf) @ weights.T + bias)
    control = [
        predictor.select(
            ([], [names[j] for j in np.argsort(-score) if names[j] in a]),
            a,
            "clf",
            m=24,
        )
        for score, a in zip(scores, allowed)
    ]
    sweep = []
    for threshold in np.linspace(0, 1, 201):
        selected = [
            threshold_set(s, names, a, predictor.reads, threshold)
            for s, a in zip(scores[:75], allowed[:75])
        ]
        losses = [1 - len(p & g) / len(g) for p, g in zip(selected, gold[:75]) if g]
        sweep.append(
            {
                "threshold": float(threshold),
                "corrected_macro_risk": (sum(losses) + 1) / (len(losses) + 1),
                **metrics(selected, gold[:75], allowed[:75], len(catalog)),
            }
        )
    candidates = [r for r in sweep if r["corrected_macro_risk"] <= 0.05]
    if not candidates:
        raise ValueError(
            "Even the full set failed calibration; audit catalog membership"
        )
    chosen = max(candidates, key=lambda r: r["threshold"])
    threshold = chosen["threshold"]
    selected = [
        threshold_set(s, names, a, predictor.reads, threshold)
        for s, a in zip(scores[75:], allowed[75:])
    ]
    audit = metrics(selected, gold[75:], allowed[75:], len(catalog))
    baseline = metrics(control[75:], gold[75:], allowed[75:], len(catalog))
    result = {
        "created_at": timestamp(),
        "calibration_ids": ids[:75],
        "audit_ids": ids[75:],
        "calibration": chosen,
        "audit": audit,
        "top24_control_audit": baseline,
        "gate_pass": audit["recall"] >= 0.95
        and audit["macro_recall_nonempty"] >= 0.95
        and audit["mean_available_fraction"] <= 1 / 3
        and audit["mean_size"] < baseline["mean_size"],
        "scope": "Exploratory CPU audit75 after calibration75; selection-biased heldout, no formal coverage or agent quality guarantee; no dev-A or R1 config change.",
        "input_sha256": {
            str(p): digest(p)
            for p in [
                held_path,
                bank_path / "frozen.json",
                Path(__file__).relative_to(Path.cwd()),
            ]
        },
    }
    args.output.mkdir(parents=True)
    atomic_json(args.output / "report.json", result)
    atomic_json(args.output / "calibration-sweep.json", sweep)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("calibration", "audit", "top24_control_audit", "gate_pass")
            }
        )
    )


if __name__ == "__main__":
    main()
