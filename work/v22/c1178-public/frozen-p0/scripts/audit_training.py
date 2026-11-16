"""CPU-only training export audit, with exact reconstruction and held-out dedup.

Gold targets belong only in the current completion and previous observed turns.
Reconstructing each example avoids treating legitimate target text in the user
request or real tool results as leakage. No held-out labels/results are used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

from build_trajectories import distribution, replay, step_examples, verify_selection
from prepare_training_partition import normalize, trigrams, validate_manifests
from transcribe_training import digest

from lifemate.data import load_runtime, tools_from_catalog
from lifemate.run_io import atomic_json


def overlap_audit(metadata, selected_ids, original, dev_ab, threshold=0.8):
    """Compare current-request metadata only; report counts without raw text/IDs."""
    by_id = {row["id"]: normalize(row["audio_text"]) for row in metadata}
    if len(by_id) != len(metadata) or not all(by_id.values()):
        raise ValueError("Duplicate IDs or empty normalized request metadata")
    validate_manifests(original, dev_ab, by_id)
    if len(selected_ids) != len(set(selected_ids)) or not set(selected_ids) <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("Audit selection must come from original train only")
    heldout = {
        **{sid: "dev-A" for sid in dev_ab["partitions"]["dev-A"]},
        **{sid: "dev-B" for sid in dev_ab["partitions"]["dev-B"]},
        **{sid: "validation" for sid in original["partitions"]["validation"]},
    }
    grams = {sid: trigrams(by_id[sid]) for sid in heldout}
    exact, inverted = defaultdict(set), defaultdict(set)
    for sid in heldout:
        exact[by_id[sid]].add(sid)
        for gram in grams[sid]:
            inverted[gram].add(sid)
    matched, partition_matches = set(), defaultdict(set)
    max_similarity = 0.0
    for sid in selected_ids:
        current = trigrams(by_id[sid])
        candidates = set(exact.get(by_id[sid], set()))
        for gram in current:
            candidates.update(inverted.get(gram, set()))
        for other in candidates:
            union = current | grams[other]
            same = by_id[sid] == by_id[other]
            similarity = len(current & grams[other]) / len(union) if union else 0.0
            max_similarity = max(max_similarity, 1.0 if same else similarity)
            if same or similarity > threshold:
                matched.add(sid)
                partition_matches[heldout[other]].add(sid)
    return {
        "scope": "Current user-request metadata, NFC/casefold/word 3-grams; exact equality also rejected for short texts",
        "threshold_strictly_greater_than": threshold,
        "selected_train_samples": len(selected_ids),
        "heldout_metadata_samples": len(heldout),
        "matches": len(matched),
        "matches_by_partition": {
            key: len(partition_matches[key]) for key in ("dev-A", "dev-B", "validation")
        },
        "maximum_jaccard_or_exact": max_similarity,
        "passed": not matched,
    }


def verify_example(actual, expected):
    # Exact equality covers serialized prompts, completions, token boundaries,
    # source IDs and unknown metadata fields (including label/state envelopes).
    if actual != expected:
        raise ValueError("Export differs from whitelisted causal reconstruction")


def audit_exports(rows, prepared, catalog, env_factory, tokenizer, directory):
    """One fresh ToolEnv/source, exact real observations, no hidden-state read."""
    partition_of = {
        sid: part for part, ids in prepared["partitions"].items() for sid in ids
    }
    keys = [
        f"{controller}-{part}"
        for controller in ("baseline", "native")
        for part in ("train", "train-heldout")
    ]
    counts, lengths = Counter(), {key: [] for key in keys}
    with ExitStack() as stack:
        neutral = stack.enter_context((directory / "replay.jsonl").open())
        streams = {
            key: stack.enter_context((directory / f"{key}.jsonl").open())
            for key in keys
        }
        for row in rows:
            expected = replay(row, catalog, env_factory)
            line = neutral.readline()
            if not line or json.loads(line) != expected:
                raise ValueError(
                    "Stored replay differs from fresh ToolEnv observations"
                )
            counts["source_samples"] += 1
            counts["replayed_calls"] += len(expected["steps"])
            for controller in ("baseline", "native"):
                key = f"{controller}-{partition_of[row['id']]}"
                for example in step_examples(expected, catalog, controller, tokenizer):
                    line = streams[key].readline()
                    if not line:
                        raise ValueError("Missing training completion")
                    verify_example(json.loads(line), example)
                    lengths[key].append(example["total_tokens"])
        if neutral.read().strip() or any(s.read().strip() for s in streams.values()):
            raise ValueError("Unexpected extra replay or training examples")
    return {
        "counts": dict(counts),
        "examples_verified": sum(len(values) for values in lengths.values()),
        "tokens": {key: distribution(values) for key, values in lengths.items()},
        "passed": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    parser.add_argument("--dev-ab", default="outputs/dev-ab.json", type=Path)
    parser.add_argument("--exports", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Audit output already exists; use a new filename")
    original = json.loads(args.original_manifest.read_text())
    prepared = json.loads(args.manifest.read_text())
    dev_ab = json.loads(args.dev_ab.read_text())
    source = args.root / "train/train.jsonl"
    if digest(source) != original["dataset_sha256"]:
        raise ValueError("Dataset differs from locked original split")
    if prepared["provenance"]["original_manifest_sha256"] != digest(
        args.original_manifest
    ):
        raise ValueError("Prepared manifest differs from locked original split")
    selected = [sid for ids in prepared["partitions"].values() for sid in ids]
    selected_set = set(selected)
    metadata, selected_rows = [], {}
    with source.open() as stream:
        for line in stream:
            row = json.loads(line)
            metadata.append({key: row[key] for key in ("id", "audio_text")})
            if row["id"] in selected_set:
                selected_rows[row["id"]] = row
    rows = [selected_rows[sid] for sid in selected]
    verify_selection(prepared, original, rows)
    overlaps = overlap_audit(metadata, selected, original, dev_ab)
    report = {
        "kind": "CPU training export/leakage audit; not model quality or G3",
        "controller_flags": {"baseline": [], "native": []},
        "input_mode": "gold",
        "heldout_access": "id/audio_text metadata only for dedup; zero inference/replay on held-out",
        "overlap": overlaps,
        "g3_passed": False,
        "remaining": [
            "Train ASR/filter/export audit",
            "Final G1 controller/flags rendering",
        ],
        "method": "Rebuild whitelisted inputs and current targets with one fresh ToolEnv per original-train source. Compare actual replay observations and every serialized export byte/field to causal reconstruction. Legitimate input/observation/previous-action strings may overlap targets; no label/final_state envelope or future observations allowed.",
    }
    if overlaps["passed"]:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(
            str(args.model), local_files_only=True, trust_remote_code=False
        )
        runtime = load_runtime(args.root, "train")
        report["exports"] = audit_exports(
            rows,
            prepared,
            tools_from_catalog(args.root, "train"),
            lambda sid: runtime.ToolEnv("train", sid, root=args.root),
            tokenizer,
            args.exports,
        )
    report["passed"] = overlaps["passed"] and report.get("exports", {}).get(
        "passed", False
    )
    paths = [
        args.manifest,
        args.original_manifest,
        args.dev_ab,
        args.root / "train/train_tools_catalog.json",
        *sorted(args.exports.glob("*.json*")),
        Path(__file__),
        Path("scripts/build_trajectories.py"),
        Path("scripts/prepare_training_partition.py"),
        Path("scripts/transcribe_training.py"),
        *sorted(Path("src/lifemate").glob("*.py")),
        *sorted((args.root / "train/zaic_tools").rglob("*.py")),
    ]
    report["provenance"] = {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "dataset_sha256": original["dataset_sha256"],
        "selected_ids_sha256": hashlib.sha256("\n".join(selected).encode()).hexdigest(),
        "files_sha256": {str(path): digest(path) for path in paths},
        "tokenizer_files_sha256": {
            path.name: digest(path)
            for path in args.model.iterdir()
            if path.name
            in {
                "tokenizer.json",
                "tokenizer_config.json",
                "chat_template.jinja",
                "download-manifest.json",
            }
        },
    }
    atomic_json(args.output, report)
    print(
        json.dumps(
            {"passed": report["passed"], "output": str(args.output), "g3_passed": False}
        )
    )
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
