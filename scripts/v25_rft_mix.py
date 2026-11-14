"""Mix verified rewarded packs 1:1 with the pinned normal F5syn recipe."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from v22_data import validate_sources
from v22_training import epoch_rows, sha
from v25_rft_pack import cards_choice, checked_gate, load

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

NORMAL_POOLS = {"GOLD_ALL", "NOISY_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED", "SYNTH"}


def indexed(path):
    rows = list(read_jsonl(path))
    validate_sources(rows, [], final_all_data=True)
    result = {r["id"]: r for r in rows}
    if len(rows) != len(result):
        raise ValueError("Duplicate row identity in a pinned pool")
    return result


def reward_pool(directory, checked, gate_path, kp1, cards_sha, template_sha):
    report = load(directory / "report.json")
    if (
        report["status"] != "RFT_POOL_READY_FOR_MIX_AND_REVIEW"
        or report["pool"] != checked["pool"]
        or report["input_pins"] != checked["pins"]
        or report["gate_sha256"] != sha(gate_path / "report.json")
        or report["K_P1_sha256"] != sha(kp1)
        or report["cards_sha256"] != cards_sha
        or report["card_dropout"] != (0.3 if cards_sha else None)
        or report["template_sha256"] != template_sha
        or report["seed"] != 2026
        or report["training_authorized"] is not False
    ):
        raise ValueError("Rewarded pack differs from its measured gates or renderer")
    required = {
        "training.jsonl",
        "messages.jsonl",
        "selections.json",
        "rendered-5.json",
    }
    if set(report["files_sha256"]) != required:
        raise ValueError("Rewarded pack must pin every required artifact")
    for name, pin in report["files_sha256"].items():
        if sha(directory / name) != pin:
            raise ValueError("Rewarded pack artifact changed")
    selected = [
        r for r in checked["selections"] if r["status"] in {"fixable", "all_fail"}
    ]
    if load(directory / "selections.json") != selected:
        raise ValueError("Rewarded pack selection differs from measured rewards")
    messages, training = [
        indexed(directory / name) for name in ("messages.jsonl", "training.jsonl")
    ]
    tasks = {r["id"]: r for r in checked["tasks"]}
    expected, counts = {}, Counter()
    for selection in selected:
        task = tasks[selection["id"]]
        counts[selection["status"]] += 1
        counts["weighted_rows"] += selection["repeats"]
        for repeat in range(selection["repeats"]):
            expected[task["id"] + f":rft-{repeat}"] = (task, selection)
    if (
        set(messages) != set(expected)
        or set(training) != set(expected)
        or dict(counts) != report["counts"]
    ):
        raise ValueError("Rewarded pack omitted or added weighted targets")
    for identity, (task, selection) in expected.items():
        message, row = messages[identity], training[identity]
        if (
            message["parent_id"] != task["source_id"]
            or row["parent_id"] != task["source_id"]
            or message["rft_status"] != selection["status"]
            or message["rft_rollout_index"] != selection.get("rollout_index")
        ):
            raise ValueError("Rewarded pack ancestry or selected rollout changed")
    return [(messages[key], training[key], checked["pool"]) for key in expected]


def normal_pools(repo, directory, report_sha, cards_sha):
    if sha(directory / "report.json") != report_sha:
        raise ValueError("Normal F5syn report differs from its explicit pin")
    report = load(directory / "report.json")
    arm = report["recipe"]
    if (
        report["status"] != "PASS"
        or not report["natural_source_pins_match_F5syn"]
        or not report["target_tokens_unchanged"]
        or report["test_rows"] != 0
        or report["dropped_rows"] != 0
        or report["dropout"] != 0.3
        or report["dropout_seed"] != 2026
        or (cards_sha is not None and report["cards_sha256"] != cards_sha)
        or not arm["final_all_data"]
        or set(arm["datasets"]) != NORMAL_POOLS
        or set(report["pools"]) != NORMAL_POOLS
        or any(type(n) is not int or n <= 0 for n in arm["datasets"].values())
        or arm["datasets"]["SYNTH"] * 10 > sum(arm["datasets"].values()) * 3
    ):
        raise ValueError("Require the unchanged complete F5syn recipe and card policy")
    messages, pools, pins = {}, {}, {}
    for name, info in report["pools"].items():
        source = repo / info["source_messages"]
        if sha(source) != info["source_messages_sha256"]:
            raise ValueError("Normal source messages changed")
        messages[name] = indexed(source)
        if cards_sha:
            relative = Path(info["training"])
            if relative.name != str(relative):
                raise ValueError("Normal pool path must remain inside its pack")
            tokens, pin = directory / relative, info["training_sha256"]
        else:
            tokens, pin = (
                source.with_name("training.jsonl"),
                info["source_training_sha256"],
            )
        if sha(tokens) != pin:
            raise ValueError("Normal token pool changed")
        training = indexed(tokens)
        if (
            set(training) != set(messages[name])
            or len(training) != info["rows"]
            or arm["datasets"][name] > len(training)
            or any(
                training[key].get("parent_id") != messages[name][key].get("parent_id")
                for key in training
            )
        ):
            raise ValueError("Normal pool identity or ancestry changed")
        pools[name] = list(training.values())
        pins[name] = {
            "messages_sha256": info["source_messages_sha256"],
            "training_sha256": pin,
        }
    return arm, pools, messages, pins, report["template_sha256"]


def partial_counts(counts, size):
    """Round a final partial epoch, keeping normal synthetic rows at most 30%."""
    total = sum(counts.values())
    if not 0 < size <= total:
        raise ValueError("Partial normal epoch is outside the recipe budget")
    selected = {name: size * count // total for name, count in counts.items()}
    order = sorted(counts, key=lambda name: (-(size * counts[name] % total), name))
    for name in order:
        if sum(selected.values()) == size:
            break
        if selected[name] >= counts[name] or (
            name == "SYNTH" and (selected[name] + 1) * 10 > size * 3
        ):
            continue
        selected[name] += 1
    if sum(selected.values()) != size:
        raise ValueError("Cannot allocate a bounded normal partial epoch")
    return selected


def normal_rows(arm, pools, size):
    rows, epoch = [], 0
    total = sum(arm["datasets"].values())
    while len(rows) < size:
        current = copy.deepcopy(arm)
        current["datasets"] = partial_counts(
            arm["datasets"], min(size - len(rows), total)
        )
        rows.extend(epoch_rows(current, pools, epoch, set()))
        epoch += 1
    return rows


def paired_rows(rewarded, normal, normal_messages, seed=2026):
    """Every pair has one normal and one weighted RFT row, even at early stops."""
    if not rewarded or len(rewarded) != len(normal):
        raise ValueError("RFT and normal row counts must be equal and nonzero")
    rng = random.Random(seed)
    rewarded = list(rewarded)
    rng.shuffle(rewarded)
    for index, (reward, row) in enumerate(zip(rewarded, normal, strict=True)):
        message, training, pool = reward
        pair = [
            ("rewarded", pool, message, training),
            ("normal", row["dataset"], normal_messages[row["dataset"]][row["id"]], row),
        ]
        rng.shuffle(pair)
        for kind, pool, message, training in pair:
            identity = f"rftmix:{kind}:{index:08d}:" + training["id"]
            yield (
                {**message, "id": identity},
                {**training, "id": identity, "dataset": "RFT_MIX"},
                {
                    "id": identity,
                    "kind": kind,
                    "pool": pool,
                    "source_row_id": training["id"],
                },
            )


def prepare(
    repo,
    train_tasks,
    train_scores,
    synth_tasks,
    synth_scores,
    gate,
    kp1,
    train_pack,
    synth_pack,
    normal_pack,
    normal_report_sha256,
    tokenizer_path,
    output,
    cards_path=None,
):
    if output.exists():
        raise ValueError("Mixed RFT packs are immutable; use a fresh output")
    checked, gate_report = checked_gate(
        train_tasks, train_scores, synth_tasks, synth_scores, gate
    )
    _, cards_sha = cards_choice(kp1, cards_path)
    arm, pools, messages, pins, template_sha = normal_pools(
        repo, normal_pack, normal_report_sha256, cards_sha
    )
    rewarded = []
    for pool, directory in (("train", train_pack), ("synth", synth_pack)):
        rewarded.extend(
            reward_pool(directory, checked[pool], gate, kp1, cards_sha, template_sha)
        )
    if len(rewarded) != gate_report["weighted_rft_rows"]:
        raise ValueError("Combined weighted row count differs from the actual R gate")
    normal = normal_rows(arm, pools, len(rewarded))
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    if hashlib.sha256(tokenizer.chat_template.encode()).hexdigest() != template_sha:
        raise ValueError("Mixed-pack tokenizer differs from the parent renderer")
    output.mkdir(parents=True)
    previews, counts, seen = [], Counter(), set()
    with (
        (output / "messages.jsonl").open("x") as mf,
        (output / "training.jsonl").open("x") as tf,
        (output / "ancestry.jsonl").open("x") as af,
    ):
        for message, training, ancestry in paired_rows(rewarded, normal, messages):
            for stream, value in ((mf, message), (tf, training), (af, ancestry)):
                stream.write(
                    json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
                )
            counts[ancestry["kind"] + ":" + ancestry["pool"]] += 1
            group = (ancestry["kind"], ancestry["pool"], message.get("rft_status"))
            if len(previews) < 5 and group not in seen:
                previews.append(
                    {
                        **ancestry,
                        "rendered": tokenizer.decode(
                            training["input_ids"], skip_special_tokens=False
                        ),
                    }
                )
                seen.add(group)
    atomic_json(output / "rendered-5.json", previews)
    report = {
        "status": "RFT_MIX_READY_FOR_LEAK_SCAN_AND_REVIEW",
        "training_authorized": False,
        "rows": 2 * len(rewarded),
        "weighted_rft_rows": len(rewarded),
        "normal_rows": len(normal),
        "counts": dict(counts),
        "normal_recipe": arm,
        "mix": "One weighted RFT and one normal F5syn row per pair; preserve original targets and masks.",
        "normal_selection": "Parent epoch sampler; proportional largest-remainder final epoch, SYNTH <= 30%.",
        "seed": 2026,
        "cards_sha256": cards_sha,
        "card_dropout": 0.3 if cards_sha else None,
        "template_sha256": template_sha,
        "input_pins": {
            "gate": sha(gate / "report.json"),
            "kp1": sha(kp1),
            "train_pack": sha(train_pack / "report.json"),
            "synth_pack": sha(synth_pack / "report.json"),
            "normal_pack": normal_report_sha256,
            "normal_pools": pins,
        },
        "files_sha256": {p.name: sha(p) for p in sorted(output.iterdir())},
        "remaining": [
            "Unchanged C leak scan",
            "Five rendered rows inspected",
            "C immutable-pack review",
            "Released account and live quota",
            "R1 first-checkpoint pilot",
        ],
    }
    atomic_json(output / "report.json", report)
    return {
        k: report[k]
        for k in (
            "status",
            "rows",
            "weighted_rft_rows",
            "normal_rows",
            "training_authorized",
        )
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "train-tasks",
        "train-scores",
        "synth-tasks",
        "synth-scores",
        "gate",
        "kp1",
        "train-pack",
        "synth-pack",
        "normal-pack",
        "tokenizer-path",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--normal-report-sha256", required=True)
    parser.add_argument("--cards-path", type=Path)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
