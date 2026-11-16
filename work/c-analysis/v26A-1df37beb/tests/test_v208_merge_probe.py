import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v208_merge_probe import paired_verdict
from v208_merge_worker import locate_adapter


class MergeProbeTests(unittest.TestCase):
    def setUp(self):
        self.ids = [str(i) for i in range(20)]
        rows = [
            {"id": sid, "tool_calls": [{"name": "read"}], "state_hash": "s"}
            for sid in self.ids
        ]
        self.predictions = {arm: copy.deepcopy(rows) for arm in ("merged", "unmerged")}
        self.traces = {
            arm: [{"id": sid, "elapsed_seconds": seconds} for sid in self.ids]
            for arm, seconds in (("unmerged", 10), ("merged", 8))
        }

    def test_equivalent_faster_actions_are_only_a_probe_pass(self):
        result = paired_verdict(self.ids, self.predictions, self.traces)
        self.assertEqual(result["status"], "PASS_PAIRED_PROBE")
        self.assertFalse(result["promotion"])
        self.assertFalse(result["changes_running_gate_stack"])

    def test_changed_actions_states_errors_timeouts_and_slower_output_do_not_pass(self):
        for field, value in (("tool_calls", []), ("state_hash", "other")):
            predictions = copy.deepcopy(self.predictions)
            predictions["merged"][0][field] = value
            self.assertEqual(
                paired_verdict(self.ids, predictions, self.traces)["status"],
                "FAIL_PAIRED_PROBE",
            )
        for field, value in (
            ("timed_out", True),
            ("execution_error", "bad"),
            ("elapsed_seconds", 12),
        ):
            traces = copy.deepcopy(self.traces)
            for row in traces["merged"]:
                row[field] = value
            self.assertEqual(
                paired_verdict(self.ids, self.predictions, traces)["status"],
                "FAIL_PAIRED_PROBE",
            )

    def test_partial_duplicate_or_reordered_pairs_are_rejected(self):
        for ids in (self.ids[:-1], self.ids[:-1] + [self.ids[0]], self.ids[::-1]):
            with self.assertRaises(ValueError):
                paired_verdict(ids, self.predictions, self.traces)
        self.traces["merged"][0]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            paired_verdict(self.ids, self.predictions, self.traces)

    def test_adapter_identity_requires_one_exact_remote_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source/fit/adapter"
            source.mkdir(parents=True)
            pins = {}
            for name, data in (
                ("adapter_config.json", b"{}"),
                ("adapter_model.safetensors", b"fixture"),
            ):
                (source / name).write_bytes(data)
                pins[name] = hashlib.sha256(data).hexdigest()
            self.assertEqual(locate_adapter(root, pins), source)
            (source / "adapter_model.safetensors").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                locate_adapter(root, pins)


if __name__ == "__main__":
    unittest.main()
