"""Resample audited synthetic source groups with unchanged rendered targets."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from v23_synth_hold import encoded
from v23_synth_intake import (
    audit_pass,
    call_only_render,
    check_text_duplicates,
    text_key,
)
from v24_mining_prepare import file_sha

from lifemate.run_io import atomic_json


def selected_groups(rows, exclusions, seed, count):
    eligible = []
    for row in rows:
        if any(row[k].startswith(("public_", "private_")) for k in ("id", "parent_id")):
            raise ValueError("Test sources cannot enter a synthetic resample")
        if row["id"] not in exclusions and row["parent_id"] not in exclusions:
            eligible.append(row)
    parents = {row["parent_id"] for row in eligible}
    chosen = set(
        sorted(
            parents, key=lambda p: hashlib.sha256((seed + ":" + p).encode()).digest()
        )[:count]
    )
    return [row for row in eligible if row["parent_id"] in chosen]


def prepare(repo, snapshot, tokenizer_path, output, *, seed="v24-W2a-2026", groups=64):
    from transformers import AutoTokenizer

    repo, output = Path(repo), Path(output)
    if output.exists() or groups < 1:
        raise ValueError(
            "Require a fresh resample destination and positive group count"
        )
    bus = repo / "outputs/handoff/v22"
    data = json.loads((bus / "datasets.json").read_text())
    c2a = json.loads((bus / "C2A.json").read_text())
    entries = {row["batch"]: row for row in c2a["synth_batches"]}
    batches = json.loads(Path(snapshot).read_text())
    exclusions = set(c2a.get("synth_quality_exclusions", {}).get("row_ids", []))
    reference = set()
    for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"):
        record = data["pools"][name]
        path = repo / record["messages"]
        if file_sha(path) != record["messages_sha256"]:
            raise ValueError("Reference messages differ from their pin")
        with path.open() as stream:
            reference.update(text_key(json.loads(line)) for line in stream)
    rows, counts = [], []
    for batch in batches:
        entry = entries[batch["batch"]]
        if (
            batch["status"] != "AS1_PASS"
            or not batch["private_group_verified"]
            or not batch["uploaded_bytes_verified"]
            or entry["leak_check"] != "pass"
            or not audit_pass(entry["audit"])
            or entry["sha256"] != batch["input_sha256"]
            or file_sha(repo / entry["path"]) != entry["sha256"]
        ):
            raise ValueError("Require the exact accepted private synthetic batch")
        for name in ("messages", "training", "hold"):
            path = repo / batch[name]
            if file_sha(path) != batch["files_sha256"][path.name]:
                raise ValueError("Synthetic input differs from its accepted pin")
        with (repo / batch["messages"]).open() as stream:
            chosen = selected_groups(
                [json.loads(line) for line in stream], exclusions, seed, groups
            )
        rows.extend(chosen)
        counts.append(
            {
                "batch": batch["batch"],
                "rows": len(chosen),
                "source_groups": len({row["parent_id"] for row in chosen}),
            }
        )
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Resampled rows have duplicate IDs")
    check_text_duplicates(rows, reference)
    selected = {row["id"]: row for row in rows}
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != data["template_sha256"]
    ):
        raise ValueError("Renderer template differs from the training template")
    output.mkdir(parents=True)
    retained, previews, dropped = set(), [], []
    with (output / "training.jsonl").open("wb") as target:
        for batch in batches:
            with (repo / batch["training"]).open() as stream:
                for line in stream:
                    row = json.loads(line)
                    if row["id"] not in selected:
                        continue
                    if row["id"] in retained:
                        raise ValueError("Training tokens repeat a selected source")
                    if len(row["input_ids"]) > 16384:
                        dropped.append(row["id"])
                        continue
                    if len(previews) < 5:
                        rendered = call_only_render(
                            selected[row["id"]], tokenizer, 16384
                        )
                        for name in (
                            "input_ids",
                            "labels",
                            "spans",
                            "masked_history_message_indices",
                        ):
                            if rendered[name] != row[name]:
                                raise ValueError(
                                    "Resampled tokens differ from the actual training renderer"
                                )
                        previews.append({"id": row["id"], "rendered": rendered["text"]})
                    retained.add(row["id"])
                    target.write(line.encode())
    if retained | set(dropped) != set(selected) or len(previews) != 5:
        raise ValueError("Selected sources are missing rendered training targets")
    (output / "messages.jsonl").write_bytes(
        b"".join(encoded(row) for row in rows if row["id"] in retained)
    )
    (output / "rendered-5.jsonl").write_bytes(
        b"".join(encoded(row) for row in previews)
    )
    report = {
        "status": "RENDER_REVIEW_PENDING",
        "seed": seed,
        "groups_per_batch": groups,
        "batches": batches,
        "batch_counts": counts,
        "rows": len(retained),
        "overlength_dropped": dropped,
        "test_source_count": 0,
        "train_replay_text_duplicates": 0,
        "rendered_examples": 5,
        "template_sha256": data["template_sha256"],
        "files_sha256": {
            name: file_sha(output / name)
            for name in ("training.jsonl", "messages.jsonl", "rendered-5.jsonl")
        },
    }
    atomic_json(output / "report.json", report)
    return {k: report[k] for k in ("status", "rows", "rendered_examples")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "snapshot", "tokenizer-path", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seed", default="v24-W2a-2026")
    parser.add_argument("--groups", type=int, default=64)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
