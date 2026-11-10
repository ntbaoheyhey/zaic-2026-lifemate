"""Prepare local, provisional G3 inputs without authorizing a training run.

Preserve existing G1 rows and their masking. Only newly included gold sources
need replay. The clean G1 manifest is never changed by this preparation.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from build_trajectories import replay
from v18_function_mask import augment
from v20_prepare_g0 import whole_messages

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_pinned_rows(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text())
    if sha(directory / "messages.jsonl") != manifest["messages_sha256"]:
        raise ValueError("Cached message hash differs from its manifest")
    rows = read_jsonl(directory / "messages.jsonl")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate cached row ID")
    return rows, manifest


def gold_rows(raw, cached, catalog, env_factory):
    old = {r["id"]: r for r in cached if r["kind"] == "gold"}
    if not set(old) <= set(raw):
        raise ValueError("Cached gold ID is not a train source")
    rows, replayed = [], []
    for sid in sorted(raw):
        if sid in old:
            row = copy.deepcopy(old[sid])
        else:
            trajectory = replay(raw[sid], catalog, env_factory)
            messages, tools, first = whole_messages(trajectory, catalog)
            row = {
                "id": sid,
                "parent_id": sid,
                "kind": "gold",
                "messages": messages,
                "tools": tools,
                "first_current_message": first,
                "function_masked": False,
            }
            replayed.append(sid)
        rows.append(row)
    return rows, replayed


def top_up_masking(rows):
    """Reach the existing 30% share without changing any previously masked row."""
    target = round(len(rows) * 0.3)
    existing = sum(bool(r.get("function_masked")) for r in rows)
    if existing > target:
        raise ValueError("Preserved masks exceed the requested final share")
    candidates = sorted(
        (r for r in rows if not r.get("function_masked")),
        key=lambda r: hashlib.sha256(("v20-g3-mask:" + r["id"]).encode()).hexdigest(),
    )
    for row in candidates[: target - existing]:
        changed = augment(
            row["messages"][:-1],
            row["messages"][-1],
            row["tools"],
            seed="v20-g3-mask:" + row["id"],
            mask_ratio=1,
        )
        row.update(
            messages=changed["messages"] + [changed["target"]],
            tools=changed["tools"],
            mask_mapping=changed["mapping"],
            function_masked=True,
        )
    return {"preserved": existing, "new": target - existing, "total": target}


def save(directory, rows, manifest):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "messages.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    manifest.update(
        sources=len(rows),
        kinds=dict(Counter(r["kind"] for r in rows)),
        messages_sha256=sha(path),
        g1_eligible=False,
        g3_frozen=False,
        launch_authorized=False,
        base_selected=None,
        required_before_launch="G1 pass with same recipe; final accepted mix and throughput",
    )
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def prepare_gold(repo, g1, output):
    repo, output = Path(repo), Path(output)
    if output.exists():
        raise ValueError("Existing G3 gold output must not be rebuilt")
    cached, old_manifest = load_pinned_rows(repo / g1)
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime = load_runtime(root, "train")
    rows, replayed = gold_rows(
        raw,
        cached,
        tools_from_catalog(root, "train"),
        lambda sid: runtime.ToolEnv("train", sid, root=root),
    )
    return save(
        output,
        rows,
        {
            "stage": "Local all-train G3 cache; clean G1 remains unchanged",
            "dataset_sha256": sha(root / "train/train.jsonl"),
            "reused_g1_sources": len(rows) - len(replayed),
            "newly_replayed_sources": replayed,
            "g1_heldout_now_included": old_manifest["heldout"],
            "assets_sha256": {
                str(Path(g1) / name): sha(repo / g1 / name)
                for name in ("manifest.json", "messages.jsonl")
            },
        },
    )


def prepare_mix(repo, gold, g1, g2, output):
    repo, output = Path(repo), Path(output)
    if output.exists():
        raise ValueError("Existing G3 candidate output must not be rebuilt")
    rows, gold_manifest = load_pinned_rows(repo / gold)
    if gold_manifest["g1_eligible"] is not False:
        raise ValueError("Expected a G3-only gold cache")
    synthetic, g2_manifest = load_pinned_rows(repo / g2)
    if g2_manifest["unique_program_tasks"] < 5000:
        raise ValueError("G2 has not reached the existing verified-task minimum")
    cached, _ = load_pinned_rows(repo / g1)
    rows.extend(r for r in cached if r["kind"] in {"B1", "B6"})
    rows.extend(synthetic)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate G3 candidate row ID")
    masks = top_up_masking(rows)
    return save(
        output,
        rows,
        {
            "stage": "Provisional G3 candidate; pending wording scale excluded",
            "masked_sources": masks,
            "masked_fraction": masks["total"] / len(rows),
            "unique_program_tasks": g2_manifest["unique_program_tasks"],
            "assets_sha256": {
                str(Path(source) / name): sha(repo / source / name)
                for source in (gold, g1, g2)
                for name in ("manifest.json", "messages.jsonl")
            },
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["gold", "mix"])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--g1", type=Path, required=True)
    parser.add_argument("--gold", type=Path)
    parser.add_argument("--g2", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "gold":
        report = prepare_gold(args.repo, args.g1, args.output)
    else:
        if args.gold is None or args.g2 is None:
            parser.error("mix requires --gold and --g2")
        report = prepare_mix(args.repo, args.gold, args.g1, args.g2, args.output)
    print(
        json.dumps(
            {
                k: report[k]
                for k in ["sources", "kinds", "g3_frozen", "launch_authorized"]
            }
        )
    )


if __name__ == "__main__":
    main()
