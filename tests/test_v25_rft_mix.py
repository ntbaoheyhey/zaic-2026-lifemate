import copy
import hashlib
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v22_training import epoch_rows, sha
from v25_rft_mix import (
    NORMAL_POOLS,
    indexed,
    normal_pools,
    normal_rows,
    paired_rows,
    partial_counts,
    prepare,
    reward_pool,
)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def write_rows(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(value) + "\n" for value in values))


def token_row(identity, parent="invented-source"):
    return {
        "id": identity,
        "parent_id": parent,
        "input_ids": [1, 2, 3],
        "labels": [-100, 2, 3],
        "spans": [{"message_index": 3, "start": 1, "end": 3}],
        "masked_history_message_indices": [1],
    }


def normal_fixture(root):
    directory = root / "normal"
    directory.mkdir()
    arm = {
        "seed": 2026,
        "datasets": {name: 2 for name in sorted(NORMAL_POOLS)},
        "final_all_data": True,
    }
    report = {
        "status": "PASS",
        "recipe": arm,
        "pools": {},
        "natural_source_pins_match_F5syn": True,
        "target_tokens_unchanged": True,
        "test_rows": 0,
        "dropped_rows": 0,
        "dropout": 0.3,
        "dropout_seed": 2026,
        "cards_sha256": "cards-pin",
        "template_sha256": "template-pin",
    }
    for name in arm["datasets"]:
        messages = [
            {"id": name + str(i), "parent_id": "invented-source", "messages": []}
            for i in range(3)
        ]
        original = [token_row(m["id"]) for m in messages]
        cards = [{**r, "input_ids": [4, 2, 3]} for r in original]
        source = root / "sources" / name
        write_rows(source / "messages.jsonl", messages)
        write_rows(source / "training.jsonl", original)
        write_rows(directory / (name + ".jsonl"), cards)
        report["pools"][name] = {
            "rows": 3,
            "source_messages": str((source / "messages.jsonl").relative_to(root)),
            "source_messages_sha256": sha(source / "messages.jsonl"),
            "source_training_sha256": sha(source / "training.jsonl"),
            "training": name + ".jsonl",
            "training_sha256": sha(directory / (name + ".jsonl")),
        }
    write_json(directory / "report.json", report)
    return directory


def reward_fixture(root, pool="train"):
    directory, gate, kp1 = root / "reward", root / "gate", root / "kp1.json"
    directory.mkdir()
    write_json(gate / "report.json", {"verdict": "pass", "summary": {"fixable": 300}})
    write_json(
        kp1,
        {
            "score_on": "Mac CPU",
            "panels": {
                "off": {"complete": True, "value": 50, "empty": 1},
                "on": {"complete": True, "value": 51, "empty": 1},
            },
            "gate": {
                "status": "COMPLETE",
                "value": "fail",
                "score_gain": 1,
                "empty_delta": 0,
            },
        },
    )
    tasks = [
        {"id": "invented-a", "source_id": "invented-source-a"},
        {"id": "invented-b", "source_id": "invented-source-b"},
    ]
    tasks = [
        {"id": pool + ":" + task["id"], "source_id": pool + ":" + task["source_id"]}
        for task in tasks
    ]
    selections = [
        {"id": tasks[0]["id"], "status": "fixable", "rollout_index": 2, "repeats": 3},
        {"id": tasks[1]["id"], "status": "all_fail", "repeats": 2},
    ]
    checked = {
        "pool": pool,
        "pins": {"scores": "invented-pin"},
        "tasks": tasks,
        "selections": selections,
    }
    messages, training = [], []
    for task, selection in zip(tasks, selections, strict=True):
        for i in range(selection["repeats"]):
            identity = task["id"] + f":rft-{i}"
            messages.append(
                {
                    "id": identity,
                    "parent_id": task["source_id"],
                    "rft_status": selection["status"],
                    "rft_rollout_index": selection.get("rollout_index"),
                }
            )
            training.append(token_row(identity, task["source_id"]))
    write_rows(directory / "messages.jsonl", messages)
    write_rows(directory / "training.jsonl", training)
    write_json(directory / "selections.json", selections)
    write_json(directory / "rendered-5.json", [])
    report = {
        "status": "RFT_POOL_READY_FOR_MIX_AND_REVIEW",
        "pool": pool,
        "input_pins": checked["pins"],
        "gate_sha256": sha(gate / "report.json"),
        "K_P1_sha256": sha(kp1),
        "cards_sha256": None,
        "card_dropout": None,
        "template_sha256": "template-pin",
        "seed": 2026,
        "training_authorized": False,
        "counts": {"fixable": 1, "all_fail": 1, "weighted_rows": 5},
        "files_sha256": {p.name: sha(p) for p in directory.iterdir()},
    }
    write_json(directory / "report.json", report)
    return directory, checked, gate, kp1


