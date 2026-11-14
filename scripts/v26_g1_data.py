"""Execute train-only G1 trajectories using D's hash-pinned controller format."""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from collections import Counter
from pathlib import Path

from build_trajectories import allowed_specs
from v20_train_core import render_trajectory
from v26_g1_errors import read_rows, sha
from v26_g1_seeds import content_hash, free_text_fields, inventory_ids, user_turns

from lifemate import calendar_reference
from lifemate.data import load_runtime, make_input, tools_from_catalog
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json


def load_contract(repo, path):
    contract = json.loads(Path(path).read_text())
    formats = [contract[k] for k in ("recovery_format", "date_table_format")]
    if any(f.get("status") != "FROZEN_FORMAT_V1" for f in formats):
        raise ValueError("D must publish both frozen formats")
    if len({(f["source"], f["source_sha256"], f["version"]) for f in formats}) != 1:
        raise ValueError("D formats must share the same pinned implementation")
    source = Path(repo) / formats[0]["source"]
    if sha(source) != formats[0]["source_sha256"]:
        raise ValueError("D controller source differs from its published hash")
    dependency = source.with_name("calendar_reference.py")
    if sha(dependency) != sha(calendar_reference.__file__):
        raise ValueError(
            "D calendar dependency differs from the imported implementation"
        )
    spec = importlib.util.spec_from_file_location(
        "lifemate._g1_pinned_controller", source
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.FORMAT_VERSION != formats[0]["version"]:
        raise ValueError("D format version changed")
    return module, {
        "contract_sha256": sha(path),
        "source_sha256": sha(source),
        "calendar_dependency_sha256": sha(dependency),
        "version": module.FORMAT_VERSION,
    }


def checked_variant(
    row, catalog, env_factory, controller, index, first_action, selected, *, recover
):
    """Execute prefix, changed read, conditional recovery and gold continuation."""
    if not selected:
        raise ValueError("no_gold_list_choice")
    env = env_factory(row["id"])
    expected = copy.deepcopy(env.get_state())
    expected.update(copy.deepcopy(row["label"]["final_state"]))
    item = make_input(row, "train")
    allowed = {spec["name"] for spec in allowed_specs(item, catalog)}
    steps = []

    def call(action, recovery=False):
        if len(steps) >= 10:
            raise ValueError("controller_call_budget")
        name, arguments = action["name"], action.get("arguments", {})
        if name not in allowed or not env.validate(name, arguments)["ok"]:
            raise ValueError("kit_schema_rejected")
        result = copy.deepcopy(env.call(name, copy.deepcopy(arguments)))
        steps.append(
            {"action": copy.deepcopy(action), "result": result, "recovery": recovery}
        )
        return result

    for i, action in enumerate(row["label"]["tool_calls"]):
        if i != index:
            call(action)
            continue
        result = call(first_action)
        if recover and controller.empty_read_result(result):
            for candidate in controller.recovery_candidates(
                first_action, result, catalog, allowed
            ):
                if not controller.empty_read_result(result):
                    break
                result = call(candidate["action"], recovery=True)
        if not set(selected) <= set(inventory_ids(result)):
            raise ValueError("gold_choice_not_in_real_inventory")
    actual = env.get_state()
    if content_hash(actual) != content_hash(expected):
        raise ValueError("final_state_differs_from_gold")
    if env.get_tool_calls() != [step["action"] for step in steps]:
        raise ValueError("actual_call_log_differs")
    return {
        "id": row["id"],
        "item": item,
        "steps": steps,
        "state_receipt": {
            "expected_final_sha256": content_hash(expected),
            "actual_final_sha256": content_hash(actual),
            "actual_calls_sha256": content_hash(env.get_tool_calls()),
            "real_toolenv": True,
        },
    }


def serialize(trajectory, catalog, controller):
    messages = build_messages(trajectory["item"], partial_capability_prompt=True)
    first = len(messages)
    for index, step in enumerate(trajectory["steps"]):
        prefix = "recovery" if step.get("recovery") else "call"
        pair = controller.recovery_messages(
            step["action"], step["result"], f"{prefix}_{index}_0"
        )
        if step["action"]["name"] == "sys.ask_missing_info":
            if index != len(trajectory["steps"]) - 1:
                raise ValueError("calls_after_terminal_ask")
            messages.append(pair[0])
            break
        messages.extend(pair)
    else:
        messages.append({"role": "assistant", "content": ""})
    return {
        "id": trajectory["id"],
        "parent_id": trajectory["id"],
        "split": "train",
        "messages": messages,
        "tools": [
            {"type": "function", "function": spec}
            for spec in allowed_specs(trajectory["item"], catalog)
        ],
        "first_current_message": first,
        "function_masked": False,
        "state_receipt": trajectory["state_receipt"],
        "recovery_calls": sum(s.get("recovery", False) for s in trajectory["steps"]),
    }


def with_date_table(row, controller):
    result = copy.deepcopy(row)
    system = result["messages"][0]
    if system["role"] != "system" or "\nBẢNG NGÀY" in system["content"]:
        raise ValueError("unexpected_date_table_placement")
    context = json.loads(system["content"].split("CURRENT CONTEXT:\n", 1)[1])
    block = controller.render_date_table({"context": context})
    if not block:
        raise ValueError("missing_visible_date_context")
    system["content"] += block
    result.update(date_table_applied=True, training_ready=True)
    return result


def empty_action(action, catalog, controller):
    result = copy.deepcopy(action)
    arguments = result["arguments"]
    if action["name"] in controller._TRAVEL:
        for key in ("date", "type"):
            arguments.pop(key, None)
    else:
        fields = set(free_text_fields(action, catalog)) & set(controller._TEXT_FIELDS)
        if not fields or any(k == "id" or k.endswith("_id") for k in arguments):
            raise ValueError("no_recoverable_text_filter")
        for key in fields:
            arguments[key] = ""
    if result == action:
        raise ValueError("inventory_read_already_unfiltered")
    return result


def prepare(repo, root, seeds, replay, contract, tokenizer_path, output):
    from transformers import AutoTokenizer

    repo, root, seeds, replay, output = map(Path, (repo, root, seeds, replay, output))
    if output.exists():
        raise ValueError("Use a fresh output directory")
    controller, format_receipt = load_contract(repo, contract)
    seed_report = json.loads((seeds / "seed-report.json").read_text())
    if (
        sha(root / "train/train.jsonl")
        != seed_report["inputs_sha256"]["train/train.jsonl"]
    ):
        raise ValueError("Train source changed after A1")
    replay_report = json.loads((replay / "replay-report.json").read_text())
    for folder, report in [(seeds, seed_report), (replay, replay_report)]:
        for filename, pin in report["files_sha256"].items():
            if sha(folder / filename) != pin:
                raise ValueError("Prepared seed/replay artifact changed")
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    import hashlib

    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != replay_report["template_sha256"]
    ):
        raise ValueError("Parent chat template changed")
    raw = {r["id"]: r for r in read_rows(root / "train/train.jsonl")}
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    env_factory = lambda sid: runtime.ToolEnv("train", sid, root=root)
    choices = read_rows(seeds / "T4-candidates.jsonl")
    selected = {
        (r["source_id"], r["call_index"]): r["gold_selected_ids"] for r in choices
    }
    pools = {
        "T1": [],
        "T2": read_rows(seeds / "T2-seeds.jsonl"),
        "T3": [],
        "T4": [],
        "F4_REPLAY": read_rows(replay / "F4-replay-messages.jsonl"),
    }
    dropped = []
    for candidate in read_rows(seeds / "T1-candidates.jsonl"):
        row = copy.deepcopy(raw[candidate["source_id"]])
        for turn in user_turns(row):
            if turn["audio"] == candidate["clip"]:
                turn["audio_text"] = candidate["corrupted_transcript"]
            elif turn["audio"] in candidate["context_transcripts"]:
                turn["audio_text"] = candidate["context_transcripts"][turn["audio"]]
        index = candidate["call_index"]
        action = copy.deepcopy(row["label"]["tool_calls"][index])
        action["arguments"][candidate["field"]] = controller.shorten_search_text(
            candidate["corrupted_query"]
        )
        try:
            if action == row["label"]["tool_calls"][index]:
                raise ValueError("shortening_removed_all_query_noise")
            trajectory = checked_variant(
                row,
                catalog,
                env_factory,
                controller,
                index,
                action,
                selected.get((row["id"], index), []),
                recover=True,
            )
            value = serialize(trajectory, catalog, controller)
            value.update(
                id="g1:T1:" + candidate["id"], kind="T1", noise_provenance=candidate
            )
            pools["T1"].append(value)
        except ValueError as error:
            dropped.append({"type": "T1", "id": candidate["id"], "reason": str(error)})
    for candidate in choices:
        row, index = raw[candidate["source_id"]], candidate["call_index"]
        try:
            action = empty_action(
                row["label"]["tool_calls"][index], catalog, controller
            )
            trajectory = checked_variant(
                row,
                catalog,
                env_factory,
                controller,
                index,
                action,
                candidate["gold_selected_ids"],
                recover=False,
            )
            value = serialize(trajectory, catalog, controller)
            value.update(id=f"g1:T4:{row['id']}:{index}", kind="T4")
            pools["T4"].append(value)
        except ValueError as error:
            dropped.append(
                {"type": "T4", "id": f"{row['id']}:{index}", "reason": str(error)}
            )
    dates = {r["source_id"] for r in read_rows(seeds / "T3-relative-dates.jsonl")}
    for row in read_rows(seeds / "gold-replays.jsonl"):
        if row["parent_id"] in dates:
            pools["T3"].append(
                {
                    **row,
                    "id": row["id"] + ":T3-relative",
                    "kind": "T3",
                    "oversampling": "one additional gold copy beside F4 replay",
                }
            )
    output.mkdir(parents=True)
    report = {
        "status": "POOL_BUILDING",
        "training_ready": False,
        "C_GO": False,
        "formats": format_receipt,
        "seed_report_sha256": sha(seeds / "seed-report.json"),
        "replay_report_sha256": sha(replay / "replay-report.json"),
        "pools": {},
        "public_or_private_test_inputs": 0,
        "template_sha256": replay_report["template_sha256"],
    }
    for name, rows in pools.items():
        folder = output / name
        folder.mkdir()
        count, maximum = 0, 0
        with (
            (folder / "messages.jsonl").open("x") as messages,
            (folder / "training.jsonl").open("x") as training,
        ):
            for row in rows:
                try:
                    value = with_date_table(row, controller)
                    rendered = render_trajectory(
                        value["messages"], value["tools"], tokenizer
                    )
                    if len(rendered["input_ids"]) > 16384:
                        raise ValueError("context_over_16384")
                except ValueError as error:
                    dropped.append(
                        {"type": name, "id": row["id"], "reason": str(error)}
                    )
                    continue
                value["kind"] = name if name != "F4_REPLAY" else value["kind"]
                messages.write(json.dumps(value, ensure_ascii=False) + "\n")
                target = {
                    k: value[k] for k in ("id", "parent_id", "kind", "function_masked")
                }
                target.update(
                    {k: rendered[k] for k in ("input_ids", "labels", "spans")}
                )
                training.write(json.dumps(target, separators=(",", ":")) + "\n")
                count += 1
                maximum = max(maximum, len(rendered["input_ids"]))
        report["pools"][name] = {
            "rows": count,
            "max_tokens": maximum,
            "messages_sha256": sha(folder / "messages.jsonl"),
            "training_sha256": sha(folder / "training.jsonl"),
            "date_table": True,
            "assistant_only_mask": True,
        }
        atomic_json(output / "progress.json", report)
        print(json.dumps({"pool": name, **report["pools"][name]}), flush=True)
    with (output / "dropped.jsonl").open("x") as stream:
        for row in dropped:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    report.update(
        status="POOLS_RENDERED_WAIT_ARM_PACK_AND_C",
        training_ready=False,
        dropped_counts=dict(Counter(r["type"] + ":" + r["reason"] for r in dropped)),
        T1_target=1500,
        T1_shortfall=max(0, 1500 - report["pools"]["T1"]["rows"]),
        dropped_sha256=sha(output / "dropped.jsonl"),
        remaining=[
            "Bind exact arm mixes and parent/pilot config",
            "C independent leak GO before launch",
        ],
    )
    atomic_json(output / "data-report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "seeds", "replay", "contract", "tokenizer", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    prepare(
        args.repo,
        args.root,
        args.seeds,
        args.replay,
        args.contract,
        args.tokenizer,
        args.output,
    )


if __name__ == "__main__":
    main()
