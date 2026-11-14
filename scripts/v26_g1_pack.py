"""Freeze bounded, one-pass G1 arm mixes without replacing original F4 replay."""

from __future__ import annotations

import argparse
import copy
import json
import math
import random
from collections import Counter
from pathlib import Path

from v26_g1_errors import read_rows, sha
from v26_g1_seeds import content_hash

from lifemate.run_io import atomic_json

ARMS = {
    "G1a": (0.30, True, 1, "F4-final-c6188"),
    "G1b": (0.30, False, 1, "F4-final-c6188"),
    "G1c": (0.30, True, 2, "F4-final-c6188"),
    "G1d": (0.30, True, 1, "F5-final-c4554"),
    "G1e": (0.50, True, 1, "F4-final-c6188"),
}


def apportion(count, weights):
    """Largest remainders preserve a distribution to the nearest whole row."""
    total = sum(weights.values())
    exact = {k: count * value / total for k, value in weights.items()}
    result = {k: math.floor(value) for k, value in exact.items()}
    order = sorted(weights, key=lambda k: (-(exact[k] - result[k]), k))
    for key in order[: count - sum(result.values())]:
        result[key] += 1
    return result


def sample(rows, count, key):
    if count > len(rows):
        raise ValueError(f"Insufficient {key} rows for sampling without replacement")
    rng = random.Random("v26-arm-pools:1:" + key)
    return rng.sample(sorted(rows, key=lambda r: r["id"]), count)


def select_mix(pools, name, total):
    share, hard_noise, seed, parent = ARMS[name]
    g1_count = round(total * share)
    if g1_count != total * share:
        raise ValueError("Arm size must express the exact requested G1 share")
    by_replay = {}
    for row in pools["F4_REPLAY"]:
        by_replay.setdefault(row["dataset"], []).append(row)
    replay_counts = apportion(
        total - g1_count, {k: len(v) for k, v in by_replay.items()}
    )
    selected = [
        ("F4_REPLAY", row)
        for dataset in sorted(by_replay)
        for row in sample(by_replay[dataset], replay_counts[dataset], dataset)
    ]
    relative = {r["parent_id"]: r for r in pools["T3"]}
    # One extra gold copy for each selected original relative-date gold source.
    # No public observation or model prediction participates in this selection.
    dates = sorted(
        {
            r["parent_id"]
            for _, r in selected
            if r["dataset"] == "GOLD_ALL"
            and r["kind"] == "gold"
            and r["parent_id"] in relative
        }
    )
    if len(dates) > g1_count:
        raise ValueError("Relative-date copies exceed the requested G1 share")
    selected.extend(("T3", relative[sid]) for sid in dates)
    weights = {"T1": 6, "T4": 1}
    if hard_noise:
        weights["T2"] = 3
    counts = apportion(g1_count - len(dates), weights)
    for kind in sorted(counts):
        selected.extend((kind, row) for row in sample(pools[kind], counts[kind], kind))
    random.Random("v26-fixed-mix-order:1").shuffle(selected)
    assert len(selected) == total
    return selected, {
        "parent": parent,
        "seed": seed,
        "sampling_seed": 1,
        "g1_share": share,
        "replay_by_original_pool": replay_counts,
        "g1_by_type": {"T3": len(dates), **counts},
        "relative_date_gold_sources_doubled": len(dates),
        "within_non_date_g1_weights": weights,
    }


def load_pools(folder, report):
    messages, tokens = {}, {}
    for name, pin in report["pools"].items():
        for filename, key in [
            ("messages.jsonl", "messages_sha256"),
            ("training.jsonl", "training_sha256"),
        ]:
            if sha(folder / name / filename) != pin[key]:
                raise ValueError("Rendered pool changed before arm packing")
        messages[name] = read_rows(folder / name / "messages.jsonl")
        packed = read_rows(folder / name / "training.jsonl")
        # Replayed masked and unmasked gold may share IDs; order is also bound.
        tokens[name] = {}
        for index, (row, target) in enumerate(zip(messages[name], packed, strict=True)):
            if row["id"] != target["id"] or not row.get("date_table_applied"):
                raise ValueError("Message/token identity or date table mismatch")
            if len(target["input_ids"]) > 16384:
                raise ValueError("Context exceeds the competition limit")
            row["pool_row_index"] = index
            tokens[name][index] = target
    return messages, tokens


