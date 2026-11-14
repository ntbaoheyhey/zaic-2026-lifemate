"""Adapt C's pinned invented fixtures with witnessed train ASR errors only."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import tempfile
from collections import Counter
from pathlib import Path

from build_trajectories import replay
from v20_train_core import render_trajectory
from v26_g1_data import (
    checked_variant,
    empty_action,
    load_contract,
    serialize,
    with_date_table,
)
from v26_g1_errors import read_rows, sha
from v26_g1_seeds import (
    content_hash,
    list_choice_candidates,
    noise_candidates,
    user_turns,
)

from lifemate.data import load_runtime, tools_from_catalog
from lifemate.run_io import atomic_json


def pinned(repo, record):
    path = (Path(repo) / record["path"]).resolve()
    if not path.is_relative_to(Path(repo).resolve()) or sha(path) != record["sha256"]:
        raise ValueError("C source or receipt differs from its pinned bytes")
    return path


def sources(repo, response):
    index = response["g1f_existing_private_sources"]
    pinned(repo, {"path": index["report"], "sha256": index["report_sha256"]})
    excluded = set(response["synth_quality_exclusions"]["row_ids"])
    snapshot = index["quality_exclusion_snapshot"]
    if (
        len(excluded) != snapshot["count"]
        or hashlib.sha256("\n".join(sorted(excluded)).encode()).hexdigest()
        != snapshot["row_ids_sha256"]
    ):
        raise ValueError("C quality exclusions changed after the source index")
    seen = set()
    for batch in index["batches"]:
        paths = {
            key: pinned(repo, batch[key])
            for key in (
                "accepted_source",
                "source_receipt",
                "audit",
                "stage_receipt",
                "private_receipt",
                "private_intake_report",
            )
        }
        receipt = json.loads(paths["source_receipt"].read_text())
        hold_path = pinned(
            repo, {"path": receipt["hold_path"], "sha256": receipt["hold_sha256"]}
        )
        hold = {r.get("parent_id", r["id"]) for r in read_rows(hold_path)}
        rows = read_rows(paths["accepted_source"])
        if (
            len(rows) != batch["existing_rows"]
            or not batch["hold_excluded_and_parent_disjoint"]
        ):
            raise ValueError("C source count or hold separation changed")
        for line, row in enumerate(rows, 1):
            if (
                row["id"] in excluded
                or line in batch["excluded_lines"]
                or row.get("view") != "clean"
            ):
                continue
            parent = row["parent_id"]
            if parent in hold or parent in seen or row["id"] != parent:
                raise ValueError(
                    "Private source duplicates a parent or uses a held-out fixture"
                )
            seen.add(parent)
            fixture = row["validation_row"]
            if (
                fixture["id"] != parent
                or fixture["meta"].get("source") != "C"
                or not re.fullmatch(r"syn-c-c[0-9]+-[0-9]+", parent)
            ):
                raise ValueError("Require the preserved invented C fixture")
            yield (
                fixture,
                {
                    "batch": batch["batch"],
                    "source_line": line,
                    "source_path": batch["accepted_source"]["path"],
                    "source_sha256": batch["accepted_source"]["sha256"],
                    "private_receipt_sha256": batch["private_receipt"]["sha256"],
                    "fixture_sha256": content_hash(fixture),
                },
            )


def gold_fixture(fixture, runtime, catalog, stage):
    """Reopen actual ToolEnv after history; bind gold to C's saved state hash."""
    if fixture["meta"].get("environment_stage") != "before_history":
        raise ValueError("Require the declared before-history fixture")
    row = copy.deepcopy(fixture)
    sid = row["id"]
    path = Path(stage) / "train/train_environment" / sid / "state.json"
    atomic_json(path, row["environment"])
    env = runtime.ToolEnv("train", sid, root=stage)
    for turn in row.get("history", []):
        if turn["role"] != "assistant":
            continue
        results = []
        for action in turn.get("tool_calls", []):
            if not env.validate(action["name"], action["arguments"])["ok"]:
                raise ValueError("History call rejected by the unmodified kit")
            results.append(copy.deepcopy(env.call(action["name"], action["arguments"])))
        if results != turn.get("tool_results", []):
            raise ValueError("History observations differ from actual ToolEnv")
    current = copy.deepcopy(env.get_state())
    current["_meta"] = copy.deepcopy(row["environment"]["_meta"])
    atomic_json(path, current)
    env = runtime.ToolEnv("train", sid, root=stage)
    trajectory = replay(row, catalog, lambda _: env)
    if env.get_state_hash() != row["state_hash_final"]:
        raise ValueError("Official-kit gold hash differs from the pinned C fixture")
    if [step["result"] for step in trajectory["steps"]] != row["label"]["tool_results"]:
        raise ValueError("Gold observations differ from actual ToolEnv")
    row["label"]["final_state"] = copy.deepcopy(env.get_state())
    for index, turn in enumerate(user_turns(row)):
        turn["audio"] = f"invented:{sid}:turn:{index}"
    return row, trajectory


