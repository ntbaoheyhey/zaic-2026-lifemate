"""Pin train and invented R tasks; keep scoring labels in separate local files."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from v21_noise import CURRENT_PREFIX
from v22_training import sha
from v23_synth_hold import accepted_hold_assets, encoded
from v23_synth_intake import view_name
from v25_card_eval import validate_visible

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json


def noisy_visible(original, noisy):
    if noisy["parent_id"] != original["id"] or noisy.get("function_masked"):
        raise ValueError("Require the same-source unmasked cross-fit view")
    result = {
        k: copy.deepcopy(original[k])
        for k in ("id", "context", "history", "audio_text")
    }
    turns = [t for t in result["history"] if t["role"] == "user"] + [result]
    texts = [m["content"] for m in noisy["messages"] if m["role"] == "user"]
    if len(turns) != len(texts) or not texts[-1].startswith(CURRENT_PREFIX):
        raise ValueError("Cross-fit user turns do not align")
    texts[-1] = texts[-1][len(CURRENT_PREFIX) :]
    for turn, text in zip(turns, texts, strict=True):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("No gold fallback for missing noisy speech")
        turn.pop("audio", None)
        turn["audio_text"] = text
    validate_visible([result])
    return result


def synthetic_view(row):
    """Replay unchanged labels while showing the accepted view's actual speech."""
    result = copy.deepcopy(row)
    fixture = result["validation_row"]
    visible = noisy_visible({**fixture, "id": row["parent_id"]}, row)
    fixture.update({k: visible[k] for k in ("history", "audio_text")})
    return result


def quality_eligible(row, excluded):
    identities = (row["id"], row["parent_id"])
    if any(s.startswith(("public_", "private_")) for s in identities):
        raise ValueError("Test sources cannot enter synthetic R sampling")
    return not any(s in excluded for s in identities)


def write_bundle(output, files, labels, tasks, hashes, source_pins, kind):
    if output.exists():
        raise ValueError("Preserve the existing R task bundle")
    ids = [t["id"] for t in tasks]
    if len(ids) != len(set(ids)) or set(ids) != set(hashes):
        raise ValueError("Task, label and environment identities differ")
    if {r["id"] for r in labels} != set(ids):
        raise ValueError("Every task needs a local scoring label")
    if any("scoring" in name for name in files):
        raise ValueError("Scoring labels cannot enter visible assets")
    from v22_jobs import digest

    manifest = {
        "ids": ids,
        "tasks": tasks,
        "kind": kind,
        "initial_state_hashes": hashes,
        "files_sha256": {name: digest(raw) for name, raw in files.items()},
        "source_pins": source_pins,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "rollouts_per_task": 4,
    }
    for name, raw in files.items():
        path = output / "bundle" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    atomic_json(output / "bundle/manifest.json", manifest)
    (output / "scoring.local.jsonl").write_bytes(b"".join(encoded(r) for r in labels))
    report = {
        "kind": kind,
        "tasks": len(ids),
        "source_count": len({t["source_id"] for t in tasks}),
        "views": dict(Counter(t["view"] for t in tasks)),
        "known_hard_tasks": sum(t.get("known_hard", False) for t in tasks),
        "manifest_sha256": sha(output / "bundle/manifest.json"),
        "scoring_sha256": sha(output / "scoring.local.jsonl"),
        "source_pins": source_pins,
        "test_sources": 0,
    }
    atomic_json(output / "receipt.json", report)
    return report


def train(repo, root, output):
    bus = repo / "outputs/handoff/v22"
    pack = json.loads((bus / "v25D-card-pools-v1/report.json").read_text())
    record = pack["pools"]["NOISY_ALL"]
    path = repo / record["source_messages"]
    review = json.loads((bus / "C2D.json").read_text())["data_review"]
    if sha(path) != record["source_messages_sha256"] or review["verdict"] != "pass":
        raise ValueError("Require C-cleared original cross-fit train speech")
    audit = repo / review["noise_provenance"]
    proof = json.loads(audit.read_text())
    if not proof["folds_disjoint"] or proof["noisy_messages_sha256"] != sha(path):
        raise ValueError("Cross-fit ancestry differs from the reviewed train pack")
    rows = read_jsonl(root / "train/train.jsonl")
    noisy = {r["parent_id"]: r for r in read_jsonl(path)}
    if len(rows) != 1545 or set(noisy) != {r["id"] for r in rows}:
        raise ValueError("R samples every official train source in both views")
    runtime = load_runtime(root, "train")
    files = {
        "data/train/train_tools_catalog.json": (
            root / "train/train_tools_catalog.json"
        ).read_bytes()
    }
    for p in (root / "train/zaic_tools").rglob("*.py"):
        files[
            "data/train/zaic_tools/"
            + p.relative_to(root / "train/zaic_tools").as_posix()
        ] = p.read_bytes()
    visible, labels, tasks, hashes = [], [], [], {}
    for row in rows:
        sid = row["id"]
        if not sid.startswith("train_"):
            raise ValueError("Official train identities required")
        initial = (root / "train/train_environment" / sid / "state.json").read_bytes()
        state_hash = runtime.ToolEnv("train", sid, root=root).get_state_hash()
        for view in ("noisy", "gold"):
            item = (
                noisy_visible(row, noisy[sid])
                if view == "noisy"
                else {
                    k: copy.deepcopy(row[k])
                    for k in ("id", "context", "history", "audio_text")
                }
            )
            ident = sid + ":r-" + view
            item["id"] = ident
            validate_visible([item])
            visible.append(item)
            labels.append(
                {"id": ident, "label": row["label"], "history": bool(row["history"])}
            )
            tasks.append(
                {
                    "id": ident,
                    "source_id": sid,
                    "view": view,
                    "pool": "train",
                    "known_hard": False,
                }
            )
            hashes[ident] = state_hash
            files[f"data/train/train_environment/{ident}/state.json"] = initial
    files["gold.jsonl"] = b"".join(encoded(r) for r in visible)
    return write_bundle(
        output,
        files,
        labels,
        tasks,
        hashes,
        {
            "train": sha(root / "train/train.jsonl"),
            "noise": sha(path),
            "noise_provenance": sha(audit),
        },
        "train",
    )


