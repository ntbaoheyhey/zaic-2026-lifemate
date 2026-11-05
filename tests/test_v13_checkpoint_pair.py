import copy
import unittest

from v13_checkpoint_pair import validate_panels


class CheckpointPairTests(unittest.TestCase):
    def setUp(self):
        ids = [f"s{i}" for i in range(250)]
        self.panels = {"train100": ids[:100], "heldout150": ids[100:]}
        self.original = {"partitions": {"train": ids}}
        self.rows = [
            {
                "id": sid,
                "audio": "unused.wav",
                "audio_text": "request",
                "context": {},
                "history": [],
            }
            for sid in ids
        ]

    def test_complete_independent_panel_and_observed_label_are_allowed(self):
        self.rows[0]["history"] = [
            {
                "role": "assistant",
                "tool_calls": [{"arguments": {"label": "observed user field"}}],
            }
        ]
        validate_panels(self.panels, self.original, self.rows)

    def test_missing_overlap_and_reordering_fail(self):
        for rows in (self.rows[:-1], self.rows[::-1], self.rows[:-1] + self.rows[:1]):
            with self.assertRaises(ValueError):
                validate_panels(self.panels, self.original, rows)
        self.panels["heldout150"][0] = self.panels["train100"][0]
        with self.assertRaises(ValueError):
            validate_panels(self.panels, self.original, self.rows)

    def test_hidden_labels_and_nontrain_sources_fail(self):
        for value in (
            {"label": {}},
            {"final_state": {}},
            {"context": {"nested": {"label": "secret"}}},
        ):
            rows = copy.deepcopy(self.rows)
            rows[0].update(value)
            with self.assertRaises(ValueError):
                validate_panels(self.panels, self.original, rows)
        self.original["partitions"]["train"] = self.original["partitions"]["train"][:-1]
        with self.assertRaises(ValueError):
            validate_panels(self.panels, self.original, self.rows)


if __name__ == "__main__":
    unittest.main()