def prepare(data, output, total=2600):
    data, output = Path(data), Path(output)
    if output.exists():
        raise ValueError("Use a fresh immutable arm output directory")
    report_path = data / "data-report.json"
    data_report = json.loads(report_path.read_text())
    if data_report["status"] != "POOLS_RENDERED_WAIT_ARM_PACK_AND_C":
        raise ValueError("All data pools must finish before arm packing")
    pools, tokens = load_pools(data, data_report)
    output.mkdir(parents=True)
    report = {
        "status": "ARM_FILES_PINNED_WAIT_C_GO",
        "training_ready": False,
        "data_report_sha256": sha(report_path),
        "formats": data_report["formats"],
        "template_sha256": data_report["template_sha256"],
        "selection": "Train-only deterministic sampling without replacement; retain F4 pool proportions. G1c changes only the training seed, G1d only the initializer.",
        "one_pass_rows_per_arm": total,
        "budget": {
            "maximum_job_hours": 14,
            "finish_by": "2026-11-15T22:00:00+07:00",
            "reference_sources": 2972,
            "reference_seconds": 38935,
            "estimated_train_hours_at_reference_rate": total * 38935 / 2972 / 3600,
            "planning_length_multiplier": 1.2,
            "setup_and_pilot_allowance_hours": 0.75,
            "estimated_total_hours": total * 38935 / 2972 / 3600 * 1.2 + 0.75,
            "estimate_is_not_a_completion_guarantee": True,
        },
        "training": {
            "learning_rate": 1.25e-5,
            "schedule": "cosine_to_zero",
            "epochs": 1,
            "gradient_accumulation": 4,
            "alpha": 1,
            "date_table": True,
            "checkpoint_interval_sources": 360,
            "pilot": "first checkpoint; A152>=matched parent-1.0 and empties<=parent+2; NaN/inf stops",
            "pilot_flags": {
                "date_table": True,
                "recover_empty_search": False,
                "untranslated_fallback": False,
            },
        },
        "arms": {},
        "pending": {
            "G1f": "Requires C private new-app T1/T4 sources and independent final GO"
        },
    }
    for name in ARMS:
        selected, details = select_mix(pools, name, total)
        folder = output / name
        folder.mkdir()
        seen, lengths, source_counts = set(), [], Counter()
        with (
            (folder / "messages.jsonl").open("x") as ms,
            (folder / "training.jsonl").open("x") as ts,
        ):
            for pool, row in selected:
                value = copy.deepcopy(row)
                target = copy.deepcopy(tokens[pool][row["pool_row_index"]])
                original_pool = row.get("dataset", pool)
                identity = f"v26:{pool}:{original_pool}:{row['id']}"
                if identity in seen:
                    raise ValueError("Duplicate selected training identity")
                seen.add(identity)
                value.update(id=identity, original_row_id=row["id"], g1_pool=pool)
                target.update(id=identity, g1_pool=pool)
                ms.write(
                    json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
                )
                ts.write(json.dumps(target, separators=(",", ":")) + "\n")
                lengths.append(len(target["input_ids"]))
                source_counts[pool] += 1
        details.update(
            rows=len(selected),
            by_type=dict(source_counts),
            token_count=sum(lengths),
            max_tokens=max(lengths),
            selected_ids_sha256=content_hash(sorted(seen)),
            messages_sha256=sha(folder / "messages.jsonl"),
            training_sha256=sha(folder / "training.jsonl"),
        )
        report["arms"][name] = details
        atomic_json(
            folder / "arm.json",
            {**details, **report["training"], "budget": report["budget"]},
        )
    atomic_json(output / "arms-report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--total", type=int, default=2600)
    args = parser.parse_args()
    result = prepare(args.data, args.output, args.total)
    print(json.dumps({k: v["by_type"] for k, v in result["arms"].items()}))


if __name__ == "__main__":
    main()
