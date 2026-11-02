"""CPU-only train ASR augmentation from audited, immutable gold replays.

No model or ToolEnv is created. Only whitelisted user speech is replaced; actual
observations and targets remain from the audited original-train replay. Final
G3 still needs a combined gold/ASR export audit and the selected G1 renderer.
"""

from __future__ import annotations

import argparse
import copy
import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

from asr_slot_audit import audit_sample
from build_trajectories import distribution, step_examples, verify_selection
from diagnose_runs import gold_category
from transcribe_training import (
    digest,
    model_fingerprints,
    training_selection,
    validate_records,
)

from lifemate.asr import audio_path
from lifemate.data import make_input, read_jsonl, select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def augment(trajectory, row, catalog, transcripts):
    if trajectory["id"] != row["id"] or trajectory["item"] != make_input(row, "train"):
        raise ValueError("Replay differs from whitelisted original gold input")
    actions = [step["action"] for step in trajectory["steps"]]
    if actions != row["label"]["tool_calls"]:
        raise ValueError("Replay targets differ from original train labels")
    detail = audit_sample(row, catalog, transcripts)
    if not detail["eligible"]:
        return None, detail
    variant = copy.deepcopy(trajectory)
    variant["item"] = make_input(row, "train", transcripts)
    return variant, detail


def verified_transcripts(checkpoint, root, manifest, original):
    references, samples = training_selection(root, manifest, original)
    state = json.loads(checkpoint.read_text())
    provenance = state["provenance"]
    if (
        state["status"] != "complete"
        or provenance["samples"] != samples
        or provenance["manifest_sha256"] != digest(manifest)
        or provenance["original_manifest_sha256"] != digest(original)
        or provenance["dataset_sha256"] != digest(root / "train/train.jsonl")
        or len(state["records"]) != len(references)
    ):
        raise ValueError("ASR checkpoint is incomplete or has different provenance")
    validate_records(state["records"], references)
    if set(provenance["audio_sha256"]) != set(references) or any(
        digest(audio_path(root, "train", ref)) != provenance["audio_sha256"][ref]
        for ref in references
    ):
        raise ValueError("Training audio changed after ASR")
    allowed = json.loads(Path("configs/models.json").read_text())["qwen3-asr"]
    if any(provenance["model"].get(k) != allowed[k] for k in ("repo_id", "revision")):
        raise ValueError("ASR checkpoint is not the allowlisted model")
    if provenance.get("model_sha256") != model_fingerprints(provenance["model_path"]):
        raise ValueError("ASR model files changed or lack byte-level provenance")
    return {r["audio"]: r["text"] for r in state["records"]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    p.add_argument("--replay", required=True, type=Path)
    p.add_argument("--replay-audit", required=True, type=Path)
    p.add_argument("--asr-checkpoint", required=True, type=Path)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--controller", choices=["baseline", "native"], required=True)
    p.add_argument("--compact-tool-spec", action="store_true")
    p.add_argument("--output-dir", required=True, type=Path)
    args = p.parse_args()
    if args.output_dir.exists() or not args.output_dir.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Use a fresh gitignored outputs/ directory")
    if args.compact_tool_spec and args.controller != "native":
        p.error("Compact tool spec is native-only")
    audit = json.loads(args.replay_audit.read_text())
    files = audit["provenance"]["files_sha256"]
    if not audit["passed"] or files.get(str(args.replay)) != digest(args.replay):
        raise ValueError("Replay lacks a matching successful causal export audit")
    if files.get(str(args.manifest)) != digest(args.manifest):
        raise ValueError("Replay audit used a different training partition")
    transcripts = verified_transcripts(
        args.asr_checkpoint, args.root, args.manifest, args.original_manifest
    )
    prepared = json.loads(args.manifest.read_text())
    rows = select_rows(args.root, "train", args.manifest, "train") + select_rows(
        args.root, "train", args.manifest, "train-heldout"
    )
    verify_selection(prepared, json.loads(args.original_manifest.read_text()), rows)
    trajectories = read_jsonl(args.replay)
    if [t["id"] for t in trajectories] != [r["id"] for r in rows]:
        raise ValueError("Replay selection/order differs from prepared training")
    catalog = tools_from_catalog(args.root, "train")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        str(args.model), local_files_only=True, trust_remote_code=False
    )
    partition_of = {
        sid: part for part, ids in prepared["partitions"].items() for sid in ids
    }
    args.output_dir.mkdir(parents=True, exist_ok=False)
    counts, groups, lengths = Counter(), defaultdict(Counter), defaultdict(list)
    with ExitStack() as stack:
        outputs = {
            part: stack.enter_context((args.output_dir / f"{part}.jsonl").open("x"))
            for part in prepared["partitions"]
        }
        details = stack.enter_context(
            (args.output_dir / "filter-details.jsonl").open("x")
        )
        for row, trajectory in zip(rows, trajectories, strict=True):
            variant, detail = augment(trajectory, row, catalog, transcripts)
            part = partition_of[row["id"]]
            category = gold_category(row["label"]["tool_calls"], catalog)
            decision = "kept" if variant is not None else "dropped"
            counts[f"{part}_{decision}"] += 1
            groups[f"{part}:{category}"][decision] += 1
            counts["asr_lost_slots"] += sum(s["lost_by_asr"] for s in detail["slots"])
            counts["gold_absent_slots"] += sum(
                not s["in_gold"] for s in detail["slots"]
            )
            details.write(json.dumps(detail, ensure_ascii=False) + "\n")
            if variant is None:
                continue
            for example in step_examples(
                variant,
                catalog,
                args.controller,
                tokenizer,
                compact_tool_spec=args.compact_tool_spec,
            ):
                example.update(id=example["id"] + ":asr", input_mode="asr")
                outputs[part].write(json.dumps(example, ensure_ascii=False) + "\n")
                lengths[part].append(example["total_tokens"])
    provenance_paths = [
        args.manifest,
        args.original_manifest,
        args.replay,
        args.replay_audit,
        args.asr_checkpoint,
        Path(__file__),
        Path("scripts/build_trajectories.py"),
        Path("scripts/asr_slot_audit.py"),
        *sorted(Path("src/lifemate").glob("*.py")),
        *[
            args.model / name
            for name in (
                "tokenizer.json",
                "tokenizer_config.json",
                "chat_template.jinja",
                "download-manifest.json",
            )
            if (args.model / name).exists()
        ],
    ]
    report = {
        "kind": "Filtered train-only ASR trajectories; no inference or replay",
        "controller": args.controller,
        "compact_tool_spec": args.compact_tool_spec,
        "counts": dict(counts),
        "groups": dict(groups),
        "tokens": {
            part: distribution(lengths[part]) for part in prepared["partitions"]
        },
        "provenance": {str(path): digest(path) for path in provenance_paths},
        "g3_passed": False,
        "remaining": [
            "Final G1 renderer for gold and ASR",
            "Combined causal export/leakage audit",
        ],
    }
    atomic_json(args.output_dir / "report.json", report)
    print(
        json.dumps(
            {"output": str(args.output_dir), "counts": dict(counts), "g3_passed": False}
        )
    )


if __name__ == "__main__":
    main()
