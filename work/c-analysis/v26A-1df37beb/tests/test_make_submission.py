import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_submission import convert, make_submission
from submission_format import read_rows, sample_spec
from test_validate_submission import fixture, prediction, write_rows


class MakeSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.spec = sample_spec(fixture(self.root))
        self.ids = ["synthetic-a", "synthetic-b"]
        self.catalog = {"demo.act"}

    def test_order_restored_calls_preserved_without_opening_any_environment(self):
        rows = [prediction(ident) for ident in self.ids[::-1]]
        original = copy.deepcopy(rows)
        initial = Mock(side_effect=AssertionError("must not replay"))
        result, missing = convert(rows, self.ids, self.spec, self.catalog, initial)
        self.assertEqual(result, original[::-1])
        self.assertEqual(rows, original)
        self.assertEqual(missing, 0)
        initial.assert_not_called()

    def test_missing_prediction_opens_exactly_one_public_environment(self):
        source, output = self.root / "pred.jsonl", self.root / "submission.jsonl"
        write_rows(source, [prediction()])
        source.with_suffix(".run.json").write_text(
            json.dumps(
                {
                    "status": "complete",
                    "config": {"split": "public_test"},
                    "samples": 1,
                    "selection_sha256": hashlib.sha256(
                        self.ids[0].encode()
                    ).hexdigest(),
                    "dataset_sha256": hashlib.sha256(
                        (self.root / "public_test/public_test.jsonl").read_bytes()
                    ).hexdigest(),
                }
            )
        )
        write_rows(
            source.with_suffix(".traces.jsonl"),
            [
                {
                    "id": self.ids[0],
                    "executed_call_count": len(prediction()["tool_calls"]),
                }
            ],
        )
        runtime = Mock()
        runtime.ToolEnv.return_value.get_state_hash.return_value = "b" * 64
        with patch("lifemate.data.load_runtime", return_value=runtime) as loader:
            result = make_submission(source, output, self.root)
        loader.assert_called_once_with(self.root, "public_test")
        runtime.ToolEnv.assert_called_once_with(
            "public_test", self.ids[1], root=self.root
        )
        runtime.ToolEnv.return_value.call.assert_not_called()
        self.assertEqual(result["do_nothing_fills"], 1)
        self.assertEqual(
            read_rows(output)[1],
            {"id": self.ids[1], "tool_calls": [], "state_hash": "b" * 64},
        )
        with self.assertRaisesRegex(ValueError, "overwrite"):
            make_submission(source, output, self.root)

    def test_incomplete_run_never_fills_or_opens_a_fresh_environment(self):
        source, output = self.root / "partial.jsonl", self.root / "submission.jsonl"
        write_rows(source, [prediction()])
        with (
            patch("lifemate.data.load_runtime") as loader,
            self.assertRaisesRegex(ValueError, "run.json"),
        ):
            make_submission(source, output, self.root)
        loader.assert_not_called()
        source.with_suffix(".run.json").write_text(
            json.dumps(
                {"status": "running", "config": {"split": "public_test"}, "samples": 2}
            )
        )
        write_rows(source.with_suffix(".traces.jsonl"), [{"id": self.ids[0]}])
        with (
            patch("lifemate.data.load_runtime") as loader,
            self.assertRaisesRegex(ValueError, "incomplete"),
        ):
            make_submission(source, output, self.root)
        loader.assert_not_called()
        self.assertFalse(output.exists())

    def test_complete_metadata_with_missing_selected_prediction_still_cannot_fill(self):
        source, output = self.root / "lost.jsonl", self.root / "submission.jsonl"
        write_rows(source, [prediction()])
        source.with_suffix(".run.json").write_text(
            json.dumps(
                {
                    "status": "complete",
                    "config": {"split": "public_test"},
                    "samples": 2,
                    "selection_sha256": hashlib.sha256(
                        "\n".join(self.ids).encode()
                    ).hexdigest(),
                    "dataset_sha256": hashlib.sha256(
                        (self.root / "public_test/public_test.jsonl").read_bytes()
                    ).hexdigest(),
                }
            )
        )
        write_rows(source.with_suffix(".traces.jsonl"), [{"id": self.ids[0]}])
        with (
            patch("lifemate.data.load_runtime") as loader,
            self.assertRaisesRegex(ValueError, "selection/provenance"),
        ):
            make_submission(source, output, self.root)
        loader.assert_not_called()

    def test_duplicate_unknown_corrupt_predictions_are_not_silently_filled(self):
        for rows in [
            [prediction(), prediction()],
            [prediction("unknown")],
            [{"id": self.ids[0]}],
        ]:
            initial = Mock()
            with self.assertRaises(ValueError):
                convert(rows, self.ids, self.spec, self.catalog, initial)
            initial.assert_not_called()

    def test_optional_hash_is_removed_only_when_official_sample_omits_it(self):
        spec = {"fields": ["id", "tool_calls"], "hash_length": None}
        initial = Mock()
        result, missing = convert([prediction()], self.ids, spec, self.catalog, initial)
        self.assertEqual(set(result[0]), {"id", "tool_calls"})
        self.assertEqual(result[1], {"id": self.ids[1], "tool_calls": []})
        self.assertEqual(missing, 1)
        initial.assert_not_called()


if __name__ == "__main__":
    unittest.main()
