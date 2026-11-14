"""Independently reconstruct immutable sampling tasks from permitted sources.

This verifies ancestry and local scoring labels, not sampled rewards or RFT.
It never reads evaluation requests, predictions or transcripts.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with Path(path).open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def inventory(bundle, manifest):
    actual = {
        p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file()
    }
    require(
        actual == set(manifest["files_sha256"]) | {"manifest.json"},
        "Unpinned bundle file",
    )
    for name, pin in manifest["files_sha256"].items():
        p = (bundle / name).resolve()
        require(p.is_relative_to(bundle.resolve()), "Escaped bundle path")
        require(sha(p) == pin, "Bundle file pin changed: " + name)
        require(
            name == "gold.jsonl" or name.startswith("data/train/"),
            "Unexpected sampling asset",
        )
        require("scoring" not in name, "Scoring asset inside sampling bundle")


def train_visible(original, noisy, identity, view, prefix):
    result = copy.deepcopy(
        {k: original[k] for k in ("id", "context", "history", "audio_text")}
    )
    require(view in {"gold", "noisy"}, "Unknown train view")
    if view == "noisy":
        require(
            noisy["parent_id"] == original["id"] and not noisy.get("function_masked"),
            "Noise ancestry differs",
        )
        texts = [m["content"] for m in noisy["messages"] if m["role"] == "user"]
        turns = [t for t in result["history"] if t["role"] == "user"] + [result]
        require(
            len(texts) == len(turns) and texts[-1].startswith(prefix),
            "Speech turn alignment differs",
        )
        for turn, text in zip(
            turns, [*texts[:-1], texts[-1][len(prefix) :]], strict=True
        ):
            require(isinstance(text, str) and text.strip(), "Missing speech")
            turn.pop("audio", None)
            turn["audio_text"] = text
    result["id"] = identity
    return result


def requested_synthetic_view(visible, messages, prefix):
    result = copy.deepcopy(visible)
    spoken = [m["content"] for m in messages if m["role"] == "user"]
    turns = [t for t in result["history"] if t["role"] == "user"] + [result]
    require(
        len(spoken) == len(turns) and spoken[-1].startswith(prefix),
        "Accepted synthetic turn alignment differs",
    )
    for turn, text in zip(
        turns, [*spoken[:-1], spoken[-1][len(prefix) :]], strict=True
    ):
        require(isinstance(text, str) and text.strip(), "Missing synthetic speech")
        turn.pop("audio_text_asr", None)
        turn["audio_text"] = text
    return result


def reconstruct_synthetic_view(actual, clean, messages, view, prefix):
    """Accept exact permitted speech only; diagnose legacy clean-as-noisy rows."""
    require(view in {"clean", "noisy"}, "Unknown synthetic view")
    wanted = (
        requested_synthetic_view(clean, messages, prefix) if view == "noisy" else clean
    )
    if actual == wanted:
        return wanted, wanted
    require(
        view == "noisy" and actual == clean,
        "Synthetic speech is not an exact permitted source view",
    )
    return clean, wanted


def choose_audit(tasks, visible, labels, kind):
    ranked = sorted(
        tasks,
        key=lambda t: hashlib.sha256(("C26-R-2026:" + t["id"]).encode()).hexdigest(),
    )
    chosen = []
    if kind == "train":
        for view in ("gold", "noisy"):
            for category in ("empty", "ask", "history", "action"):
                for task in ranked:
                    sid = task["id"]
                    calls = labels[sid]["label"]["tool_calls"]
                    match = {
                        "empty": not calls,
                        "ask": any(c["name"] == "sys.ask_missing_info" for c in calls),
                        "history": bool(visible[sid]["history"]),
                        "action": bool(calls),
                    }[category]
                    if task["view"] == view and match and task not in chosen:
                        chosen.append(task)
                        break
    else:
        for index, app in enumerate(sorted({t["app"] for t in tasks})):
            view = "clean" if index % 2 else "noisy"
            candidates = [t for t in ranked if t["app"] == app and t["view"] == view]
            chosen.append(candidates[0])
        chosen.append(
            next(
                t
                for t in ranked
                if t not in chosen and not labels[t["id"]]["label"]["tool_calls"]
            )
        )
    return chosen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("train", "synth"))
    for name in ("repo", "data-root", "tasks", "output", "manifest-sha256"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    repo, root, tasks, out = map(
        Path, (args.repo, args.data_root, args.tasks, args.output)
    )
    bus = repo / "outputs/handoff/v22"
    source = tasks / args.kind
    bundle = source / "bundle"
    require(
        sha(bundle / "manifest.json") == args.manifest_sha256,
        "Request manifest pin changed",
    )
    manifest = json.loads((bundle / "manifest.json").read_text())
    receipt = json.loads((source / "receipt.json").read_text())
    require(
        receipt["manifest_sha256"] == args.manifest_sha256, "Receipt manifest differs"
    )
    require(
        sha(source / "scoring.local.jsonl") == receipt["scoring_sha256"],
        "Scoring label pin changed",
    )
    inventory(bundle, manifest)
    visible = {r["id"]: r for r in rows(bundle / "gold.jsonl")}
    labels = {r["id"]: r for r in rows(source / "scoring.local.jsonl")}
    require(
        list(visible) == manifest["ids"] == list(labels),
        "Task order or identities differ",
    )
    require(
        len(manifest["ids"]) == len(set(manifest["ids"])) == receipt["tasks"],
        "Task count differs",
    )
    require(
        [t["id"] for t in manifest["tasks"]] == manifest["ids"], "Task metadata differs"
    )
    require(
        set(manifest["initial_state_hashes"]) == set(visible),
        "Initial hash identities differ",
    )
    require(
        all(
            set(r) == {"id", "context", "history", "audio_text"}
            for r in visible.values()
        ),
        "Hidden sample fields",
    )
    require(
        manifest["evaluation_labels_uploaded"] is False
        and manifest["final_states_uploaded"] is False,
        "Label upload claimed",
    )
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(repo / "src"), str(repo / "scripts")]
    from lifemate.data import load_runtime

    origins, held = {}, set()
    excluded_overlap = []
    pins = manifest["source_pins"]
    if args.kind == "train":
        from v21_noise import CURRENT_PREFIX

        original = {r["id"]: r for r in rows(root / "train/train.jsonl")}
        require(sha(root / "train/train.jsonl") == pins["train"], "Train pin changed")
        pool = json.loads((bus / "v25D-card-pools-v1/report.json").read_text())[
            "pools"
        ]["NOISY_ALL"]
        noise_path = repo / pool["source_messages"]
        proof_path = bus / "C/d-reviews/pools-v1/noise-provenance.json"
        require(
            sha(noise_path) == pins["noise"] == pool["source_messages_sha256"],
            "Noise pin changed",
        )
        require(sha(proof_path) == pins["noise_provenance"], "Noise proof pin changed")
        proof = json.loads(proof_path.read_text())
        require(
            proof["folds_disjoint"]
            and proof["all_5036_transcripts_match_original_fold_outputs"],
            "Unverified speech ancestry",
        )
        noise = {r["parent_id"]: r for r in rows(noise_path)}
        runtime = load_runtime(root, "train")
        runtime_path = root / "train/zaic_tools"
        catalog = json.loads((root / "train/train_tools_catalog.json").read_text())
        require(
            {t["source_id"] for t in manifest["tasks"]} == set(original),
            "Train source coverage differs",
        )
    else:
        handoff = json.loads((bus / "C2A.json").read_text())
        data = json.loads((bus / "datasets.json").read_text())
        accepted = {b["batch"]: b for b in handoff["synth_batches"]}
        prepared = {b["batch"]: b for b in data["synth_batches"]}
        for batch, pin in pins["batches"].items():
            b = accepted[batch]
            require(
                b["leak_check"] == "pass" and sha(repo / b["path"]) == b["sha256"],
                "Accepted batch changed",
            )
            require(
                sha(repo / prepared[batch]["messages"]) == pin, "Prepared batch changed"
            )
            for r in rows(repo / b["path"]):
                if r["id"] in visible:
                    require(r["id"] not in origins, "Repeated accepted identity")
                    origins[r["id"]] = r
            require(
                sha(repo / b["hold_path"]) == b["hold_sha256"], "Holdout pin changed"
            )
            held.update(r["parent_id"] for r in rows(repo / b["hold_path"]))
        require(set(origins) == set(visible), "Task absent from accepted sources")
        mining_path = repo / "work/v24a/mining/manifest.json"
        require(sha(mining_path) == pins["mining_manifest"], "Mining manifest changed")
        mining = json.loads(mining_path.read_text())
        mined = {sid for part in mining["shards"] for sid in part["ids"]}
        require(
            {t["source_id"] for t in manifest["tasks"]} <= mined,
            "Unmined source selected",
        )
        hard_files = [
            f
            for f in (bus / "C/hard-examples").glob("*/hard-examples.jsonl")
            if sha(f) == pins["hard_examples"]
        ]
        require(bool(hard_files), "Missing pinned prior hard pack")
        hard = {r["id"] for r in rows(hard_files[0])}
        require(hard <= set(visible), "Pinned hard source missing")
        require(
            all(t["known_hard"] == (t["source_id"] in hard) for t in manifest["tasks"]),
            "Incorrect measured-hard flag",
        )
        require(
            not held & {t["source_id"] for t in manifest["tasks"]},
            "Synthetic holdout overlap",
        )
        excluded = set(handoff.get("synth_quality_exclusions", {}).get("row_ids", []))
        excluded_overlap = sorted(excluded & set(visible))
        pack = bus / "synth/pack-v1"
        pin = handoff["pack_v1"]
        require(sha(repo / pin["path"]) == pin["sha256"], "Runtime archive changed")
        with zipfile.ZipFile(repo / pin["path"]) as archive:
            for name in archive.namelist():
                if (
                    name == "tools/all_tools.json"
                    or name.startswith("kit/zaic_tools/")
                    and name.endswith(".py")
                ):
                    require(
                        (pack / name).read_bytes() == archive.read(name),
                        "Runtime source changed",
                    )
        runtime = load_runtime(pack, "kit")
        runtime_path = pack / "kit/zaic_tools"
        catalog = json.loads((pack / "tools/all_tools.json").read_text())
    require(
        json.loads((bundle / "data/train/train_tools_catalog.json").read_text())
        == catalog,
        "Catalog differs",
    )
    for f in runtime_path.rglob("*.py"):
        require(
            (
                bundle / "data/train/zaic_tools" / f.relative_to(runtime_path)
            ).read_bytes()
            == f.read_bytes(),
            "Runtime payload differs",
        )
    selected = choose_audit(manifest["tasks"], visible, labels, args.kind)
    selected_ids = {t["id"] for t in selected}
    audit, calls_checked = [], 0
    view_mismatches = []
    reconstructed_bytes = hashlib.sha256()
    for task in manifest["tasks"]:
        sid, parent, view = task["id"], task["source_id"], task["view"]
        current = json.loads(
            (bundle / f"data/train/train_environment/{sid}/state.json").read_text()
        )
        if args.kind == "train":
            require(
                sid == parent + ":r-" + view and parent.startswith("train_"),
                "Unexpected train ancestry",
            )
            gold = original[parent]
            expect_visible = train_visible(
                gold, noise[parent], sid, view, CURRENT_PREFIX
            )
            expected_label = {
                "id": sid,
                "label": gold["label"],
                "history": bool(gold["history"]),
            }
            initial = json.loads(
                (root / f"train/train_environment/{parent}/state.json").read_text()
            )
        else:
            origin = origins[sid]
            require(
                origin["parent_id"] == parent and origin["view"] == view,
                "Synthetic ancestry differs",
            )
            fixture = origin["validation_row"]
            expect_visible = {
                "id": sid,
                **{k: fixture[k] for k in ("context", "history", "audio_text")},
            }
            expect_visible, wanted = reconstruct_synthetic_view(
                visible[sid],
                expect_visible,
                origin["messages"],
                view,
                "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n",
            )
            env = runtime.Session(sid, copy.deepcopy(fixture["environment"]), catalog)
            stage = fixture.get("meta", {}).get("environment_stage", "before_history")
            require(stage in {"before_history", "current"}, "Unknown fixture stage")
            if stage == "before_history":
                for turn in fixture["history"]:
                    for call in turn.get("tool_calls", []):
                        require(
                            env.call(call["name"], call["arguments"]).get("ok") is True,
                            "History replay failed",
                        )
            initial = copy.deepcopy(env.get_state())
            if "_meta" in fixture["environment"]:
                initial["_meta"] = copy.deepcopy(fixture["environment"]["_meta"])
            for call in fixture["label"]["tool_calls"]:
                require(
                    env.validate(call["name"], call["arguments"])["ok"],
                    "Synthetic schema failed",
                )
                require(
                    env.call(call["name"], call["arguments"]).get("ok") is True,
                    "Synthetic label replay failed",
                )
                calls_checked += 1
            require(
                env.get_state_hash() == fixture["state_hash_final"],
                "Synthetic final hash differs",
            )
            expected_label = {
                "id": sid,
                "label": {
                    "tool_calls": fixture["label"]["tool_calls"],
                    "final_state": env.get_state(),
                },
                "history": bool(fixture["history"]),
            }
        require(
            visible[sid] == expect_visible, "Visible reconstruction differs: " + sid
        )
        reconstructed_bytes.update(
            (
                json.dumps(expect_visible, ensure_ascii=False, sort_keys=True) + "\n"
            ).encode()
        )
        if args.kind == "synth" and view == "noisy" and visible[sid] != wanted:
            view_mismatches.append(
                {
                    "id": sid,
                    "source_id": parent,
                    "actual_visible_sha256": hashlib.sha256(
                        json.dumps(
                            visible[sid], sort_keys=True, ensure_ascii=False
                        ).encode()
                    ).hexdigest(),
                    "expected_visible_sha256": hashlib.sha256(
                        json.dumps(wanted, sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest(),
                    "current_text_differs": visible[sid]["audio_text"]
                    != wanted["audio_text"],
                    "history_differs": visible[sid]["history"] != wanted["history"],
                }
            )
        require(
            labels[sid] == expected_label,
            "Scoring label reconstruction differs: " + sid,
        )
        require(current == initial, "Initial state reconstruction differs: " + sid)
        env = runtime.Session(sid, copy.deepcopy(initial), catalog)
        require(
            env.get_state_hash() == manifest["initial_state_hashes"][sid],
            "Initial state hash differs",
        )
        if sid in selected_ids:
            checks = [
                env.validate(c["name"], c["arguments"])["ok"]
                for c in expected_label["label"]["tool_calls"]
            ]
            audit.append(
                {
                    **task,
                    "visible": visible[sid],
                    "calls": expected_label["label"]["tool_calls"],
                    "schema_valid": all(checks),
                    "source_exact": True,
                }
            )
    require(
        sha(bundle / "manifest.json") == args.manifest_sha256,
        "Manifest changed during review",
    )
    require(
        reconstructed_bytes.hexdigest() == sha(bundle / "gold.jsonl"),
        "Reconstructed serialization differs",
    )
    out.mkdir(parents=True, exist_ok=True)
    dump(out / (args.kind + "-audit-input.json"), audit)
    summary = {
        "status": "PASS_RECONSTRUCTION",
        "kind": args.kind,
        "tasks": len(visible),
        "sources": len({t["source_id"] for t in manifest["tasks"]}),
        "views": dict(Counter(t["view"] for t in manifest["tasks"])),
        "manifest_sha256": args.manifest_sha256,
        "scoring_sha256": receipt["scoring_sha256"],
        "bundle_files_verified": len(manifest["files_sha256"]),
        "visible_and_local_labels_exact": True,
        "initial_states_and_hashes_exact": True,
        "synthetic_calls_replayed": calls_checked,
        "synthetic_holdout_overlap": 0 if args.kind == "synth" else None,
        "audit_rows": len(audit),
        "audit_schema_pass": all(r["schema_valid"] for r in audit),
        "visible_reconstructed_sha256": reconstructed_bytes.hexdigest(),
        "quality_verdict": "fail" if view_mismatches or excluded_overlap else "pass",
        "requested_view_mismatches": len(view_mismatches),
        "excluded_task_count": len(excluded_overlap),
        "source_pins": pins,
    }
    dump(
        out / (args.kind + "-quality-findings.json"),
        {"view_mismatches": view_mismatches, "excluded_ids": excluded_overlap},
    )
    dump(out / (args.kind + "-verification.json"), summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "source_pins"}))


if __name__ == "__main__":
    main()
