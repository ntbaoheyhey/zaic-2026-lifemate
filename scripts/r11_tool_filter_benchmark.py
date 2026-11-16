"""R1 CPU fit/sweep on train-heldout, then frozen reporting on dev-A only."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp
from lifemate.tool_filter import (
    ToolSetPredictor,
    available_tools,
    feature_text,
    train_classifier,
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_ids(original, prepared, heldout, dev):
    train = set(original["partitions"]["train"])
    fit = set(prepared["partitions"]["train"]) - set(heldout["ids"])
    test = set(heldout["ids"])
    loss = set(prepared["partitions"]["train-heldout"])
    report = set(dev["partitions"]["dev-A"])
    if not fit | test | loss <= train or fit & (test | loss | report) or test & report:
        raise ValueError("Train/heldout/dev partition overlap or invalid membership")
    if len(test) != 150 or len(report) != 152:
        raise ValueError("Require frozen heldout150 and dev-A152")
    return sorted(fit), heldout["ids"], dev["partitions"]["dev-A"]


def metrics(predictions, gold, allowed, catalog_size):
    total = sum(len(g) for g in gold)
    nonempty = [(p, g) for p, g in zip(predictions, gold) if g]
    return {
        "samples": len(gold),
        "gold_tool_instances": total,
        "recall": sum(len(p & g) for p, g in zip(predictions, gold)) / max(total, 1),
        "macro_recall_nonempty": sum(len(p & g) / len(g) for p, g in nonempty)
        / max(len(nonempty), 1),
        "all_tools_covered_nonempty": sum(g <= p for p, g in nonempty)
        / max(len(nonempty), 1),
        "mean_size": sum(map(len, predictions)) / len(gold),
        "mean_catalog_fraction": sum(len(p) / catalog_size for p in predictions)
        / len(gold),
        "mean_available_fraction": sum(
            len(p) / max(len(a), 1) for p, a in zip(predictions, allowed)
        )
        / len(gold),
    }


def choose(sweep):
    qualified = [
        r
        for r in sweep
        if r["recall"] >= 0.95
        and r["macro_recall_nonempty"] >= 0.95
        and r["mean_catalog_fraction"] <= 1 / 3
    ]
    if not qualified:
        return None
    return min(
        qualified,
        key=lambda r: (r["mean_size"], -r["recall"], r["method"], r["k"], r["m"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    if out.exists() or out.is_absolute():
        raise ValueError("Use a fresh relative output directory")
    inputs = [
        Path(p)
        for p in [
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
            "outputs/dev-ab.json",
        ]
    ]
    original, prepared, heldout, dev = [json.loads(p.read_text()) for p in inputs]
    if any(
        m["dataset_sha256"] != digest(args.root / "train/train.jsonl")
        for m in [original, prepared, heldout, dev]
    ):
        raise ValueError("Dataset fingerprint mismatch")
    if (
        heldout["ids_sha256"]
        != hashlib.sha256("\n".join(heldout["ids"]).encode()).hexdigest()
    ):
        raise ValueError("Heldout ID fingerprint mismatch")
    fit_ids, held_ids, dev_ids = split_ids(original, prepared, heldout, dev)
    wanted = set(fit_ids + held_ids + dev_ids)
    rows = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in wanted
    }
    catalog = tools_from_catalog(args.root, "train")
    names = sorted(catalog)
    out.mkdir(parents=True)
    started = time.monotonic()

    def features(ids, transcripts=None):
        result = []
        for sid in ids:
            item = make_input(rows[sid], "train", transcripts)
            initial = json.loads(
                (args.root / "train/train_environment" / sid / "state.json").read_text()
            )
            result.append((feature_text(item, initial), available_tools(item, catalog)))
        return result

    training = features(fit_ids)
    labels = [{c["name"] for c in rows[sid]["label"]["tool_calls"]} for sid in fit_ids]
    vocab, idf, weights, bias, convergence = train_classifier(
        [t for t, _ in training], labels, names
    )
    examples = [
        {"id": sid, "text": training[i][0], "tools": sorted(labels[i])}
        for i, sid in enumerate(fit_ids)
    ]
    model = ToolSetPredictor(examples, catalog, (vocab, idf, weights, bias, names))
    atomic_json(
        out / "bank.json",
        {
            "examples": examples,
            "vocabulary": vocab,
            "names": names,
            "catalog_sha256": hashlib.sha256(
                json.dumps(catalog, sort_keys=True).encode()
            ).hexdigest(),
        },
    )
    np.savez_compressed(out / "classifier.npz", idf=idf, weights=weights, bias=bias)
    print(
        json.dumps(
            {
                "stage": "fit",
                "fit_samples": len(fit_ids),
                "features": len(vocab),
                "converged": sum(convergence),
                "classifiers": len(names),
                "elapsed_seconds": time.monotonic() - started,
            }
        ),
        flush=True,
    )
    held_features = features(held_ids)
    held_ranks = [
        model.ranks(t, a, sid) for sid, (t, a) in zip(held_ids, held_features)
    ]
    held_gold = [
        {c["name"] for c in rows[sid]["label"]["tool_calls"]} for sid in held_ids
    ]
    configurations = (
        [{"method": "knn", "k": k, "m": 1} for k in [1, 2, 3, 5, 8, 12, 16, 24, 32, 48]]
        + [
            {"method": "clf", "k": 1, "m": m}
            for m in [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48]
        ]
        + [
            {"method": "union", "k": k, "m": m}
            for k in [1, 2, 3, 5, 8, 12]
            for m in [1, 2, 3, 4, 6, 8, 12]
        ]
    )
    sweep = []
    for config in configurations:
        predictions = [
            model.select(r, a, **config) for r, (_, a) in zip(held_ranks, held_features)
        ]
        sweep.append(
            {
                **config,
                **metrics(
                    predictions, held_gold, [a for _, a in held_features], len(catalog)
                ),
            }
        )
    selections = {
        method: choose([r for r in sweep if r["method"] == method])
        for method in ["knn", "clf", "union"]
    }
    selected = choose(sweep)
    frozen = {
        "created_at": timestamp(),
        "selected": selected,
        "per_method": selections,
        "fit_samples": len(fit_ids),
        "heldout_samples": len(held_ids),
        "fit_ids_sha256": hashlib.sha256("\n".join(fit_ids).encode()).hexdigest(),
        "input_sha256": {str(p): digest(p) for p in inputs},
        "files_sha256": {
            p.name: digest(p) for p in [out / "bank.json", out / "classifier.npz"]
        },
        "rule": "micro and nonempty-macro recall >=0.95; mean set <=catalog/3; minimize size on train-heldout150 only",
        "read_expansion": "train joint count>=2 and P(read|selected tool)>=0.2; one hop",
        "classifier": "word unigram/bigram TF-IDF, C4 balanced logistic; fixed before dev-A; no fit on heldout",
    }
    atomic_json(out / "frozen.json", frozen)
    atomic_json(out / "heldout-sweep.json", sweep)
    print(
        json.dumps({"stage": "frozen", "selected": selected, "per_method": selections}),
        flush=True,
    )
    # Dev-A is opened only after the selection is durably frozen above.
    asr = {}
    asr_paths = sorted(Path("outputs/v10-d").glob("main-audio-part*-01.asr.json"))
    for path in asr_paths:
        values = json.loads(path.read_text())
        values = values.get("transcripts", values)
        for audio, text in values.items():
            if audio in asr and asr[audio] != text:
                raise ValueError("Conflicting control ASR transcripts")
            asr[audio] = text
    reports = {}
    for mode, transcripts in [("gold", None), ("asr", asr)]:
        dev_features = features(dev_ids, transcripts)
        ranks = [model.ranks(t, a, sid) for sid, (t, a) in zip(dev_ids, dev_features)]
        gold = [
            {c["name"] for c in rows[sid]["label"]["tool_calls"]} for sid in dev_ids
        ]
        reports[mode] = {}
        for method, selection in selections.items():
            if selection is None:
                continue
            config = {k: selection[k] for k in ["method", "k", "m"]}
            predictions = [
                model.select(r, a, **config) for r, (_, a) in zip(ranks, dev_features)
            ]
            reports[mode][method] = {
                **config,
                **metrics(
                    predictions, gold, [a for _, a in dev_features], len(catalog)
                ),
            }
            atomic_json(
                out / f"dev-a-{mode}-{method}.json",
                [
                    {
                        "id": sid,
                        "selected_tools": sorted(p),
                        "missing_gold_tools": sorted(g - p),
                    }
                    for sid, p, g in zip(dev_ids, predictions, gold)
                ],
            )
    report = {
        "run": out.name,
        "started_at": frozen["created_at"],
        "fit_samples": len(fit_ids),
        "heldout_samples": len(held_ids),
        "catalog_size": len(catalog),
        "features": len(vocab),
        "converged": sum(convergence),
        "heldout_selected": selected,
        "heldout_per_method": selections,
        "dev_a": reports,
        "asr_source_sha256": {str(p): digest(p) for p in asr_paths},
        "elapsed_seconds": time.monotonic() - started,
        "decision": "pass CPU gate; run paired Mac screen"
        if selected
        else "stop R1: no heldout configuration meets recall/size gate",
        "limits": "Tool-set recall is not agent score; no tuning on dev-A; global catalog and per-input available fraction both reported",
    }
    atomic_json(out / "report.json", report)
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
