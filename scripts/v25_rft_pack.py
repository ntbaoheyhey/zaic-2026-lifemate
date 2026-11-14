"""Materialize rewarded R trajectories only after the combined measured gate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_trajectories import replay
from v20_prepare_g0 import whole_messages
from v20_train_core import render_trajectory
from v22_data import validate_sources
from v22_training import sha
from v23_synth_intake import call_only_render
from v25_card_training import render_row
from v25_r_gate import combine, verify_pool
from v25_r_rollouts import inference_rows
from v25_r_score import select_task, trajectory_length
from v25_sampling import rollout_seed, sampling_options
from v25_score_cards import verdict

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import score_calls
from lifemate.run_io import atomic_json
from lifemate.tool_cards import load_tool_cards


def load(path):
    return json.loads(Path(path).read_text())


def checked_gate(train_tasks, train_scores, synth_tasks, synth_scores, gate):
    pools = [
        verify_pool(train_tasks, train_scores),
        verify_pool(synth_tasks, synth_scores),
    ]
    report, selections = combine(pools)
    if (
        report != load(gate / "report.json")
        or selections != load(gate / "selections.json")
        or not report["training_authorized"]
    ):
        raise ValueError("Require the unchanged measured 300-fixable-task pass")
    return {p["pool"]: p for p in pools}, report


def cards_choice(kp1, path):
    report = load(kp1)
    gate = verdict(report["panels"])
    if (
        report["score_on"] != "Mac CPU"
        or report["gate"] != gate
        or gate["status"] != "COMPLETE"
    ):
        raise ValueError("Require the complete measured K-P1 decision")
    if gate["value"] == "fail":
        if path is not None:
            raise ValueError("K-P1 fail requires RFT without cards")
        return [], None
    if path is None:
        raise ValueError("K-P1 pass requires its pinned cards")
    spec = {"path": str(path), "sha256": report["cards_sha256"]}
    cards = load_tool_cards(spec)
    if not cards:
        raise ValueError("The selected RFT cards must exist")
    return cards, report["cards_sha256"]


def sampled_artifacts(pool):
    """Read only trajectory files already hashed by the Mac scorer."""
    predictions, traces = {}, {}
    for name, pin in pool["report"]["artifacts_sha256"].items():
        path = Path(name)
        if sha(path) != pin:
            raise ValueError("Scored R artifact changed")
        for index in range(4):
            if path.name == f"rollout-{index}.jsonl":
                target = predictions
            elif path.name == f"rollout-{index}.traces.jsonl":
                target = traces
            else:
                continue
            for row in read_jsonl(path):
                key = (row["id"], index)
                if key in target:
                    raise ValueError("Duplicate scored rollout identity")
                target[key] = row
    return predictions, traces


def selected_messages(
    task,
    visible,
    label,
    group,
    selection,
    prediction,
    trace,
    catalog,
    env_factory,
    state_hash,
    initial_hash,
):
    """Replay executed calls; hidden state and generated prose never become input."""
    sid = task["id"]
    validate_sources(
        [{"id": sid, "parent_id": task["source_id"]}], [], final_all_data=True
    )
    if (
        task["pool"] not in {"train", "synth"}
        or visible["id"] != sid
        or label["id"] != sid
        or selection != select_task(task, group)
        or selection["status"] not in {"fixable", "all_fail"}
    ):
        raise ValueError("Only the measured selected task may enter RFT")
    gold = label["label"]
    if selection["status"] == "fixable":
        index = selection["rollout_index"]
        expected = {
            "index": index,
            "seed": rollout_seed(sid, index),
            **sampling_options(index),
        }
        if (
            prediction is None
            or trace is None
            or prediction["id"] != sid
            or trace["id"] != sid
            or trace.get("timed_out") is not False
            or trace.get("execution_error") is not False
            or trace.get("sampling") != expected
            or trace.get("sampling_requested") != expected
            or [e["executed"] for e in trace.get("trace", []) if "executed" in e]
            != prediction["tool_calls"]
            or len(prediction["tool_calls"]) != group[str(index)]["calls"]
            or trajectory_length(trace, prediction["tool_calls"])
            != group[str(index)]["trajectory_bytes"]
        ):
            raise ValueError("Rewarded trajectory differs from its scored execution")
        calls = prediction["tool_calls"]
    else:
        if prediction is not None or trace is not None:
            raise ValueError("All-fail tasks use gold, never a failed sample")
        calls = gold["tool_calls"]
    env = env_factory(sid)
    if env.get_state_hash() != initial_hash:
        raise ValueError("Initial R environment differs from its task pin")
    expected_state = copy.deepcopy(env.get_state())
    expected_state.update(copy.deepcopy(gold["final_state"]))
    # Label use ends at replay/scoring. make_input inside replay is the same
    # whitelist used by the parent's training renderer.
    trajectory = replay(
        {**visible, "label": {"tool_calls": calls}}, catalog, lambda _: env
    )
    final_hash = env.get_state_hash()
    if (
        final_hash != state_hash(expected_state)
        or score_calls(calls, gold["tool_calls"], catalog, True) != 1
        or (prediction is not None and final_hash != prediction["state_hash"])
    ):
        raise ValueError("Selected R target did not replay to full reward")
    messages, tools, first = whole_messages(trajectory, catalog)
    return {
        "id": sid,
        "parent_id": task["source_id"],
        "kind": "rewarded",
        "view": task["view"],
        "function_masked": False,
        "messages": messages,
        "tools": tools,
        "first_current_message": first,
        "rft_status": selection["status"],
        "rft_rollout_index": selection.get("rollout_index"),
    }


def render_weighted(row, selection, tokenizer, cards, pool):
    policy = "SYNTH" if pool == "synth" else "GOLD_ALL"
    original = (
        call_only_render(row, tokenizer, 16384)
        if pool == "synth"
        else render_trajectory(row["messages"], row["tools"], tokenizer)
    )
    reference = {"id": row["id"], "parent_id": row["parent_id"], **original}
    rendered, text = render_row(row, reference, tokenizer, cards, policy)
    messages, training = [], []
    for index in range(selection["repeats"]):
        identity = row["id"] + f":rft-{index}"
        messages.append({**row, "id": identity})
        training.append({**rendered, "id": identity})
    return messages, training, text


def prepare(
    train_tasks,
    train_scores,
    synth_tasks,
    synth_scores,
    gate,
    kp1,
    tokenizer_path,
    pool,
    output,
    cards_path=None,
):
    if output.exists():
        raise ValueError("RFT packs are immutable; use a fresh output")
    pools, gate_report = checked_gate(
        train_tasks, train_scores, synth_tasks, synth_scores, gate
    )
    cards, cards_sha = cards_choice(kp1, cards_path)
    checked = pools[pool]
    task_dir = train_tasks if pool == "train" else synth_tasks
    bundle = task_dir / "bundle"
    _, manifest = inference_rows(bundle, 0)
    if manifest["tasks"] != checked["tasks"]:
        raise ValueError("Visible R tasks differ from the scored pool")
    visible = {r["id"]: r for r in read_jsonl(bundle / "gold.jsonl")}
    labels = {r["id"]: r for r in read_jsonl(task_dir / "scoring.local.jsonl")}
    if set(visible) != set(labels):
        raise ValueError("Visible R tasks and local labels differ")
    predictions, traces = sampled_artifacts(checked)
    root = bundle / "data"
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    template_sha = hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
    # The official native template is independently pinned by the supervised pools.
    pack = load(
        Path(__file__).resolve().parents[1]
        / "outputs/handoff/v22/v25D-card-pools-v1/report.json"
    )
    if template_sha != pack["template_sha256"]:
        raise ValueError("RFT template differs from the parent's native renderer")
    output.mkdir(parents=True)
    counts, previews, selected_ids = Counter(), [], []
    with (
        (output / "messages.jsonl").open("x") as message_file,
        (output / "training.jsonl").open("x") as training_file,
    ):
        for task, selected in zip(checked["tasks"], checked["selections"], strict=True):
            if selected["status"] not in {"fixable", "all_fail"}:
                continue
            sid = task["id"]
            key = (sid, selected.get("rollout_index"))
            row = selected_messages(
                task,
                visible[sid],
                labels[sid],
                checked["outcomes"][sid],
                selected,
                predictions.get(key),
                traces.get(key),
                catalog,
                lambda source: runtime.ToolEnv("train", source, root=root),
                runtime.state_hash,
                manifest["initial_state_hashes"][sid],
            )
            messages, training, text = render_weighted(
                row, selected, tokenizer, cards, pool
            )
            for handle, values in ((message_file, messages), (training_file, training)):
                for value in values:
                    handle.write(
                        json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                        + "\n"
                    )
            selected_ids.append(selected)
            counts[selected["status"]] += 1
            counts["weighted_rows"] += len(training)
            if len(previews) < 5:
                previews.append({"id": sid, "rendered": text})
    atomic_json(output / "selections.json", selected_ids)
    atomic_json(output / "rendered-5.json", previews)
    report = {
        "status": "RFT_POOL_READY_FOR_MIX_AND_REVIEW",
        "pool": pool,
        "counts": dict(counts),
        "gate_sha256": sha(gate / "report.json"),
        "gate_fixable_tasks": gate_report["summary"]["fixable"],
        "K_P1_sha256": sha(kp1),
        "cards_sha256": cards_sha,
        "card_dropout": 0.3 if cards else None,
        "seed": 2026,
        "template_sha256": template_sha,
        "input_pins": checked["pins"],
        "files_sha256": {p.name: sha(p) for p in sorted(output.iterdir())},
        "training_authorized": False,
        "remaining": [
            "Combine both pools",
            "Mix 1:1 with normal F5syn rows",
            "Unchanged leak scan",
            "Five-row audit",
            "C data review",
        ],
        "scope": "Actual executed calls replayed on train or invented initial states; "
        "no hidden states, generated prose or failed samples in model inputs.",
    }
    atomic_json(output / "report.json", report)
    return {"pool": pool, "status": report["status"], **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "train-tasks",
        "train-scores",
        "synth-tasks",
        "synth-scores",
        "gate",
        "kp1",
        "tokenizer-path",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--pool", choices=("train", "synth"), required=True)
    parser.add_argument("--cards-path", type=Path)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
