"""Pin G1f separately, preserving the pending G1a-G1e snapshots and review."""

from __future__ import annotations

import argparse
import copy
import json
import random
from collections import Counter
from pathlib import Path

from v26_g1_errors import read_rows, sha
from v26_g1_pack import apportion, load_pools, sample
from v26_g1_seeds import content_hash

from lifemate.run_io import atomic_json


def select_private_mix(pools, private, total):
    if total <= 0 or total % 20:
        raise ValueError("G1f size must express exact 55/30/15 shares")
    train_count, private_count = total * 30 // 100, total * 15 // 100
    replay = {}
    for row in pools["F4_REPLAY"]:
        replay.setdefault(row["dataset"], []).append(row)
    counts = apportion(
        total - train_count - private_count, {k: len(v) for k, v in replay.items()}
    )
    selected = [
        ("F4_REPLAY", row)
        for name in sorted(replay)
        for row in sample(replay[name], counts[name], name)
    ]
    relative = {r["parent_id"]: r for r in pools["T3"]}
    dates = sorted(
        {
            r["parent_id"]
            for _, r in selected
            if r["dataset"] == "GOLD_ALL"
            and r["kind"] == "gold"
            and r["parent_id"] in relative
        }
    )
    if len(dates) > train_count:
        raise ValueError("Relative-date oversampling exceeds the train G1 share")
    selected.extend(("T3", relative[sid]) for sid in dates)
    train_counts = apportion(train_count - len(dates), {"T1": 6, "T2": 3, "T4": 1})
    for kind in sorted(train_counts):
        selected.extend(
            (kind, row) for row in sample(pools[kind], train_counts[kind], kind)
        )
    private_counts = apportion(private_count, {"T1": 6, "T4": 1})
    for kind in sorted(private_counts):
        selected.extend(
            ("PRIVATE", row)
            for row in sample(
                [r for r in private if r["kind"] == kind],
                private_counts[kind],
                "G1f-private:" + kind,
            )
        )
    random.Random("v26-fixed-mix-order:1").shuffle(selected)
    return selected, {
        "parent": "F4-final-c6188",
        "seed": 1,
        "sampling_seed": 1,
        "g1_share": 0.45,
        "train_g1_share": 0.30,
        "private_g1_share": 0.15,
        "replay_by_original_pool": counts,
        "g1_by_type": {"T3": len(dates), **train_counts},
        "private_by_type": private_counts,
        "relative_date_gold_sources_doubled": len(dates),
        "within_non_date_g1_weights": {"T1": 6, "T2": 3, "T4": 1},
    }


def prepare(data, private, base_report, output, total=2600):
    data, private, base_report, output = map(Path, (data, private, base_report, output))
    if output.exists():
        raise ValueError("Preserve previous arm snapshots")
    data_report = json.loads((data / "data-report.json").read_text())
    report = json.loads(base_report.read_text())
    source = json.loads((private / "private-report.json").read_text())
    if (
        source["test_sample_inputs"]
        or any(source[k] != data_report[k] for k in ("formats", "template_sha256"))
        or sha(data / "data-report.json") != report["data_report_sha256"]
    ):
        raise ValueError(
            "Private pool source, formats or template differ from the G1 contract"
        )
    for name, pin in source["files_sha256"].items():
        if sha(private / name) != pin:
            raise ValueError("Private adaptation changed before packing")
    pools, tokens = load_pools(data, data_report)
    messages, packed = (
        read_rows(private / "messages.jsonl"),
        read_rows(private / "training.jsonl"),
    )
    tokens["PRIVATE"] = {}
    for i, (row, target) in enumerate(zip(messages, packed, strict=True)):
        receipt = row["state_receipt"]
        if (
            row["id"] != target["id"]
            or not row["date_table_applied"]
            or not receipt["real_toolenv"]
            or receipt["actual_final_sha256"] != receipt["expected_final_sha256"]
            or not row.get("noise_provenance")
            or len(target["input_ids"]) > 16384
        ):
            raise ValueError(
                "Private rows lack actual execution, exact gold state or train noise"
            )
        row["pool_row_index"] = i
        tokens["PRIVATE"][i] = target
    selected, details = select_private_mix(pools, messages, total)
    folder = output / "G1f"
    folder.mkdir(parents=True)
    counts, lengths, seen = Counter(), [], set()
    with (
        (folder / "messages.jsonl").open("x") as ms,
        (folder / "training.jsonl").open("x") as ts,
    ):
        for pool, row in selected:
            value = copy.deepcopy(row)
            target = copy.deepcopy(tokens[pool][row["pool_row_index"]])
            identity = f"v26:{pool}:{row.get('dataset', pool)}:{row['id']}"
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
            counts[pool if pool != "PRIVATE" else "PRIVATE_" + row["kind"]] += 1
    details.update(
        rows=len(selected),
        by_type=dict(counts),
        token_count=sum(lengths),
        max_tokens=max(lengths),
        selected_ids_sha256=content_hash(sorted(seen)),
        messages_sha256=sha(folder / "messages.jsonl"),
        training_sha256=sha(folder / "training.jsonl"),
    )
    report.update(
        arms={"G1f": details},
        pending={},
        one_pass_rows_per_arm=total,
        selection="55% original F4 replay,30% train G1,15% C private T1/T4; deterministic sampling without replacement. Re-execute with unmodified organizer ToolEnv; train-crossfit donors only.",
        separate_from_unchanged_arms_report_sha256=sha(base_report),
        private_pool_report_sha256=sha(private / "private-report.json"),
        private_pool=str(private),
        source_index_sha256=source["source_index_sha256"],
    )
    atomic_json(
        folder / "arm.json",
        {**details, **report["training"], "budget": report["budget"]},
    )
    atomic_json(output / "arms-report.json", report)
    return details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "private", "base-report", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--total", type=int, default=2600)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
