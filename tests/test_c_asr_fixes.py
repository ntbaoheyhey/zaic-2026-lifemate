import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_asr_decode_probe import validate_inputs
from c_asr_fixes import (
    apply_fix,
    context_prompt,
    limited_distance,
    runtime_snap,
    sanitize_sample,
    visible_context,
)
from c_eval_text_fix import assess


class LaneCFixTests(unittest.TestCase):
    def fixture(self):
        sample = {
            "id": "demo",
            "audio": "current.wav",
            "audio_text": "SECRET GOLD",
            "label": {"name": "SECRET LABEL"},
            "context": {
                "user_profile": {"name": "Alice North"},
                "installed_apps": {"demo": {"tools": ["demo.run"]}},
            },
            "history": [
                {"role": "user", "audio": "past.wav", "audio_text": "SECRET HISTORY"},
                {
                    "role": "assistant",
                    "text": "Saved room.",
                    "tool_results": [{"name": "Ocean View"}],
                },
            ],
        }
        catalog = {
            "apps": [
                {
                    "id": "demo",
                    "name_vi": "Room tools",
                    "tools": [
                        {
                            "name": "demo.run",
                            "description": "Visible domain vocabulary",
                            "parameters": {},
                        }
                    ],
                },
                {"id": "hidden", "name_vi": "SECRET UNINSTALLED", "tools": []},
            ]
        }
        return sample, catalog

    def test_off_identity_and_no_future_or_gold_context(self):
        sample, catalog = self.fixture()
        original = copy.deepcopy(sample)
        result, edits = apply_fix(
            "unchanged",
            sample,
            "current.wav",
            {"past.wav": "Recognized speech"},
            catalog,
        )
        self.assertEqual((result, edits), ("unchanged", []))
        early = visible_context(
            sample, "past.wav", {"past.wav": "SECRET FUTURE"}, catalog
        )
        current = visible_context(
            sample,
            "current.wav",
            {"past.wav": "Recognized speech", "current.wav": "SECRET CURRENT"},
            catalog,
        )
        self.assertNotIn("Ocean View", early["entities"])
        self.assertIn("Ocean View", current["entities"])
        self.assertNotIn("SECRET", str(current))
        self.assertNotIn("SECRET", str(early))
        self.assertEqual(sample, original)
        with self.assertRaises(ValueError):
            visible_context(sample, "other.wav", {}, catalog)

    def test_unique_near_match_no_digit_changes_and_ambiguity(self):
        ctx = {"entities": ["Ocean View"]}
        fixed, edits = runtime_snap("choose Ocean Viev please", ctx, enabled=True)
        self.assertEqual(fixed, "choose Ocean View please")
        self.assertEqual(len(edits), 1)
        self.assertEqual(
            runtime_snap("choose Ocean Viev please", ctx)[0], "choose Ocean Viev please"
        )
        self.assertEqual(
            runtime_snap("code 1234", {"entities": ["code 1235"]}, enabled=True)[0],
            "code 1234",
        )
        self.assertEqual(
            runtime_snap(
                "Alice Nortx",
                {"entities": ["Alice North", "Alice Norts"]},
                enabled=True,
            )[0],
            "Alice Nortx",
        )

    def test_runtime_prompt_default_off_and_no_uninstalled_spec(self):
        sample, catalog = self.fixture()
        ctx = visible_context(sample, "current.wav", {"past.wav": "hello"}, catalog)
        self.assertEqual(context_prompt(ctx), "")
        self.assertIn("Visible", context_prompt(ctx, enabled=True))
        self.assertNotIn("SECRET", context_prompt(ctx, enabled=True))

    def test_snap_preserves_sentence_boundary(self):
        text = "Ocean. Viev"
        self.assertEqual(
            runtime_snap(text, {"entities": ["Ocean View"]}, enabled=True)[0], text
        )

    def test_gpu_inputs_reject_gold_but_preserve_visible_results(self):
        sample, _ = self.fixture()
        safe = sanitize_sample(sample)
        self.assertNotIn("audio_text", safe)
        self.assertNotIn("label", safe)
        self.assertNotIn("audio_text", safe["history"][0])
        clips = [{"clip": "current.wav", "source_id": "demo", "turn": "current"}]
        validate_inputs(clips, [safe])
        with self.assertRaises(ValueError):
            validate_inputs(clips, [sample])
        with self.assertRaises(ValueError):
            validate_inputs([{**clips[0], "text": "gold"}], [safe])
        with self.assertRaises(ValueError):
            validate_inputs([{**clips[0], "clip": "another.wav"}], [safe])
        with self.assertRaises(ValueError):
            validate_inputs([{**clips[0], "clip": "../current.wav"}], [safe])
        with self.assertRaises(ValueError):
            validate_inputs(clips, [safe, safe])
        with self.assertRaises(ValueError):
            validate_inputs(clips, [{**safe, "initial_state": {}}])

    def test_bounded_edit_distance(self):
        self.assertEqual(limited_distance("kitten", "sitting"), 3)
        self.assertEqual(limited_distance("ocean view", "ocean viev"), 1)
        self.assertEqual(limited_distance("abc", "abc"), 0)
        self.assertEqual(limited_distance("ab", ""), 2)

    def test_slot_gate_requires_all_three_conditions(self):
        def metric(lost, cer=0.1, empty=0):
            return {
                "cer": cer,
                "empty": empty,
                "classes": {"E1": {"broken_arguments": lost}, "E2": {}, "E3": {}},
            }

        self.assertTrue(all(assess(metric(10), metric(9))[3].values()))
        for candidate in [metric(10), metric(9, cer=0.11), metric(9, empty=1)]:
            self.assertFalse(all(assess(metric(10), candidate)[3].values()))
        self.assertFalse(all(assess(metric(0), metric(0))[3].values()))


if __name__ == "__main__":
    unittest.main()
