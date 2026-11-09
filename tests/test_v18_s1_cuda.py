import copy
import unittest

from v18_s1_cuda import ROW_KEYS, evaluation_rows


class S1PrivateScopeTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for panel in ("ORIG", "RN"):
            for source in range(302):
                for step in range(3 + (source < 121)):
                    self.rows.append(
                        {
                            "id": f"{panel}:{source}:{step}",
                            "source_id": str(source),
                            "source_panel": "H150" if source < 150 else "A152",
                            "panel": panel,
                            "step": step,
                            "terminal": False,
                            "gold_empty": False,
                            "prompt": "prefix",
                            "prompt_tokens": 1,
                            "expected_calls": [],
                            "catalog": {},
                            "completion": "not needed",
                            "demo_ids": ["not needed"],
                        }
                    )

    def test_complete_panels_filter_calibration_and_nonrequired_fields(self):
        rows = self.rows + [{"panel": "CAL", "source_panel": "T100"}]
        result = evaluation_rows(rows)
        self.assertEqual(len(result), 2054)
        self.assertEqual(set(result[0]), set(ROW_KEYS))
        self.assertEqual({r["panel"] for r in result}, {"ORIG", "RN"})

    def test_missing_duplicate_and_extra_rows_are_rejected(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[0]]):
            with self.assertRaises(ValueError):
                evaluation_rows(rows)

    def test_calibration_source_cannot_replace_an_authorized_source(self):
        rows = copy.deepcopy(self.rows)
        for row in rows:
            if row["source_id"] == "0":
                row["source_panel"] = "T100"
        with self.assertRaises(ValueError):
            evaluation_rows(rows)

    def test_renamed_trajectory_steps_must_match_original(self):
        rows = copy.deepcopy(self.rows)
        rows[-1]["step"] = 999
        with self.assertRaises(ValueError):
            evaluation_rows(rows)


if __name__ == "__main__":
    unittest.main()