class RewardMixTests(unittest.TestCase):
    def test_complete_pack_writes_pinned_targets_and_remains_unapproved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "train").mkdir()
            (root / "synth").mkdir()
            train = reward_fixture(root / "train", "train")
            synth = reward_fixture(root / "synth", "synth")
            normal = normal_fixture(root)
            template = "Invented test template"
            template_sha = hashlib.sha256(template.encode()).hexdigest()
            for directory in (train[0], synth[0], normal):
                report = json.loads((directory / "report.json").read_text())
                report["template_sha256"] = template_sha
                write_json(directory / "report.json", report)
            kwargs = {
                "repo": root,
                "train_tasks": root,
                "train_scores": root,
                "synth_tasks": root,
                "synth_scores": root,
                "gate": train[2],
                "kp1": train[3],
                "train_pack": train[0],
                "synth_pack": synth[0],
                "normal_pack": normal,
                "normal_report_sha256": sha(normal / "report.json"),
                "tokenizer_path": root,
                "output": root / "mixed",
            }
            tokenizer = SimpleNamespace(
                chat_template=template, decode=lambda tokens, **_: str(tokens)
            )
            with (
                patch(
                    "v25_rft_mix.checked_gate",
                    return_value=(
                        {"train": train[1], "synth": synth[1]},
                        {"weighted_rft_rows": 10},
                    ),
                ),
                patch(
                    "transformers.AutoTokenizer.from_pretrained", return_value=tokenizer
                ),
            ):
                result = prepare(**kwargs)
            self.assertEqual(result["rows"], 20)
            self.assertEqual(result["normal_rows"], result["weighted_rft_rows"])
            self.assertFalse(result["training_authorized"])
            report = json.loads((kwargs["output"] / "report.json").read_text())
            for name, pin in report["files_sha256"].items():
                self.assertEqual(sha(kwargs["output"] / name), pin)
            self.assertEqual(len(indexed(kwargs["output"] / "training.jsonl")), 20)
            self.assertEqual(
                len(json.loads((kwargs["output"] / "rendered-5.json").read_text())), 5
            )
            with self.assertRaisesRegex(ValueError, "immutable"):
                prepare(**kwargs)
            kwargs["output"] = root / "gate-blocked"
            with (
                patch(
                    "v25_rft_mix.checked_gate",
                    side_effect=ValueError("measured gate failed"),
                ),
                self.assertRaisesRegex(ValueError, "measured gate failed"),
            ):
                prepare(**kwargs)
            self.assertFalse(kwargs["output"].exists())

    def test_complete_epochs_match_parent_sampling_and_partial_epochs_respect_cap(self):
        counts = {
            "GOLD_ALL": 1214,
            "NOISY_ALL": 987,
            "REPLAY_PUBLIC": 450,
            "REPLAY_MASKED": 250,
            "SYNTH": 1243,
        }
        for size in (1, 2, 3, 7, 17, 99, 900, 4143, 4144):
            selected = partial_counts(counts, size)
            self.assertEqual(sum(selected.values()), size)
            self.assertLessEqual(selected["SYNTH"] * 10, size * 3)
            self.assertTrue(all(0 <= selected[k] <= counts[k] for k in counts))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = normal_fixture(root)
            arm, pools, _, _, _ = normal_pools(
                root, directory, sha(directory / "report.json"), None
            )
            selected = normal_rows(arm, pools, 23)
            self.assertEqual(selected[:10], epoch_rows(arm, pools, 0, set()))
            self.assertEqual(selected[10:20], epoch_rows(arm, pools, 1, set()))
            self.assertEqual(len(selected), 23)
            self.assertLessEqual(
                sum(r["dataset"] == "SYNTH" for r in selected) * 10, 23 * 3
            )

    def test_cards_off_reads_exact_original_tokens_and_on_uses_pinned_cards(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = normal_fixture(root)
            for cards, token in ((None, 1), ("cards-pin", 4)):
                _, pools, _, _, _ = normal_pools(
                    root, directory, sha(directory / "report.json"), cards
                )
                self.assertTrue(
                    all(
                        r["input_ids"][0] == token
                        for rows in pools.values()
                        for r in rows
                    )
                )
            with self.assertRaisesRegex(ValueError, "card policy"):
                normal_pools(
                    root, directory, sha(directory / "report.json"), "wrong-cards"
                )
            with self.assertRaisesRegex(ValueError, "explicit pin"):
                normal_pools(root, directory, "wrong-report", None)

    def test_normal_source_or_token_mutation_is_rejected(self):
        for filename, expected in (
            ("messages.jsonl", "source messages"),
            ("training.jsonl", "token pool"),
        ):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                directory = normal_fixture(root)
                path = root / "sources/GOLD_ALL" / filename
                path.write_text(path.read_text() + "\n")
                with self.assertRaisesRegex(ValueError, expected):
                    normal_pools(root, directory, sha(directory / "report.json"), None)

    def test_weighted_targets_remain_three_and_two_and_pack_mutations_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = reward_fixture(Path(temporary))
            rows = reward_pool(*args, None, "template-pin")
            self.assertEqual(
                Counter(m["rft_status"] for m, _, _ in rows),
                {"fixable": 3, "all_fail": 2},
            )
            path = args[0] / "training.jsonl"
            path.write_text(path.read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                reward_pool(*args, None, "template-pin")

    def test_even_a_rehashed_extra_or_missing_target_is_rejected(self):
        for extra in (False, True):
            with tempfile.TemporaryDirectory() as temporary:
                args = reward_fixture(Path(temporary))
                path = args[0] / "training.jsonl"
                values = list(indexed(path).values())
                values = (
                    values + [token_row("extra-invented")] if extra else values[:-1]
                )
                write_rows(path, values)
                report = json.loads((args[0] / "report.json").read_text())
                report["files_sha256"]["training.jsonl"] = sha(path)
                write_json(args[0] / "report.json", report)
                with self.assertRaisesRegex(ValueError, "weighted targets"):
                    reward_pool(*args, None, "template-pin")

    def test_mix_is_balanced_at_checkpoints_preserves_masks_and_unique_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = reward_fixture(root)
            reward = reward_pool(*args, None, "template-pin")
            directory = normal_fixture(root)
            arm, pools, messages, _, _ = normal_pools(
                root, directory, sha(directory / "report.json"), None
            )
            normal = normal_rows(arm, pools, len(reward))
            before = copy.deepcopy((reward, normal, messages))
            rows = list(paired_rows(reward, normal, messages))
            self.assertEqual(rows, list(paired_rows(reward, normal, messages)))
            self.assertEqual((reward, normal, messages), before)
            self.assertEqual(len({t["id"] for _, t, _ in rows}), 10)
            for count in range(2, len(rows) + 1, 2):
                self.assertEqual(
                    Counter(a["kind"] for _, _, a in rows[:count]),
                    {"normal": count // 2, "rewarded": count // 2},
                )
            for message, training, _ in rows:
                self.assertEqual(training["labels"], [-100, 2, 3])
                self.assertEqual(training["masked_history_message_indices"], [1])
                self.assertEqual(training["parent_id"], message["parent_id"])

    def test_duplicate_or_test_ancestry_cannot_enter_any_pool(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "rows.jsonl"
            row = token_row("invented-id")
            write_rows(path, [row, row])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                indexed(path)
            write_rows(path, [{**row, "parent_id": "public_invented"}])
            with self.assertRaisesRegex(ValueError, "Test data"):
                indexed(path)

    def test_replacing_gate_or_renderer_invalidates_reward_pack(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = reward_fixture(Path(temporary))
            for cards, template in (
                ("unexpected-card", "template-pin"),
                (None, "wrong-template"),
            ):
                with self.assertRaisesRegex(ValueError, "measured gates"):
                    reward_pool(*args, cards, template)
            write_json(args[2] / "report.json", {"verdict": "fail"})
            with self.assertRaisesRegex(ValueError, "measured gates"):
                reward_pool(*args, None, "template-pin")


if __name__ == "__main__":
    unittest.main()
