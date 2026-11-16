import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_asr_trajectories import augment
from build_trajectories import replay, step_examples
from test_trajectories import Environment, Tokenizer, fixture


class ASRTrajectoryTests(unittest.TestCase):
    def fixture(self):
        row, catalog = fixture()
        row["audio_text"] = "target-one target-two"
        row["history"] = [
            {"role": "user", "audio": "prior.wav", "audio_text": "gold history"}
        ]
        trajectory = replay(row, catalog, lambda _: Environment())
        transcripts = {
            "prior.wav": "ASR history",
            "current.wav": "target-one target-two ASR",
        }
        return row, catalog, trajectory, transcripts

    def test_all_user_turns_replaced_and_actual_observations_immutable(self):
        row, catalog, trajectory, transcripts = self.fixture()
        before = copy.deepcopy(trajectory)
        variant, audit = augment(trajectory, row, catalog, transcripts)
        self.assertTrue(audit["eligible"])
        self.assertEqual(variant["item"]["history"][0]["text"], "ASR history")
        self.assertEqual(variant["item"]["request"], transcripts["current.wav"])
        self.assertEqual(variant["steps"], before["steps"])
        self.assertEqual(trajectory, before)
        serialized = json.dumps(variant)
        self.assertNotIn("FINAL_SECRET_SENTINEL", serialized)
        self.assertNotIn("CONTEXT_SECRET", serialized)
        variant["steps"][0]["result"]["observed"] = "changed"
        self.assertEqual(trajectory, before)

    def test_lost_slot_rejected_without_repair_or_gold_fallback(self):
        row, catalog, trajectory, transcripts = self.fixture()
        transcripts["current.wav"] = "target-one wrong-number"
        variant, detail = augment(trajectory, row, catalog, transcripts)
        self.assertIsNone(variant)
        self.assertEqual(sum(s["lost_by_asr"] for s in detail["slots"]), 1)
        del transcripts["prior.wav"]
        with self.assertRaisesRegex(ValueError, "Missing"):
            augment(trajectory, row, catalog, transcripts)

    def test_replay_input_and_targets_checked_before_augmentation(self):
        row, catalog, trajectory, transcripts = self.fixture()
        trajectory["item"]["label"] = "LEAK"
        with self.assertRaisesRegex(ValueError, "whitelisted"):
            augment(trajectory, row, catalog, transcripts)
        del trajectory["item"]["label"]
        trajectory["steps"][0]["action"]["arguments"]["text"] = "wrong-target"
        with self.assertRaisesRegex(ValueError, "targets"):
            augment(trajectory, row, catalog, transcripts)

    def test_compact_renderer_keeps_rules_targets_and_schema_constraints(self):
        _row, catalog, trajectory, _ = self.fixture()
        catalog["notes.write"]["description"] = "TOP_LEVEL_DESCRIPTION"
        schema = catalog["notes.write"]["parameters"]
        schema["properties"]["text"].update(
            description="SCHEMA_ANNOTATION", enum=["target-one"], **{"x-match": "exact"}
        )
        schema["required"] = ["text"]
        before = copy.deepcopy(catalog)
        full = list(step_examples(trajectory, catalog, "native", Tokenizer()))
        compact = list(
            step_examples(
                trajectory, catalog, "native", Tokenizer(), compact_tool_spec=True
            )
        )
        self.assertIn("SCHEMA_ANNOTATION", full[0]["prompt"])
        self.assertNotIn("SCHEMA_ANNOTATION", compact[0]["prompt"])
        for text in ("TOP_LEVEL_DESCRIPTION", '"required"', '"enum"', '"x-match"'):
            self.assertIn(text, compact[0]["prompt"])
        self.assertEqual(
            [r["completion"] for r in full], [r["completion"] for r in compact]
        )
        self.assertEqual(
            full[0]["prompt"].split("[system]", 1)[1],
            compact[0]["prompt"].split("[system]", 1)[1],
        )
        self.assertEqual(catalog, before)
        with self.assertRaisesRegex(ValueError, "native-only"):
            list(
                step_examples(
                    trajectory, catalog, "baseline", Tokenizer(), compact_tool_spec=True
                )
            )


if __name__ == "__main__":
    unittest.main()
