import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from check_training_jobs import parse_status, poll


class TrainingStatusTests(unittest.TestCase):
    def test_enum_and_legacy_status_and_invalid_response(self):
        for response in (
            'private/kernel has status "KernelWorkerStatus.RUNNING"',
            'private/kernel has status "running"',
        ):
            self.assertEqual(parse_status(response), "RUNNING")
        for response in (
            'has status "KernelWorkerStatus"',
            'has status "RUNNING.other"',
            'has status "UNKNOWN"',
            'has status "RUNNING"\nhas status "ERROR"',
        ):
            with self.assertRaises(ValueError):
                parse_status(response)

    def test_failed_poll_preserves_status_metadata_and_throttles_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state = {
                "kaggle_jobs": [{"id": "test", "account": "acc21", "status": "RUNNING"}],
                "other_session": {"reservation": "untouched"},
            }
            path.write_text(json.dumps(state))
            request = Mock(return_value=SimpleNamespace(returncode=0, stdout="bad"))
            result = poll(path, "test", "2026-11-04T02:00:00+07:00", request)
            self.assertEqual(result["error"], "ValueError")
            saved = json.loads(path.read_text())
            self.assertEqual(saved["kaggle_jobs"][0]["status"], "RUNNING")
            self.assertEqual(saved["other_session"], state["other_session"])
            for minute in (1, 10, 14):
                result = poll(
                    path, "test", f"2026-11-04T02:{minute:02}:00+07:00", request
                )
                self.assertFalse(result["queried"])
            request.assert_called_once()
            request.return_value.stdout = 'has status "KernelWorkerStatus.COMPLETE"'
            result = poll(path, "test", "2026-11-04T02:15:00+07:00", request)
            self.assertEqual(result["status"], "COMPLETE")
            saved = json.loads(path.read_text())
            self.assertNotIn("status_check_error", saved["kaggle_jobs"][0])
            result = poll(path, "test", "2026-11-04T03:00:00+07:00", request)
            self.assertFalse(result["queried"])
            self.assertEqual(request.call_count, 2)

    def test_forbidden_account_rejected_without_query_or_state_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state = {"kaggle_jobs": [{"id": "C", "account": "acc999"}]}
            path.write_text(json.dumps(state))
            before = copy.deepcopy(state)
            request = Mock()
            with self.assertRaisesRegex(ValueError, "training account"):
                poll(path, "C", "2026-11-04T02:00:00+07:00", request)
            request.assert_not_called()
            self.assertEqual(json.loads(path.read_text()), before)