def select_synthetic(clean, hard_ids, count=3000):
    by_id = {r["id"]: r for r in clean}
    if (
        len(by_id) != len(clean)
        or not hard_ids <= by_id.keys()
        or len(hard_ids) > count
    ):
        raise ValueError(
            "Require distinct accepted sources including all measured failures"
        )
    selected = [by_id[sid] for sid in sorted(hard_ids)]
    groups = defaultdict(list)
    for row in clean:
        if row["id"] not in hard_ids:
            groups[row["validation_row"]["meta"]["target_tool"]].append(row)
    counts = Counter(r["validation_row"]["meta"]["target_tool"] for r in selected)
    for values in groups.values():
        values.sort(key=lambda r: r["id"], reverse=True)
    while len(selected) < count:
        available = [name for name, values in groups.items() if values]
        if not available:
            raise ValueError("Insufficient accepted synthetic sources")
        name = min(available, key=lambda n: (counts[n], n))
        selected.append(groups[name].pop())
        counts[name] += 1
    return selected


def synth(repo, output):
    bus = repo / "outputs/handoff/v22"
    mining = repo / "work/v24a/mining"
    manifest = json.loads((mining / "manifest.json").read_text())
    request = json.loads((bus / "A2C.json").read_text())["hard_example_run"]
    hard = json.loads((bus / "C2D.json").read_text())["hard_examples"]
    exclusions = json.loads((bus / "C2A.json").read_text()).get(
        "synth_quality_exclusions", {}
    )
    excluded = set(exclusions.get("row_ids", []))
    if (
        sha(mining / "manifest.json") != request["manifest_sha256"]
        or sha(repo / hard["path"]) != hard["sha256"]
        or hard["leak_check"] != "pass"
    ):
        raise ValueError("Require C's current measured hard-example pack")
    clean = []
    for shard in manifest["shards"]:
        values = read_jsonl(mining / f"p{shard['index']}" / "sources.jsonl")
        if [r["id"] for r in values] != shard["ids"]:
            raise ValueError("Mining source order changed")
        clean.extend(r for r in values if quality_eligible(r, excluded))
    hard_rows = read_jsonl(repo / hard["path"])
    hard_ids = {r["id"] for r in hard_rows}
    indexed = {r["id"]: r for r in clean}
    if any(indexed.get(r["id"]) != r for r in hard_rows):
        raise ValueError("Hard labels must be unchanged original synthetic rows")
    selected = select_synthetic(clean, hard_ids)
    parents = {r["parent_id"] for r in selected}
    data = json.loads((bus / "datasets.json").read_text())
    noisy, batch_pins, removed_noise = {}, {}, []
    selected_by_id = {r["id"]: r for r in selected}
    matched = set()
    for batch in data["synth_batches"]:
        path = repo / batch["messages"]
        if (
            sha(path) != batch["files_sha256"][path.name]
            or batch["status"] != "AS1_PASS"
        ):
            raise ValueError("Original accepted synthetic messages changed")
        batch_pins[batch["batch"]] = sha(path)
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row["id"] in selected_by_id:
                    if row != selected_by_id[row["id"]]:
                        raise ValueError(
                            "Selected clean row changed from its accepted batch"
                        )
                    matched.add(row["id"])
                if row["parent_id"] in parents and view_name(row) != "clean":
                    if not quality_eligible(row, excluded):
                        removed_noise.append(row["id"])
                        continue
                    if row["parent_id"] in noisy:
                        raise ValueError("Ambiguous synthetic noise view")
                    noisy[row["parent_id"]] = row
    if matched != selected_by_id.keys():
        raise ValueError("Unpinned synthetic task")
    variants, tasks = [], []
    for row in selected:
        candidates = [row] + (
            [noisy[row["parent_id"]]] if row["parent_id"] in noisy else []
        )
        for variant in candidates:
            variants.append(synthetic_view(variant))
            meta = variant["validation_row"]["meta"]
            tasks.append(
                {
                    "id": variant["id"],
                    "source_id": row["parent_id"],
                    "view": view_name(variant),
                    "pool": "synth",
                    "app": meta["app"],
                    "tool": meta["target_tool"],
                    "known_hard": row["id"] in hard_ids,
                }
            )
    assets = accepted_hold_assets(repo, variants)
    files = {n.removeprefix("synth-hold/"): raw for n, raw in assets.items()}
    local = [json.loads(line) for line in files.pop("scoring.jsonl").splitlines()]
    original_manifest = json.loads(files.pop("manifest.json"))
    return write_bundle(
        output,
        files,
        local,
        tasks,
        original_manifest["initial_state_hashes"],
        {
            "hard_examples": hard["sha256"],
            "mining_manifest": sha(mining / "manifest.json"),
            "batches": batch_pins,
            "quality_exclusions_sha256": hashlib.sha256(
                encoded(exclusions)
            ).hexdigest(),
            "excluded_noise_ids": sorted(removed_noise),
            "speech_source": "Accepted messages for every user turn, in both views",
        },
        "synth",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("train", "synth"))
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--root", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = vars(p.parse_args())
    kind = args.pop("kind")
    if kind == "synth":
        args.pop("root")
    print(json.dumps((train if kind == "train" else synth)(**args)))


if __name__ == "__main__":
    main()
