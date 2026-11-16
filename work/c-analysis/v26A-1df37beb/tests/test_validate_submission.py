import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from submission_format import read_rows, sample_spec, trace_timeouts, validate_rows
from validate_submission import validate


def prediction(ident="synthetic-a"):
    return {
        "id": ident,
        "tool_calls": [{"name": "demo.act", "arguments": {"value": "tự tạo"}}],
        "state_hash": "a" * 64,
    }


def write_rows(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def fixture(root):
    split = root / "public_test"
    split.mkdir()
    sample = split / "sample_submission.jsonl"
    write_rows(sample, [prediction()])
    write_rows(
        split / "public_test.jsonl", [{"id": "synthetic-a"}, {"id": "synthetic-b"}]
    )
    (split / "public_test_tools_catalog.json").write_text(
        json.dumps({"apps": [{"tools": [{"name": "demo.act"}]}]})
    )
    return sample


class ValidateSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.sample = fixture(self.root)
        self.spec = sample_spec(self.sample)
        self.ids = ["synthetic-a", "synthetic-b"]
        self.rows = [prediction(ident) for ident in self.ids]
        self.catalog = {"demo.act"}

    def test_valid_utf8_and_trace_counts(self):
        self.rows[1]["tool_calls"] = []
        path, trace = self.root / "result.jsonl", self.root / "trace.jsonl"
        write_rows(path, self.rows)
        write_rows(
            trace,
            [{"id": ident, "timed_out": i == 1} for i, ident in enumerate(self.ids)],
        )
        self.assertEqual(
            validate(path, self.root, traces=trace),
            {"status": "PASS", "lines": 2, "empty_calls": 1, "timeouts": 1},
        )

    def test_missing_duplicate_unknown_and_out_of_order_ids(self):
        for rows in [
            self.rows[:1],
            [self.rows[0], self.rows[0]],
            [self.rows[0], prediction("unknown")],
            self.rows[::-1],
        ]:
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                validate_rows(rows, self.ids, self.spec, self.catalog)

    def test_fields_call_shape_and_hash(self):
        modifications = [
            lambda r: r.pop("state_hash"),
            lambda r: r.update(extra=True),
            lambda r: r.update(tool_calls={}),
            lambda r: r.update(id=123),
            lambda r: r.update(state_hash="bad"),
            lambda r: r.update(state_hash="A" * 64),
            lambda r: r["tool_calls"][0].update(name="demo.unknown"),
            lambda r: r["tool_calls"][0].update(arguments=[]),
            lambda r: r["tool_calls"][0].update(extra=True),
            lambda r: r["tool_calls"][0].pop("name"),
            lambda r: r["tool_calls"][0].update(arguments={"x": [float("nan")]}),
        ]
        for change in modifications:
            rows = copy.deepcopy(self.rows)
            change(rows[0])
            with self.assertRaises(ValueError):
                validate_rows(rows, self.ids, self.spec, self.catalog)

    def test_invalid_json_encoding_newlines_duplicates_and_nonfinite(self):
        for raw in [
            b"{broken}\n",
            b"{}",
            b"{}\r\n",
            b"\xef\xbb\xbf{}\n",
            b"\xff\n",
            b"\n",
            b"[]\n",
            b'{"a":1,"a":2}\n',
            b'{"a":NaN}\n',
            b'{"a":Infinity}\n',
            b'{"a":1e999}\n',
        ]:
            path = self.root / "invalid.jsonl"
            path.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                read_rows(path)

    def test_partial_trace_counts_observed_timeouts_and_rejects_bad_ids(self):
        path = self.root / "trace.jsonl"
        write_rows(path, [{"id": self.ids[0], "timed_out": True}])
        self.assertEqual(trace_timeouts(path, self.ids), 1)
        for rows in [
            [{"id": "unknown", "timed_out": False}],
            [{"id": self.ids[0], "timed_out": "false"}],
            [{"id": self.ids[0], "timed_out": False}] * 2,
        ]:
            write_rows(path, rows)
            with self.assertRaises(ValueError):
                trace_timeouts(path, self.ids)


if __name__ == "__main__":
    unittest.main()
