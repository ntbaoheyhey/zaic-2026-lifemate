"""Prepare whole G1 trajectories; base selection and throughput remain G0-gated."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import unicodedata
from collections import Counter
from pathlib import Path

from build_trajectories import replay
from v18_function_mask import augment
from v20_prepare_g0 import whole_messages
from v20_train_core import render_trajectory

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def clean_ids(raw, heldout):
    key = lambda row: " ".join(
        unicodedata.normalize("NFC", row["audio_text"]).lower().split()
    )
    blocked_text = {key(raw[sid]) for sid in heldout}
    excluded = set(heldout) | {
        sid for sid, row in raw.items() if key(row) in blocked_text
    }
    return sorted(set(raw) - excluded), sorted(excluded)


def mask_trajectories(rows):
    count = round(len(rows) * 0.3)
    ranking = sorted(
        (r["id"] for r in rows),
        key=lambda sid: hashlib.sha256(("v20-g1-mask:" + sid).encode()).hexdigest(),
    )
    chosen = set(ranking[:count])
    for row in rows:
        row["function_masked"] = row["id"] in chosen
        if not row["function_masked"]:
            continue
        changed = augment(
            row["messages"][:-1],
            row["messages"][-1],
            row["tools"],
            seed="v20-g1-mask:" + row["id"],
            mask_ratio=1,
        )
        row["messages"] = changed["messages"] + [changed["target"]]
        row["tools"] = changed["tools"]
        row["mask_mapping"] = changed["mapping"]
    return count


def prepare(repo, output):
    repo, output = Path(repo), Path(output)
    if (output / "report.json").exists() or (output / "messages.jsonl").exists():
        raise ValueError("Existing G1 step output must not be overwritten")
    output.mkdir(parents=True, exist_ok=True)
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    load = lambda name: json.loads((repo / name).read_text())
    panels = {
        "A152": load("outputs/dev-ab.json")["partitions"]["dev-A"],
        "H150": load("outputs/v8-r-agent-heldout-150-01/manifest.json")["ids"],
    }
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    selected, excluded = clean_ids(raw, {sid for ids in panels.values() for sid in ids})
    runtime = load_runtime(root, "train")
    train_catalog = tools_from_catalog(root, "train")
    rows, sources = [], []

    def append(trajectory, catalog, kind, parent=None):
        messages, tools, first = whole_messages(trajectory, catalog)
        rows.append(
            {
                "id": trajectory["id"],
                "parent_id": parent,
                "kind": kind,
                "messages": messages,
                "tools": tools,
                "first_current_message": first,
            }
        )

    for sid in selected:
        append(
            replay(
                raw[sid],
                train_catalog,
                lambda source: runtime.ToolEnv("train", source, root=root),
            ),
            train_catalog,
            "gold",
            sid,
        )
    for path, kind in [
        ("outputs/handoff/v19/u2-pilot50-v192b-03", "U2"),
        ("outputs/handoff/v19/u2-scale1900-v192b-01", "U2"),
        ("outputs/handoff/v19/u1-reaudit44-v192b-01", "U1-verified"),
    ]:
        directory = repo / path
        tasks = json.loads((directory / "tasks.json").read_text())
        if kind == "U1-verified":
            usable = set(json.loads((directory / "usable-ids.json").read_text()))
            tasks = [t for t in tasks if t["id"] in usable]
        catalog_path = directory / "catalog.json"
        if not catalog_path.exists():
            catalog_path = repo / "outputs/handoff/v19/u2-pilot50-v192b-03/catalog.json"
        catalog = {
            t["name"]: t
            for app in json.loads(catalog_path.read_text())["apps"]
            for t in app["tools"]
        }
        for task in tasks:
            trajectory = {
                "id": task["id"],
                "item": task["visible_input"],
                "steps": [
                    {"action": call, "result": result}
                    for call, result in zip(
                        task["reference_calls"], task["reference_results"], strict=True
                    )
                ],
            }
            append(trajectory, catalog, kind)
        sources.append(
            {
                "path": path,
                "rows": len(tasks),
                "sha256": hashlib.sha256(
                    (directory / "tasks.json").read_bytes()
                ).hexdigest(),
            }
        )
    for path, kind in [
        ("outputs/handoff/v19/b1-value20-v193-01/accepted-trajectories.jsonl", "B1"),
        ("outputs/handoff/v19/b6-history20-v193-01/augmented-trajectories.jsonl", "B6"),
    ]:
        trajectories = read_jsonl(repo / path)
        for trajectory in trajectories:
            if trajectory["parent_id"] in excluded:
                raise ValueError("Augmentation ancestry overlaps G1 heldout")
            append(trajectory, train_catalog, kind, trajectory["parent_id"])
        sources.append(
            {
                "path": path,
                "rows": len(trajectories),
                "sha256": hashlib.sha256((repo / path).read_bytes()).hexdigest(),
            }
        )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate G1 source IDs")
    masked = mask_trajectories(rows)
    messages_path = output / "messages.jsonl"
    with messages_path.open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {
        "stage": "G1 readiness only; launch awaits G0 and measured throughput",
        "sources": len(rows),
        "kinds": dict(Counter(r["kind"] for r in rows)),
        "train_source_ids": selected,
        "excluded_ancestry": excluded,
        "heldout": panels,
        "masked_sources": masked,
        "masked_fraction": masked / len(rows),
        "assets": sources,
        "messages_sha256": hashlib.sha256(messages_path.read_bytes()).hexdigest(),
        "legacy_U1": "Frozen35 usable of44;9 rejected/quarantined excluded. Historical1994 consists of1950 U2 and44 U1; actual verified synthetic count1985.",
        "U11_fam": "Full original U2 includes U11 families; do not label U11 results clean heldout. H150/A152 remain clean primary gates.",
        "base_selected": None,
        "throughput_seconds_per_epoch": None,
        "launch_authorized": False,
    }
    atomic_json(output / "manifest.json", manifest)
    from transformers import AutoTokenizer

    report = {
        "sources": len(rows),
        "kinds": manifest["kinds"],
        "masked_sources": masked,
        "templates": {},
    }
    for arm, path in [
        ("G0-A", repo / "models/hf-qwen3.5-4b"),
        ("G0-B", repo / "outputs/handoff/v20/qwen3-tokenizer"),
    ]:
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        lengths, supervised, failures = [], 0, []
        with (output / (arm + "-lengths.jsonl")).open("x") as stream:
            for row in rows:
                try:
                    record = render_trajectory(row["messages"], row["tools"], tokenizer)
                    length = len(record["input_ids"])
                    target = sum(t != -100 for t in record["labels"])
                    lengths.append(length)
                    supervised += target
                    stream.write(
                        json.dumps(
                            {"id": row["id"], "tokens": length, "supervised": target}
                        )
                        + "\n"
                    )
                except ValueError as error:
                    failures.append({"id": row["id"], "error": str(error)})
        report["templates"][arm] = {
            "rendered": len(lengths),
            "tokens": sum(lengths),
            "max_tokens": max(lengths, default=0),
            "supervised_tokens": supervised,
            "failures": failures,
            "minimum_tokens_per_second_for_2_epochs_in_11h": 2
            * sum(lengths)
            / (11 * 3600),
            "minimum_tokens_per_second_for_3_epochs_in_11h": 3
            * sum(lengths)
            / (11 * 3600),
            "chat_template_sha256": hashlib.sha256(
                tokenizer.chat_template.encode()
            ).hexdigest(),
        }
        atomic_json(output / "render-progress.json", report)
    report["render_pass"] = all(
        not r["failures"] and r["rendered"] == len(rows)
        for r in report["templates"].values()
    )
    report["launch_authorized"] = False
    atomic_json(output / "report.json", report)
    print(
        json.dumps(
            {
                "sources": len(rows),
                "render_pass": report["render_pass"],
                "launch_authorized": False,
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.repo, args.output)


if __name__ == "__main__":
    main()
