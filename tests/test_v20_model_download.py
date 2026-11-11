import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_model_download import download_model, retry_delay


class DownloadTests(unittest.TestCase):
    def error(self, status=429, retry="121"):
        cause = RuntimeError("Retry after 276 seconds")
        cause.response = SimpleNamespace(
            status_code=status, headers={"Retry-After": retry}
        )
        wrapper = RuntimeError("No local snapshot")
        wrapper.__cause__ = cause
        return wrapper

    def test_wrapped_throttle_obeys_server_delay_then_keeps_revision(self):
        download = Mock(side_effect=[self.error(), "saved"])
        sleeps = []
        model = {"base_model": "model", "base_revision": "immutable"}
        result = download_model(
            model,
            "destination",
            900,
            download=download,
            clock=lambda: sum(sleeps),
            sleep=sleeps.append,
        )
        self.assertEqual(result, "saved")
        self.assertEqual(sum(sleeps), 277)
        self.assertTrue(all(s <= 60 for s in sleeps))
        self.assertEqual(download.call_args_list[0], download.call_args_list[1])
        self.assertEqual(download.call_args.kwargs["revision"], "immutable")

    def test_no_retry_for_auth_missing_model_or_non_http_failures(self):
        for status in (401, 403, 404, None):
            error = self.error(status)
            download, sleep = Mock(side_effect=error), Mock()
            with self.assertRaises(RuntimeError):
                download_model(
                    {"base_model": "m", "base_revision": "r"},
                    "p",
                    900,
                    download=download,
                    clock=lambda: 0,
                    sleep=sleep,
                )
            self.assertEqual(download.call_count, 1)
            sleep.assert_not_called()

    def test_deadline_prevents_wait_and_retry_exhaustion_is_bounded(self):
        download, sleep = Mock(side_effect=self.error()), Mock()
        with self.assertRaises(TimeoutError):
            download_model(
                {"base_model": "m", "base_revision": "r"},
                "p",
                200,
                download=download,
                clock=lambda: 0,
                sleep=sleep,
            )
        sleep.assert_not_called()
        with self.assertRaises(RuntimeError):
            download_model(
                {"base_model": "m", "base_revision": "r"},
                "p",
                10000,
                download=download,
                clock=lambda: 0,
                sleep=sleep,
            )
        self.assertEqual(download.call_count, 7)

    def test_cycle_and_invalid_header_are_safe(self):
        error = RuntimeError("temporary")
        error.response = SimpleNamespace(
            status_code=503, headers={"Retry-After": "invalid"}
        )
        error.__cause__ = error
        self.assertEqual(retry_delay(error, 1), 3)
