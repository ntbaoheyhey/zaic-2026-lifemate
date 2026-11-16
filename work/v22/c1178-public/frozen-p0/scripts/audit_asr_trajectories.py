"""CPU-only causal audit of filtered ASR exports against an audited gold replay.

No model or ToolEnv is created. The original replay's hash and successful causal
audit anchor observations; every ASR example and filter decision is reconstructed.
This is preparation evidence, never model quality or an automatic G3 pass.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

from audit_training import verify_example
from build_asr_trajectories import augment, verified_transcripts
from build_trajectories import distribution, step_examples, verify_selection
from diagnose_runs import gold_category
from transcribe_training import digest

from lifemate.data import read_jsonl, select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def verify_provenance(recorded, required):
    """Reject omitted bindings as well as changed files, before reconstruction."""
    for path in required:
        if recorded.get(str(path)) != digest(path):
            raise ValueError("Required export provenance is missing or changed")
    for path, expected in recorded.items():
        if digest(path) != expected:
            raise ValueError("Export source/data/tokenizer provenance changed")


def verify_report(result, report):
    for key in ("counts", "groups", "tokens"):
        if result[key] != report[key]:
            raise ValueError("Export aggregate report differs from reconstruction")


def audit_exports(
    rows,
    trajectories,
    prepared,
    catalog,
    transcripts,
    tokenizer,
    directory,
    controller,
    *,
    compact_tool_spec=False,
):
    if [t["id"] for t in trajectories] != [r["id"] for r in rows]:
        raise ValueError("Replay selection/order differs from training rows")
    partition_of = {
        sid: part for part, ids in prepared["partitions"].items() for sid in ids
    }
    counts, groups, lengths = Counter(), defaultdict(Counter), defaultdict(list)
    with ExitStack() as stack:
        streams = {
            part: stack.enter_context((directory / f"{part}.jsonl").open())
            for part in prepared["partitions"]
        }
        filters = stack.enter_context((directory / "filter-details.jsonl").open())
        for row, trajectory in zip(rows, trajectories, strict=True):
            variant, detail = augment(trajectory, row, catalog, transcripts)
            line = filters.readline()
            if not line or json.loads(line) != detail:
                raise ValueError("Filter decisions differ from original ASR slots")
            part = partition_of[row["id"]]
            decision = "kept" if variant is not None else "dropped"
            counts[f"{part}_{decision}"] += 1
            category = gold_category(row["label"]["tool_calls"], catalog)
            groups[f"{part}:{category}"][decision] += 1
            counts["asr_lost_slots"] += sum(s["lost_by_asr"] for s in detail["slots"])
            counts["gold_absent_slots"] += sum(
                not s["in_gold"] for s in detail["slots"]
            )
            if variant is None:
                continue
            for expected in step_examples(
                variant,
                catalog,
                controller,
                tokenizer,
                compact_tool_spec=compact_tool_spec,
            ):
                expected.update(id=expected["id"] + ":asr", input_mode="asr")
                line = streams[part].readline()
                if not line:
                    raise ValueError("Missing ASR training completion")
                verify_example(json.loads(line), expected)
                lengths[part].append(expected["total_tokens"])
        if filters.read().strip() or any(s.read().strip() for s in streams.values()):
            raise ValueError("Unexpected extra filter or ASR training examples")
    return {
        "passed": True,
        "counts": dict(counts),
        "groups": dict(groups),
        "examples_verified": sum(len(v) for v in lengths.values()),
        "tokens": {part: distribution(lengths[part]) for part in streams},
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    p.add_argument("--replay", required=True, type=Path)
    p.add_argument("--replay-audit", required=True, type=Path)
    p.add_argument("--asr-checkpoint", required=True, type=Path)
    p.add_argument("--exports", required=True, type=Path)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error("Audit output exists; choose a fresh filename")
    gold_audit = json.loads(args.replay_audit.read_text())
    files = gold_audit["provenance"]["files_sha256"]
    if not gold_audit["passed"] or not gold_audit["overlap"]["passed"]:
        raise ValueError("A successful gold causal/dedup audit is required")
    for path in (
        args.replay,
        args.manifest,
        args.original_manifest,
        args.root / "train/train_tools_catalog.json",
        *sorted((args.root / "train/zaic_tools").rglob("*.py")),
    ):
        if files.get(str(path)) != digest(path):
            raise ValueError("Audited replay/data/runtime provenance changed")
    if gold_audit["provenance"]["dataset_sha256"] != digest(
        args.root / "train/train.jsonl"
    ):
        raise ValueError("Audited dataset changed")
    export_report = json.loads((args.exports / "report.json").read_text())
    verify_provenance(
        export_report["provenance"],
        [
            args.replay,
            args.replay_audit,
            args.manifest,
            args.original_manifest,
            args.asr_checkpoint,
            Path("scripts/build_asr_trajectories.py").resolve(),
            Path("scripts/build_trajectories.py"),
            Path("scripts/asr_slot_audit.py"),
            *sorted(Path("src/lifemate").glob("*.py")),
            args.model / "tokenizer.json",
            args.model / "tokenizer_config.json",
        ],
    )
    transcripts = verified_transcripts(
        args.asr_checkpoint, args.root, args.manifest, args.original_manifest
    )
    prepared = json.loads(args.manifest.read_text())
    rows = select_rows(args.root, "train", args.manifest, "train") + select_rows(
        args.root, "train", args.manifest, "train-heldout"
    )
    verify_selection(prepared, json.loads(args.original_manifest.read_text()), rows)
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        str(args.model), local_files_only=True, trust_remote_code=False
    )
    # Do not silently audit using a different tokenizer than the export.
    for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
        path = args.model / name
        if path.exists() and export_report["provenance"].get(str(path)) != digest(path):
            raise ValueError("Audit tokenizer differs from export tokenizer")
    result = audit_exports(
        rows,
        read_jsonl(args.replay),
        prepared,
        tools_from_catalog(args.root, "train"),
        transcripts,
        tokenizer,
        args.exports,
        export_report["controller"],
        compact_tool_spec=export_report["compact_tool_spec"],
    )
    verify_report(result, export_report)
    result.update(
        kind="CPU causal ASR export audit; not model quality or G3",
        g3_passed=False,
        remaining=["Final G1 controller/flags rendering and combined training bundle"],
        method="Exact reconstruction from hash-verified original-train replay, whitelisted ASR input, unchanged targets/observations and recomputed slot decisions/token boundaries.",
        overlap=gold_audit["overlap"],
        heldout_access="Reused hash-bound metadata dedup audit; no new held-out access",
        provenance={
            str(path): digest(path)
            for path in [
                args.replay_audit,
                args.replay,
                args.asr_checkpoint,
                *sorted(args.exports.glob("*.json*")),
                Path(__file__),
                Path("scripts/build_asr_trajectories.py"),
            ]
        },
    )
    atomic_json(args.output, result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("passed", "counts", "examples_verified", "g3_passed")
            }
        )
    )


if __name__ == "__main__":
    main()
