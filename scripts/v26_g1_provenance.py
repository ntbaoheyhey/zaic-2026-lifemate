"""Re-execute unchanged F4 replay and bind every observation to its source."""

from __future__ import annotations

import argparse
import copy
import json
import tempfile
from collections import Counter
from pathlib import Path

from v22_data import history_mapping, replace_exact, replace_text, validate_sources
from v26_g1_errors import read_rows, sha
from v26_g1_seeds import content_hash
from v2010_prepare import unmask

from lifemate.data import load_runtime
from lifemate.run_io import atomic_json


def current_calls(row):
    return [
        copy.deepcopy(call["function"])
        for message in row["messages"][row["first_current_message"] :]
        for call in message.get("tool_calls", [])
    ]


def check_observations(row, env, expected_calls, expected_hash):
    calls = current_calls(row)
    if calls != expected_calls:
        raise ValueError("Replay targets differ from the original source gold")
    observed = {}
    for message in row["messages"][row["first_current_message"] :]:
        if message["role"] == "assistant":
            for call in message.get("tool_calls", []):
                action = call["function"]
                if not env.validate(action["name"], action["arguments"])["ok"]:
                    raise ValueError("Original replay target rejected by ToolEnv")
                result = copy.deepcopy(env.call(action["name"], action["arguments"]))
                if action["name"] != "sys.ask_missing_info":
                    observed[call["id"]] = (action["name"], result)
        elif message["role"] == "tool":
            name, result = observed.pop(message["tool_call_id"])
            if message["name"] != name or json.loads(message["content"]) != result:
                raise ValueError("Replayed observation differs from real ToolEnv")
    if observed or env.get_tool_calls() != calls:
        raise ValueError("Missing tool observation or actual call log mismatch")
    if env.get_state_hash() != expected_hash:
        raise ValueError("Replay complete final state differs from source gold")
    return {
        "actual_final_sha256": env.get_state_hash(),
        "expected_final_sha256": expected_hash,
        "calls_sha256": content_hash(calls),
    }


def transform_gold(original, initial, target, b6_outcomes):
    kind = target["kind"]
    if kind not in {"B1", "B6"}:
        return copy.deepcopy(original), copy.deepcopy(initial)
    if kind == "B6":
        mapping = b6_outcomes.get(target["id"], {}).get("renamed_ids")
        mapping = mapping if mapping is not None else history_mapping(original)
        return replace_exact(original, mapping), replace_exact(initial, mapping)
    expected, actual = original["label"]["tool_calls"], current_calls(target)
    if len(expected) != len(actual):
        raise ValueError("Augmentation changed the target call count")
    changes = set()
    for before, after in zip(expected, actual, strict=True):
        if before["name"] != after["name"]:
            raise ValueError("Augmentation changed a target tool")
        for key, value in before["arguments"].items():
            changed = after["arguments"].get(key)
            if value != changed:
                if not isinstance(value, str) or not isinstance(changed, str):
                    raise ValueError("B1 requires an existing string substitution")
                changes.add((value, changed))
    reconstructed = {}
    for old, new in changes:
        changed = replace_text(original, old, new)
        if changed["label"]["tool_calls"] == actual:
            state = replace_text(initial, old, new)
            reconstructed[content_hash([changed, state])] = (changed, state)
    if len(reconstructed) != 1:
        raise ValueError("B1 must be one consistent source string substitution")
    return next(iter(reconstructed.values()))


