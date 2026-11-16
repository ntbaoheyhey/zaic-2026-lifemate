import unittest
from datetime import datetime
from unittest.mock import Mock

from v24_session_stop import guard, redirect_session_id


class SessionStopTests(unittest.TestCase):
    def setUp(self):
        self.claim = {
            "job": "fixture",
            "account": "acc10",
            "session": "V24A",
            "kernel_slug": "fixture/notebook",
            "notebook_version": 1,
            "status": "running",
        }
        self.receipt = {
            **self.claim,
            "kernel_session_id": 1234,
            "stop_at": "2026-11-15T01:40:00+07:00",
            "stop_before": "2026-11-15T02:00:00+07:00",
        }
        self.at = datetime.fromisoformat("2026-11-15T01:45:00+07:00")
        self.backend = Mock()
        self.backend.status.return_value = "RUNNING"
        self.backend.session_id.return_value = 1234

    def test_only_exact_public_download_redirect_is_accepted(self):
        self.assertEqual(
            redirect_session_id(
                302, "https://api.kaggle.com/v1/kernels/output/download_zip/1234"
            ),
            1234,
        )
        for status, path in (
            (200, "/v1/kernels/output/download_zip/1234"),
            (302, "https://other.example/v1/kernels/output/download_zip/1234"),
            (302, "/code/fixture/notebook/1234"),
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                redirect_session_id(status, path)

    def test_before_window_no_remote_requests_or_cancellation(self):
        result = guard(
            self.receipt,
            self.claim,
            datetime.fromisoformat("2026-11-14T21:00:00+07:00"),
            self.backend,
        )
        self.assertEqual(result["status"], "NOT_DUE")
        self.assertEqual(self.backend.mock_calls, [])

    def test_other_lane_changed_account_or_version_refused(self):
        for changes in (
            {"session": "V25D"},
            {"account": "acc12"},
            {"notebook_version": 2},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                guard(self.receipt, {**self.claim, **changes}, self.at, self.backend)
        self.backend.cancel.assert_not_called()

    def test_terminal_job_is_never_cancelled(self):
        self.backend.status.return_value = "COMPLETE"
        result = guard(self.receipt, self.claim, self.at, self.backend)
        self.assertEqual(result["status"], "COMPLETE")
        self.backend.cancel.assert_not_called()

    def test_changed_remote_session_is_never_cancelled(self):
        self.backend.session_id.return_value = 5678
        with self.assertRaisesRegex(ValueError, "Live session differs"):
            guard(self.receipt, self.claim, self.at, self.backend)
        self.backend.cancel.assert_not_called()

    def test_due_exact_session_is_cancelled_once(self):
        result = guard(self.receipt, self.claim, self.at, self.backend)
        self.backend.cancel.assert_called_once_with(1234)
        self.assertEqual(result["status"], "CANCEL_REQUESTED")
        self.assertFalse(result["deadline_missed"])
        result = guard({**self.receipt, **result}, self.claim, self.at, self.backend)
        self.assertFalse(result["cancel_called"])
        self.backend.cancel.assert_called_once_with(1234)

    def test_api_failure_is_not_recorded_as_success(self):
        self.backend.cancel.side_effect = RuntimeError("refused")
        with self.assertRaisesRegex(RuntimeError, "refused"):
            guard(self.receipt, self.claim, self.at, self.backend)


if __name__ == "__main__":
    unittest.main()