def variants(row, gold, catalog, runtime, stage, controller, errors):
    choices = {
        v["call_index"]: v["gold_selected_ids"]
        for v in list_choice_candidates(row, gold, catalog)
    }
    for noise in noise_candidates(row, catalog, errors):
        index = noise["call_index"]
        if index not in choices:
            continue
        changed = copy.deepcopy(row)
        for turn in user_turns(changed):
            if turn["audio"] == noise["clip"]:
                turn["audio_text"] = noise["corrupted_transcript"]
        for kind in ("T1", "T4"):
            try:
                action = copy.deepcopy(row["label"]["tool_calls"][index])
                if kind == "T1":
                    action["arguments"][noise["field"]] = (
                        controller.shorten_search_text(noise["corrupted_query"])
                    )
                    if action == row["label"]["tool_calls"][index]:
                        raise ValueError("shortening_removed_all_query_noise")
                else:
                    action = empty_action(action, catalog, controller)
                trajectory = checked_variant(
                    changed,
                    catalog,
                    lambda sid: runtime.ToolEnv("train", sid, root=stage),
                    controller,
                    index,
                    action,
                    choices[index],
                    recover=kind == "T1",
                )
                value = serialize(trajectory, catalog, controller)
                value.update(
                    id=f"g1f:{kind}:{noise['id']}", kind=kind, noise_provenance=noise
                )
                yield value, None
            except ValueError as error:
                yield None, {"source_id": row["id"], "type": kind, "reason": str(error)}


