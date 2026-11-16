import copy
import json
import tempfile
import unittest
from pathlib import Path

from v15_panel import append_result, validate_panel_membership


class V15PanelTests(unittest.TestCase):
    def test_input_leakage_and_panel_overlap_refused(self):
        panels = {
            "T100": [f"t{i}" for i in range(100)],
            "H150": [f"h{i}" for i in range(150)],
        }
        ids = [sid for group in panels.values() for sid in group]
        original = {"partitions": {"train": ids}}
        rows = [
            {"id": sid, "audio": "", "audio_text": "", "context": {}, "history": []}
            for sid in ids
        ]
        validate_panel_membership(panels, original, rows)
        for field in ["label", "final_state"]:
            leaked = copy.deepcopy(rows)
            leaked[0][field] = {}
            with self.assertRaises(ValueError):
                validate_panel_membership(panels, original, leaked)
        crossed = copy.deepcopy(panels)
        crossed["H150"][0] = panels["T100"][0]
        with self.assertRaises(ValueError):
            validate_panel_membership(crossed, original, rows)
        with self.assertRaises(ValueError):
            validate_panel_membership(panels, original, rows[::-1])

    def test_journal_idempotent_and_conflicting_measurement_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "RESULTS.jsonl"
            record = {"id": "run", "score": 12}
            append_result(path, record)
            append_result(path, record)
            with self.assertRaises(ValueError):
                append_result(path, {**record, "score": 90})
            self.assertEqual(
                [json.loads(line) for line in path.read_text().splitlines()], [record]
            )
            self.assertFalse((path.parent / ".lockdir").exists())


if __name__ == "__main__":
    unittest.main()
