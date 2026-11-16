import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from r11_expansion_protocol import (
    TaskToolHint,
    require_pilot_gate,
    task_records,
    training_ids,
    trial_seed,
)
from r11_rationalize import digest, summarize


class ExpansionProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.temp.name)
        self.ids = [f"train_{i}" for i in range(64)]
        self.plan = Path("plan.json")
        self.plan.write_text(json.dumps({"ids": self.ids}))
        self.directory = Path("pilot")
        self.directory.mkdir()
        self.records = [
            {
                "id": sid,
                "trial": trial,
                "seed": trial_seed(sid, trial),
                "metrics": {
                    "score_with_recorded_timeouts": int(trial > 0 and index < 10),
                    "hash_valid": True,
                    "schema_rejections": 0,
                },
            }
            for index, sid in enumerate(self.ids)
            for trial in range(5)
        ]
        self.write_pilot()

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def write_pilot(self, ids=None):
        ids = self.ids if ids is None else ids
        path = self.directory / "rollouts.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in self.records))
        (self.directory / "stripped-trajectories.jsonl").write_text("")
        self.report = {
            **summarize(self.records, ids),
            "input_sha256": {str(self.plan): digest(self.plan)},
            "files_sha256": {
                str(self.directory / n): digest(self.directory / n)
                for n in ("rollouts.jsonl", "stripped-trajectories.jsonl")
            },
        }
        (self.directory / "report.json").write_text(json.dumps(self.report))

    def test_full_gate_recomputed_at_original_threshold(self):
        result = require_pilot_gate(self.plan, self.directory)
        self.assertEqual(result["measured"]["new_correct_rollouts"], 40)
        self.assertEqual(result["measured"]["new_correct_rollout_fraction"], 40 / 256)
        self.records[1]["metrics"]["score_with_recorded_timeouts"] = 0
        self.write_pilot()
        self.assertTrue(require_pilot_gate(self.plan, self.directory))
        self.records[2]["metrics"]["score_with_recorded_timeouts"] = 0
        self.write_pilot()
        with self.assertRaisesRegex(ValueError, "gate failed"):
            require_pilot_gate(self.plan, self.directory)

    def test_partial_or_spoofed_gate_cannot_emit_expansion(self):
        self.records = self.records[:160]
        self.write_pilot(self.ids[:32])
        self.report.update(expand_gate_met=True, samples=64)
        (self.directory / "report.json").write_text(json.dumps(self.report))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            require_pilot_gate(self.plan, self.directory)

    def test_changed_output_and_seed_fail_closed(self):
        path = self.directory / "rollouts.jsonl"
        path.write_text(path.read_text() + "{}\n")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            require_pilot_gate(self.plan, self.directory)
        self.records[1]["seed"] += 1
        self.write_pilot()
        with self.assertRaisesRegex(ValueError, "seed"):
            require_pilot_gate(self.plan, self.directory)

    def test_training_pool_excludes_holdout_and_refuses_dev_leak(self):
        original = {"partitions": {"train": ["a", "b", "c"]}}
        prepared = {"partitions": {"train": ["a", "b"], "train-heldout": ["c"]}}
        self.assertEqual(training_ids(original, prepared, {"ids": ["b"]}), ["a"])
        prepared["partitions"]["train"].append("dev")
        with self.assertRaisesRegex(ValueError, "boundary"):
            training_ids(original, prepared, {"ids": ["b"]})

    def test_only_tool_names_from_gold_enter_tasks(self):
        row = {
            "id": "train_a",
            "audio": "train/audio/a.wav",
            "audio_text": "Thêm táo vào danh sách",
            "context": {"installed_apps": {"shopping": {"tools": ["shopping.add"]}}},
            "history": [],
            "label": {
                "tool_calls": [{"name": "shopping.add", "arguments": {"id": "SECRET"}}],
                "final_state": {"private": "DO_NOT_PACK"},
            },
        }
        original = copy.deepcopy(row)
        catalog = {"shopping.add": {}, "sys.ask_missing_info": {}}
        tasks = task_records([row], ["train_a"], catalog)
        self.assertEqual(row, original)
        self.assertEqual(len(tasks), 4)
        self.assertEqual(len({t["id"] for t in tasks}), 4)
        encoded = json.dumps(tasks)
        for forbidden in ("SECRET", "DO_NOT_PACK", "final_state", '"label"'):
            self.assertNotIn(forbidden, encoded)
        for task in tasks:
            self.assertEqual(
                task["tool_names"], ["shopping.add", "sys.ask_missing_info"]
            )
            hint = TaskToolHint(task, catalog)
            self.assertEqual(
                hint.predict_names({}, {}, "oracle-training-only", "train_a"),
                set(task["tool_names"]),
            )
            for mode, sid in [("clf", "train_a"), ("oracle-training-only", "other")]:
                with self.assertRaisesRegex(ValueError, "outside"):
                    hint.predict_names({}, {}, mode, sid)
        for key, value in [("label", row["label"]), ("private", "secret")]:
            changed = copy.deepcopy(tasks[0])
            changed["sample"][key] = value
            with self.assertRaisesRegex(ValueError, "sanitized"):
                TaskToolHint(changed, catalog)
        row["label"]["tool_calls"] = []
        self.assertEqual(
            task_records([row], ["train_a"], catalog)[0]["tool_names"],
            ["sys.ask_missing_info"],
        )
        with self.assertRaisesRegex(ValueError, "unknown tool"):
            task_records([original], ["train_a"], {"sys.ask_missing_info": {}})


if __name__ == "__main__":
    unittest.main()
