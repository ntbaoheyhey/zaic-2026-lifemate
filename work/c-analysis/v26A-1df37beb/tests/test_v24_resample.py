import copy
import json
import tempfile
import unittest
from pathlib import Path

from v24_mining_prepare import file_sha
from v24_resample import reviewed_hard_rows, selected_groups


class HardResampleTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.pack = self.root / "admitted"
        self.pack.mkdir()
        self.rows = [
            {
                "id": f"syn-{i}",
                "parent_id": f"syn-{i}",
                "kind": "clean",
                "messages": [{"role": "user", "content": f"Request {i}"}],
            }
            for i in range(4)
        ]
        encoded = "".join(json.dumps(row) + "\n" for row in self.rows)
        (self.root / "accepted.jsonl").write_text(encoded)
        (self.pack / "messages.jsonl").write_text(encoded)
        (self.pack / "training.jsonl").write_text("{}\n")
        (self.pack / "rendered-5.jsonl").write_text("{}\n")
        self.entry = {
            "path": "accepted.jsonl",
            "sha256": file_sha(self.root / "accepted.jsonl"),
            "time": "2026-11-14T16:36:00+07:00",
            "leak_check": "pass",
        }
        self.report = {
            "status": "LOCAL_PASS_PENDING_W2b_SELECTION",
            "rows": 4,
            "render_review_pass": True,
            "rendered_examples": 5,
            "manual_audit": "20/20",
            "original_labels_unchanged": True,
            "only_measured_failures": True,
            "test_source_count": 0,
            "train_replay_text_duplicates": 0,
            "holdout_overlap": 0,
            "template_sha256": "template",
            "input_sha256": self.entry["sha256"],
            "files_sha256": {p.name: file_sha(p) for p in self.pack.iterdir()},
        }
        self.data = {
            "template_sha256": "template",
            "hard_example_packs": [
                {
                    "report": "admitted/report.json",
                    "input_sha256": self.entry["sha256"],
                }
            ],
        }
        self.pin_report()

    def pin_report(self):
        path = self.pack / "report.json"
        path.write_text(json.dumps(self.report))
        self.data["hard_example_packs"][0]["report_sha256"] = file_sha(path)

    def read(self):
        return reviewed_hard_rows(
            self.root, self.pack, self.data, {"hard_examples": self.entry}
        )

    def test_accepted_pack_is_bound_to_current_c_receipt_and_rendered_bytes(self):
        rows, receipt = self.read()
        self.assertEqual(list(rows.values()), self.rows)
        self.assertEqual(receipt["input_sha256"], self.entry["sha256"])
        self.assertEqual(receipt["rows"], 4)
        (self.pack / "training.jsonl").write_text('{"changed": true}\n')
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            self.read()

    def test_old_late_or_unreviewed_pack_is_not_admitted(self):
        entry = copy.deepcopy(self.entry)
        for changed in (
            {"sha256": "different-current-pack"},
            {"time": "2026-11-15T09:00:01+07:00"},
            {"leak_check": "fail"},
        ):
            self.entry = {**entry, **changed}
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.read()
        self.entry = entry
        self.report["render_review_pass"] = False
        self.pin_report()
        with self.assertRaises(ValueError):
            self.read()

    def test_required_rows_are_included_once_without_new_labels_or_exclusions(self):
        baseline = selected_groups(self.rows, set(), "fixed", 1)
        hard = next(row for row in self.rows if row not in baseline)
        chosen = selected_groups(self.rows, set(), "fixed", 1, {hard["id"]: hard})
        self.assertEqual(len(chosen), 2)
        self.assertIn(hard, chosen)
        already = baseline[0]
        self.assertEqual(
            selected_groups(self.rows, set(), "fixed", 1, {already["id"]: already}),
            baseline,
        )
        with self.assertRaisesRegex(ValueError, "accepted source rows"):
            selected_groups(self.rows, {hard["id"]}, "fixed", 1, {hard["id"]: hard})
        changed = {**hard, "messages": [{"role": "user", "content": "Correction"}]}
        with self.assertRaisesRegex(ValueError, "accepted source rows"):
            selected_groups(self.rows, set(), "fixed", 1, {hard["id"]: changed})


if __name__ == "__main__":
    unittest.main()
