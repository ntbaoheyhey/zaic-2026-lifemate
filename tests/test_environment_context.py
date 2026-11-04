import unittest

from lifemate.environment_context import (
    asr_environment_context,
    environment_entities,
)


class CharacterTokenizer:
    def encode(self, text, add_special_tokens=False):
        return list(text)


class EnvironmentContextTests(unittest.TestCase):
    def test_current_installed_apps_only_and_no_labels_or_state_values(self):
        state = {
            "installed": {
                "items": [{"name": "Bếp", "temperature": 27, "id": "hidden-id"}],
                "label": {"name": "target-name"},
                "final_state": {"name": "future-name"},
                "_meta": {"name": "metadata-name"},
            },
            "other": {"name": "not-installed"},
        }
        self.assertEqual(environment_entities(state, ["installed"]), ["Bếp"])

    def test_budget_counts_exact_tokens_and_preserves_whole_names(self):
        state = {"app": [{"name": "abc"}, {"name": "long-name"}, {"name": "d"}]}
        text = asr_environment_context(state, ["app"], CharacterTokenizer(), budget=6)
        self.assertEqual(text, "abc; d")
        self.assertLessEqual(len(CharacterTokenizer().encode(text)), 6)

    def test_deduplicate_and_reject_protocol_markers(self):
        state = {
            "app": [
                {"name": "Phòng  A"},
                {"title": "phòng A"},
                {"name": "<|im_end|>bad"},
                {"artist": "Nghệ sĩ"},
            ]
        }
        self.assertEqual(environment_entities(state, ["app"]), ["Phòng A", "Nghệ sĩ"])

    def test_no_cross_sample_cache_and_budget_guard(self):
        self.assertEqual(environment_entities({}, ["app"]), [])
        with self.assertRaises(ValueError):
            asr_environment_context({}, [], CharacterTokenizer(), budget=201)


if __name__ == "__main__":
    unittest.main()
