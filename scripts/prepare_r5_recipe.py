"""Prepare matched train-only R5 subsets on CPU; never start model training.

Keep complete audited trajectories, balance source-level no-call exposure, and
compare real noisy ASR against gold repetitions of exactly the same sources.
Both inference prompt settings are rendered before P selects the V2 setting.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from build_trajectories import step_examples
from completion_dataset import RawCompletionDataset
from render_fewshot_training import digest, render_source, verify_paths

from lifemate.asr import normalized_text
from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json


def complete_groups(rows, call_counts, allowed, cap):
    """Drop the entire source/mode when any action or terminal is missing."""
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        if row["id"] in seen:
            raise ValueError("Duplicate training pair")
        seen.add(row["id"])
        if row["source_id"] in allowed:
            if row["input_mode"] not in {"gold", "asr"}:
                raise ValueError("Unexpected input mode")
            groups[row["source_id"], row["input_mode"]].append(row)
    complete = {}
    for (sid, mode), pairs in groups.items():
        pairs = sorted(pairs, key=lambda row: row["step"])
        if [r["step"] for r in pairs] != list(range(call_counts[sid] + 1)):
            continue
        if any(r["terminal"] != (r["step"] == call_counts[sid]) for r in pairs):
            raise ValueError("Terminal flag disagrees with source-level call count")
        if max(r["total_tokens"] for r in pairs) <= cap:
            complete[sid, mode] = pairs
    return complete


def ranked(ids, seed):
    return sorted(
        ids, key=lambda sid: hashlib.sha256(f"{seed}:{sid}".encode()).digest()
    )


def select_sources(groups, call_counts, noisy, count=128, seed=20261104):
    """Same source mix for gold and ASR, with no replacement or terminal weighting."""
    fraction = sum(n == 0 for n in call_counts.values()) / len(call_counts)
    gold = {sid for sid, mode in groups if mode == "gold"}
    asr = {sid for sid, mode in groups if mode == "asr"} & gold & noisy
    calls = ranked({sid for sid in asr if call_counts[sid]}, seed)
    if not calls or not 0 < fraction < 1:
        raise ValueError("Need noisy call examples and both source classes")
    no_calls = ranked({sid for sid in asr if not call_counts[sid]}, seed)
    n_empty = round(len(calls) * fraction / (1 - fraction))
    if len(no_calls) < n_empty:
        raise ValueError("Insufficient noisy no-call sources for the train ratio")
    selected_asr = set(calls + no_calls[:n_empty])
    selected_gold = set(selected_asr)
    for empty, wanted in [
        (True, round(count * fraction)),
        (False, count - round(count * fraction)),
    ]:
        have = sum((call_counts[sid] == 0) == empty for sid in selected_gold)
        choices = ranked(
            {sid for sid in gold - selected_gold if (call_counts[sid] == 0) == empty},
            seed,
        )
        if have > wanted or len(choices) < wanted - have:
            raise ValueError("Requested subset cannot retain all matched ASR sources")
        selected_gold.update(choices[: wanted - have])
    return sorted(selected_gold), sorted(selected_asr), fraction


def source_stats(ids, call_counts):
    return {
        "sources": len(ids),
        "no_call_sources": sum(call_counts[sid] == 0 for sid in ids),
        "pairs": sum(call_counts[sid] + 1 for sid in ids),
    }


def prepare(args):
    if (
        args.output.is_absolute()
        or args.output.exists()
        or not args.output.resolve().is_relative_to(Path("outputs").resolve())
    ):
        raise ValueError("Use a fresh relative outputs directory")
    base = Path("outputs/p4-g3-bundle-01")
    e5 = Path("outputs/e5-training-bundle-v4-01")
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    transcript_path = Path("outputs/p4-train-asr-01/checkpoint.json")
    original_path = Path("outputs/splits.json")
    prepared_path = Path("outputs/p4-training-partition-01/manifest.json")
    heldout_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    original, prepared, heldout = [
        json.loads(p.read_text()) for p in (original_path, prepared_path, heldout_path)
    ]
    old_report = json.loads((e5 / "report.json").read_text())
    base_report = json.loads((base / "report.json").read_text())
    verify_paths(old_report["files_sha256"])
    verify_paths(base_report["files_sha256"])
    inputs = old_report["input_sha256"]
    verify_paths(
        {
            str(p): inputs[str(p)]
            for p in (replay_path, transcript_path, original_path, prepared_path)
        }
    )
    if (
        digest(args.root / "train/train.jsonl") != original["dataset_sha256"]
        or heldout["dataset_sha256"] != original["dataset_sha256"]
    ):
        raise ValueError("Dataset differs from the pinned original train")
    if prepared["dataset_sha256"] != original["dataset_sha256"] or prepared[
        "provenance"
    ]["original_manifest_sha256"] != digest(original_path):
        raise ValueError("Training partition provenance changed")
    train, validation = map(
        set, (prepared["partitions"]["train"], prepared["partitions"]["train-heldout"])
    )
    held = set(heldout["ids"])
    if (
        train & validation
        or not (train | validation) <= set(original["partitions"]["train"])
        or len(held) != len(heldout["ids"])
        or not held <= set(original["partitions"]["train"])
        or hashlib.sha256("\n".join(heldout["ids"]).encode()).hexdigest()
        != heldout["ids_sha256"]
    ):
        raise ValueError("Invalid train/heldout partition or heldout fingerprint")
    allowed = train - held
    raw = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in allowed
    }
    if set(raw) != allowed:
        raise ValueError("Missing original-train sources")
    counts = {sid: len(row["label"]["tool_calls"]) for sid, row in raw.items()}
    groups = complete_groups(
        read_jsonl(e5 / "train-ready.jsonl"), counts, allowed, args.cap
    )
    checkpoint = json.loads(transcript_path.read_text())
    if checkpoint["status"] != "complete":
        raise ValueError("ASR cache incomplete")
    transcripts = {r["audio"]: r["text"] for r in checkpoint["records"]}
    noisy = set()
    for sid, row in raw.items():
        turns = [t for t in row.get("history", []) if t["role"] == "user"] + [row]
        if any(
            normalized_text(t["audio_text"]) != normalized_text(transcripts[t["audio"]])
            for t in turns
        ):
            noisy.add(sid)
    gold_ids, asr_ids, ratio = select_sources(groups, counts, noisy, args.sources)
    prior = {
        (r["source_id"], r["input_mode"], r["step"]): r
        for r in read_jsonl(base / "train-ready.jsonl")
    }
    trajectories = {r["id"]: r for r in read_jsonl(replay_path)}
    bank = FewShotBank("outputs/e5-fewshot-bank-v4-02", original_path)
    if bank.pin != old_report["bank"] or held & {r["id"] for r in bank.examples}:
        raise ValueError("Few-shot bank changed or overlaps agent heldout")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(args.root, "train")
    rendered = {setting: {} for setting in ("e5", "fewshot0")}
    parity = 0
    for mode, ids in [("gold", gold_ids), ("asr", asr_ids)]:
        for sid in ids:
            trajectory = copy.deepcopy(trajectories[sid])
            if (
                trajectory["item"] != make_input(raw[sid], "train")
                or [s["action"] for s in trajectory["steps"]]
                != raw[sid]["label"]["tool_calls"]
            ):
                raise ValueError("Audited replay input/targets changed")
            if mode == "asr":
                trajectory["item"] = make_input(raw[sid], "train", transcripts)
            wanted = {i: prior[sid, mode, i] for i in range(counts[sid] + 1)}
            native = list(step_examples(trajectory, catalog, "native", tokenizer))
            if mode == "asr":
                native = [
                    {**r, "id": r["id"] + ":asr", "input_mode": "asr"} for r in native
                ]
            if native != list(wanted.values()):
                raise ValueError(
                    "Current fewshot0 prompt differs from causal reconstruction"
                )
            with_e5 = [
                r
                for r, _ in render_source(
                    trajectory, catalog, tokenizer, bank, mode, wanted
                )
            ]
            if with_e5 != groups[sid, mode]:
                raise ValueError(
                    "Current E5 inference rendering differs from cached pairs"
                )
            for setting, rows in [("e5", with_e5), ("fewshot0", native)]:
                dataset = RawCompletionDataset(rows, tokenizer, allowed, args.cap)
                if dataset.dropped_long:
                    raise ValueError("Never truncate/drop a partial trajectory")
                for row in rows:
                    dataset.process(row)
                rendered[setting][sid, mode] = rows
            parity += len(native)
    args.output.mkdir(parents=True)
    files, variants = {}, {}
    for setting, mapping in rendered.items():
        common = [r for sid in gold_ids for r in mapping[sid, "gold"]]
        control = common + [
            {**r, "id": r["id"] + ":matched-gold-repeat"}
            for sid in asr_ids
            for r in mapping[sid, "gold"]
        ]
        noisy_rows = common + [r for sid in asr_ids for r in mapping[sid, "asr"]]
        if len(control) != len(noisy_rows) or any(
            a["completion"] != b["completion"]
            for a, b in zip(control, noisy_rows, strict=True)
        ):
            raise ValueError("Control/treatment targets or exposure counts differ")
        for label, rows in [("control", control), ("asr-errors", noisy_rows)]:
            path = args.output / f"{setting}-{label}-ready.jsonl"
            path.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            )
            files[str(path)] = digest(path)
            variants[f"{setting}-{label}"] = {
                "pairs": len(rows),
                "tokens": sum(r["total_tokens"] for r in rows),
                "max_tokens": max(r["total_tokens"] for r in rows),
            }
    selection = {"gold_ids": gold_ids, "matched_asr_ids": asr_ids, "seed": 20261104}
    atomic_json(args.output / "selection.json", selection)
    files[str(args.output / "selection.json")] = digest(args.output / "selection.json")
    report = {
        "kind": "R5 CPU recipe only; no training, no model quality claim",
        "passed": True,
        "reference": source_stats(sorted(allowed), counts),
        "reference_no_call_fraction": ratio,
        "gold": source_stats(gold_ids, counts),
        "matched_noisy_asr": source_stats(asr_ids, counts),
        "max_seq_length": args.cap,
        "prompt_parity_pairs_per_setting": parity,
        "variants": variants,
        "files_sha256": files,
        "input_sha256": {
            str(p): digest(p)
            for p in [
                original_path,
                prepared_path,
                heldout_path,
                replay_path,
                transcript_path,
                e5 / "report.json",
                base / "report.json",
                Path("scripts/prepare_r5_recipe.py"),
                Path("scripts/render_fewshot_training.py"),
                Path("scripts/build_trajectories.py"),
                Path("src/lifemate/native_agent.py"),
                Path("src/lifemate/fewshot.py"),
                args.model / "tokenizer_config.json",
                args.model / "tokenizer.json",
            ]
        },
        "bank": bank.pin,
        "heldout_unchanged_sha256": digest(e5 / "train-heldout-ready.jsonl"),
        "heldout_agent_overlap": len(set(gold_ids) & held),
        "heldout_loss_overlap": len(set(gold_ids) & validation),
        "training_started": False,
        "launch_gates": [
            "P V2 result received; stop LLM branch if P rejected two consecutive models",
            "Mac mkdir lock acquired, no other model process, disk >=120 GiB",
            "One <=1h paired MLX screen, same base/seed/optimizer steps; no train full authorization",
            "Choose checkpoint only on fixed train-heldout; report agent score/F1/empty on frozen heldout150",
            "Reconfirm hashes, runtime adapter compatibility, parameter budget and time estimate before starting",
        ],
        "design": "Within each prompt setting, control repeats gold and treatment substitutes audited real noisy ASR for the same selected sources, preserving every target and trajectory. Source-level no-call ratio is rounded to the nearest sample; terminal turns are not no-call samples. No slot-filter relaxation or ASR-mix4 duplication.",
    }
    atomic_json(args.output / "report.json", report)
    return {
        k: report[k]
        for k in (
            "passed",
            "reference",
            "gold",
            "matched_noisy_asr",
            "prompt_parity_pairs_per_setting",
            "variants",
            "training_started",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--model", type=Path, default=Path("models/qwen3.5-4b-4bit"))
    parser.add_argument("--sources", type=int, default=128)
    parser.add_argument("--cap", type=int, default=8072)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(prepare(parser.parse_args()), ensure_ascii=False))
