"""CPU renderer for verified R3/R4 trajectories, with source-family exclusion.

Keep complete action/finish sequences. Balance no-call trajectories against the
original training-source prevalence; never select using dev or agent scores.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from build_trajectories import step_examples
from completion_dataset import RawCompletionDataset
from render_fewshot_training import render_source, verify_paths

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json, timestamp


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def balanced(rows, fraction, limit=None):
    if not 0 < fraction < 1:
        raise ValueError("Need both action and no-call source classes")
    groups = {
        empty: sorted(
            [r for r in rows if (not r["steps"]) == empty],
            key=lambda r: hashlib.sha256(f"R11mix:{r['id']}".encode()).digest(),
        )
        for empty in (True, False)
    }
    n = min(len(rows), len(rows) if limit is None else limit)
    while n > 0:
        empty = round(n * fraction)
        action = n - empty
        if 0 < empty <= len(groups[True]) and 0 < action <= len(groups[False]):
            return groups[True][:empty] + groups[False][:action]
        n -= 1
    raise ValueError(
        "Cannot preserve training empty prevalence with these trajectories"
    )


def render(trajectory, catalog, tokenizer, bank):
    # The augmented id must not evade self-demonstration exclusion.
    original_id = trajectory["source_id"]
    canonical = copy.deepcopy(trajectory)
    canonical["id"] = original_id
    if set(canonical["item"]) != {"context", "history", "request"}:
        raise ValueError("Unstripped trajectory has unexpected model-visible fields")
    prior = {
        r["step"]: r for r in step_examples(canonical, catalog, "native", tokenizer)
    }
    mode = trajectory.get("input_mode", "gold")
    if mode not in {"gold", "asr"}:
        raise ValueError("Only gold or real train ASR inputs are supported")
    if mode == "asr":
        prior = {
            step: {**row, "id": row["id"] + ":asr", "input_mode": "asr"}
            for step, row in prior.items()
        }
    result = []
    for row, selection in render_source(
        canonical, catalog, tokenizer, bank, mode, prior
    ):
        if original_id in selection["source_ids"]:
            raise ValueError("Source family leaked into its own demonstration")
        result.append(
            {
                **row,
                "id": f"{trajectory['id']}:{row['step']}",
                "source_id": original_id,
                "trajectory_id": trajectory["id"],
                "demonstration_sources": selection["source_ids"],
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--trajectories", type=Path, required=True)
    parser.add_argument("--source-report", type=Path, required=True)
    parser.add_argument("--model", default="models/v10-d-main-4bit")
    parser.add_argument("--bank", default="outputs/e5-fewshot-bank-v4-02")
    parser.add_argument("--retrieval", choices=["e5", "bm25"], default="e5")
    parser.add_argument("--cap", type=int, default=8072)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Choose a fresh relative output")
    paths = [
        Path("outputs/splits.json"),
        Path("outputs/p4-training-partition-01/manifest.json"),
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json"),
    ]
    original, prepared, heldout = [json.loads(p.read_text()) for p in paths]
    allowed = set(prepared["partitions"]["train"]) - set(heldout["ids"])
    excluded = set(prepared["partitions"]["train-heldout"]) | set(heldout["ids"])
    if (
        allowed & excluded
        or not allowed <= set(original["partitions"]["train"])
        or digest(args.root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Only frozen train sources may be rendered")
    source = json.loads(args.source_report.read_text())
    if source.get("files_sha256", {}).get(str(args.trajectories)) != digest(
        args.trajectories
    ):
        raise ValueError("Missing or changed verified trajectory fingerprint")
    verify_paths(source["files_sha256"])
    raw = [r for r in read_jsonl(args.root / "train/train.jsonl") if r["id"] in allowed]
    fraction = sum(not r["label"]["tool_calls"] for r in raw) / len(raw)
    trajectories = read_jsonl(args.trajectories)
    if any(r["source_id"] not in allowed for r in trajectories):
        raise ValueError("Augmented source overlaps heldout or non-train")
    selected = balanced(trajectories, fraction, args.limit)
    bank_type = FewShotBank
    if args.retrieval == "bm25":
        from l10_dynamic_fewshot import DynamicBank

        bank_type = DynamicBank
    bank = bank_type(args.bank)
    if excluded & {r["id"] for r in bank.examples}:
        raise ValueError("Few-shot bank includes heldout")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(args.root, "train")
    rendered, kept, too_long = {}, [], []
    for i, trajectory in enumerate(selected):
        pairs = render(trajectory, catalog, tokenizer, bank)
        if max(p["total_tokens"] for p in pairs) > args.cap:
            too_long.append(trajectory["id"])
            continue
        dataset = RawCompletionDataset(pairs, tokenizer, allowed, args.cap)
        for pair in pairs:
            dataset.process(pair)
        rendered[trajectory["id"]] = pairs
        kept.append(trajectory)
        if i % 100 == 0:
            print(f"render {i + 1}/{len(selected)}", flush=True)
    final = balanced(kept, fraction)
    pairs = [pair for row in final for pair in rendered[row["id"]]]
    args.output.mkdir(parents=True)
    out = args.output / "train-ready.jsonl"
    with out.open("x") as handle:
        for pair in pairs:
            handle.write(json.dumps(pair, ensure_ascii=False) + "\n")
    report = {
        "created_at": timestamp(),
        "retrieval": args.retrieval,
        "bank": bank.pin,
        "max_seq_length": args.cap,
        "training_empty_source_fraction": fraction,
        "input_trajectories": len(trajectories),
        "selected_before_cap": len(selected),
        "overlong_whole_trajectories": too_long,
        "trajectories": len(final),
        "no_call_trajectories": sum(not r["steps"] for r in final),
        "pairs": len(pairs),
        "terminal_pairs": sum(r["terminal"] for r in pairs),
        "source_ids": sorted({r["source_id"] for r in pairs}),
        "selected_ids": [r["id"] for r in final],
        "input_sha256": {
            str(p): digest(p)
            for p in [
                *paths,
                args.trajectories,
                args.source_report,
                Path("scripts/r11_render_training.py"),
            ]
        },
        "files_sha256": {str(out): digest(out)},
        "validation": "Every prompt/target reproduced by inference renderer; exact prefix and completion mask; no partial trajectories; no source-family demonstration; no model weights loaded",
        "training_started": False,
    }
    atomic_json(args.output / "report.json", report)
    print(
        json.dumps(
            {k: report[k] for k in ("trajectories", "no_call_trajectories", "pairs")}
        )
    )


if __name__ == "__main__":
    main()