def verify(repo, root, replay, output, scope):
    repo, root, replay, output = map(Path, (repo, root, replay, output))
    if output.exists():
        raise ValueError("Preserve prior provenance audit; choose a fresh path")
    report = json.loads((replay / "replay-report.json").read_text())
    rows_path = replay / "F4-replay-messages.jsonl"
    if sha(rows_path) != report["files_sha256"][rows_path.name]:
        raise ValueError("Original F4 replay bytes changed")
    raw = {r["id"]: r for r in read_rows(root / "train/train.jsonl")}
    tasks_path = repo / "outputs/handoff/v20/g2-manifest-01/tasks.json"
    tasks = {r["id"]: r for r in json.loads(tasks_path.read_text())}
    manifest_path = repo / "outputs/handoff/v20/g2-accepted-assembly-04/manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if sha(tasks_path) != manifest["assets_sha256"][str(tasks_path.relative_to(repo))]:
        raise ValueError("Inherited invented-task manifest changed")
    b6_path = (
        repo / "outputs/handoff/v19/b6-history20-v193-01/augmentation-outcomes.json"
    )
    b6 = {r["id"]: r for r in json.loads(b6_path.read_text())}
    if scope not in {"train", "program"}:
        raise ValueError(
            "Audit train and invented program runtimes in separate processes"
        )
    runtime = load_runtime(root, "public_test" if scope == "program" else "train")
    output.mkdir(parents=True)
    receipts, failures, counts, inputs = [], [], Counter(), {}
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        (stage / "train").mkdir()
        for source in read_rows(rows_path):
            if (source["kind"] == "program") != (scope == "program"):
                continue
            validate_sources([source], [], final_all_data=True)
            row = unmask(source)
            try:
                if row["kind"] == "program":
                    task = tasks[row["parent_id"]]
                    if not task["training_eligible"] or not task["id"].startswith(
                        ("u2", "v20-")
                    ):
                        raise ValueError("Program source is not a pinned invented task")
                    initial = task["initial_state"]
                    calls, expected_hash = (
                        task["reference_calls"],
                        task["reference_hash"],
                    )
                    catalog = repo / task["catalog_path"]
                    if sha(catalog) != manifest["assets_sha256"][task["catalog_path"]]:
                        raise ValueError("Invented task catalog changed")
                    if task["runtime_panel"] != "public":
                        raise ValueError("Unexpected inherited program runtime")
                    inputs[task["catalog_path"]] = sha(catalog)
                    provenance = "original invented fixture; kit schemas/code only"
                else:
                    original = raw[row["parent_id"]]
                    state_path = (
                        root / "train/train_environment" / original["id"] / "state.json"
                    )
                    initial = json.loads(state_path.read_text())
                    changed, initial = transform_gold(original, initial, row, b6)
                    calls = changed["label"]["tool_calls"]
                    expected = copy.deepcopy(initial)
                    expected.update(copy.deepcopy(changed["label"]["final_state"]))
                    expected_hash = runtime.state_hash(expected)
                    catalog = root / "train/train_tools_catalog.json"
                    provenance = "labelled train source; original B1/B6 transformation where present"
                path = stage / "train/train_environment" / row["id"] / "state.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                atomic_json(path, initial)
                (stage / "train/train_tools_catalog.json").write_bytes(
                    catalog.read_bytes()
                )
                env = runtime.ToolEnv("train", row["id"], root=stage)
                receipt = check_observations(row, env, calls, expected_hash)
                receipts.append(
                    {
                        "id": source["id"],
                        "dataset": source["dataset"],
                        "kind": source["kind"],
                        "source": provenance,
                        **receipt,
                    }
                )
                counts[source["kind"]] += 1
            except (ValueError, KeyError) as error:
                failures.append(
                    {
                        "id": source["id"],
                        "dataset": source["dataset"],
                        "reason": str(error),
                    }
                )
    for name, values in [("receipts.jsonl", receipts), ("failures.jsonl", failures)]:
        (output / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in values)
        )
    result = {
        "status": "PASS_EXECUTION_COMPONENT" if not failures else "FAIL",
        "scope": scope,
        "rows": len(receipts) + len(failures),
        "passed": len(receipts),
        "failed": len(failures),
        "by_kind": dict(counts),
        "replay_sha256": sha(rows_path),
        "invented_tasks_sha256": sha(tasks_path),
        "assembly_manifest_sha256": sha(manifest_path),
        "train_labels_sha256": sha(root / "train/train.jsonl"),
        "catalog_pins": inputs,
        "receipts_sha256": sha(output / "receipts.jsonl"),
        "failures_sha256": sha(output / "failures.jsonl"),
        "public_or_private_test_sample_inputs": 0,
        "public_runtime_and_catalog_are_code_schema_only": True,
        "C_final_leak_GO_still_required": True,
    }
    atomic_json(output / "provenance-report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "replay", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--scope", choices=("train", "program"), required=True)
    args = parser.parse_args()
    result = verify(args.repo, args.root, args.replay, args.output, args.scope)
    print(json.dumps(result))
    if result["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