def prepare(repo, root, errors_dir, contract, tokenizer_path, output):
    from transformers import AutoTokenizer

    repo, root, errors_dir, output = map(Path, (repo, root, errors_dir, output))
    if output.exists():
        raise ValueError("Preserve previous private adaptation snapshots")
    response = json.loads((repo / "outputs/handoff/v22/C2A.json").read_text())
    source_rows = list(sources(repo, response))
    stats = json.loads((errors_dir / "error-stats.json").read_text())
    if sha(root / "train/train.jsonl") != stats["inputs_sha256"]["train/train.jsonl"]:
        raise ValueError("Original labelled train input changed")
    error_path = errors_dir / "error-table.jsonl"
    if sha(error_path) != stats["outputs_sha256"][error_path.name]:
        raise ValueError("The train-only ASR error table changed")
    train_ids = {r["id"] for r in read_rows(root / "train/train.jsonl")}
    errors = [
        (i, e)
        for i, e in enumerate(read_rows(error_path), 1)
        if "entity_errors" in e["classes"]
    ]
    if any(e["source_id"] not in train_ids for _, e in errors):
        raise ValueError("ASR donor is not a labelled train source")
    controller, formats = load_contract(repo, contract)
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    parent = json.loads(
        (repo / "outputs/handoff/v22/A/g1/data-v1/data-report.json").read_text()
    )
    template_pin = hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
    if template_pin != parent["template_sha256"]:
        raise ValueError("Private rows must retain the parent tokenizer template")
    # Only organizer schemas and runtime code are read from this split. No test
    # environment, audio, transcript, prediction, or sample record is opened.
    catalog = tools_from_catalog(root, "public_test")
    runtime = load_runtime(root, "public_test")
    catalog_path = root / "public_test/public_test_tools_catalog.json"
    output.mkdir(parents=True)
    counts, drops, verified, seen = Counter(), Counter(), 0, set()
    with (
        tempfile.TemporaryDirectory() as tmp,
        (output / "messages.jsonl").open("x") as ms,
        (output / "training.jsonl").open("x") as ts,
        (output / "dropped.jsonl").open("x") as ds,
    ):
        stage = Path(tmp)
        (stage / "train").mkdir()
        (stage / "train/train_tools_catalog.json").write_bytes(
            catalog_path.read_bytes()
        )
        for fixture, provenance in source_rows:
            try:
                row, gold = gold_fixture(fixture, runtime, catalog, stage)
                verified += 1
                for value, rejected in variants(
                    row, gold, catalog, runtime, stage, controller, errors
                ):
                    if rejected:
                        drops[rejected["type"] + ":" + rejected["reason"]] += 1
                        ds.write(json.dumps(rejected) + "\n")
                        continue
                    value = with_date_table(value, controller)
                    rendered = render_trajectory(
                        value["messages"], value["tools"], tokenizer
                    )
                    if len(rendered["input_ids"]) > 16384:
                        drops["context_over_16384"] += 1
                        continue
                    if value["id"] in seen:
                        raise ValueError("Duplicate adapted private identity")
                    seen.add(value["id"])
                    value.update(
                        source_provenance=provenance,
                        source_gold_hash=fixture["state_hash_final"],
                        source_origin="C-invented-private",
                        g1_pool="PRIVATE",
                    )
                    ms.write(
                        json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                        + "\n"
                    )
                    target = {
                        k: value[k]
                        for k in (
                            "id",
                            "parent_id",
                            "kind",
                            "function_masked",
                            "g1_pool",
                        )
                    }
                    target.update(
                        {k: rendered[k] for k in ("input_ids", "labels", "spans")}
                    )
                    ts.write(json.dumps(target, separators=(",", ":")) + "\n")
                    counts[value["kind"]] += 1
            except (ValueError, KeyError) as error:
                drops["source:" + str(error)] += 1
                ds.write(
                    json.dumps({"source_id": fixture["id"], "reason": str(error)})
                    + "\n"
                )
            if verified and verified % 100 == 0:
                print(
                    json.dumps({"gold_verified": verified, "rows": dict(counts)}),
                    flush=True,
                )
    report = {
        "status": "PRIVATE_POOL_PINNED_WAIT_PACK_AND_FINAL_C",
        "C_GO": False,
        "source_index_sha256": response["g1f_existing_private_sources"][
            "report_sha256"
        ],
        "source_rows_clean": len(source_rows),
        "source_gold_verified": verified,
        "error_table_sha256": sha(error_path),
        "formats": formats,
        "template_sha256": template_pin,
        "by_type": dict(counts),
        "rows": sum(counts.values()),
        "dropped_counts": dict(drops),
        "test_sample_inputs": 0,
        "runtime": "Unmodified organizer public-split code and schemas; C invented environments only",
        "runtime_files_sha256": {
            str(p.relative_to(root)): sha(p)
            for p in (root / "public_test/zaic_tools").rglob("*.py")
        },
        "catalog_sha256": sha(catalog_path),
        "files_sha256": {
            n: sha(output / n)
            for n in ("messages.jsonl", "training.jsonl", "dropped.jsonl")
        },
    }
    atomic_json(output / "private-report.json", report)
    return {
        k: report[k]
        for k in ("status", "source_gold_verified", "by_type", "rows", "dropped_counts")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "errors-dir", "contract", "tokenizer-path", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
