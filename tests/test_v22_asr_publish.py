import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from requests.exceptions import RequestException
from v22_asr_publish import digest, upload_file, verify_export


class PublishTests(unittest.TestCase):
    def test_only_reviewed_frozen_model_files_can_be_published(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "export"
            root.mkdir()
            model = root / "model.safetensors"
            model.write_bytes(b"test model")
            record = {
                "files_sha256": {model.name: digest(model)},
                "files_bytes": {model.name: model.stat().st_size},
            }
            (root / "export.json").write_text(json.dumps(record))
            sanity = root.parent / "public-sanity/sanity.json"
            sanity.parent.mkdir()
            sanity.write_text(
                json.dumps(
                    {
                        "clips": 20,
                        "empty": 0,
                        "export_sha256": digest(root / "export.json"),
                    }
                )
            )
            plan = {
                "export_sha256": digest(root / "export.json"),
                "uploads": {model.name: "scoped-upload"},
                "reviewed_sanity_sha256": digest(sanity),
                "vietnamese_review_passed": True,
            }
            self.assertEqual(verify_export(root, plan), record)
            with self.assertRaisesRegex(ValueError, "review is incomplete"):
                verify_export(root, {**plan, "vietnamese_review_passed": False})
            with self.assertRaisesRegex(ValueError, "exactly"):
                verify_export(
                    root, {**plan, "uploads": {**plan["uploads"], "audio.wav": "slot"}}
                )
            model.write_bytes(b"tampered model")
            with self.assertRaisesRegex(ValueError, "changed"):
                verify_export(root, plan)

    def test_incomplete_stream_resumes_at_server_acknowledged_offset(self):
        calls = []

        class Session:
            def put(self, url, *, headers, timeout, data=None):
                body = data.read() if data else None
                calls.append((body, headers))
                return [
                    SimpleNamespace(status_code=503, headers={}),
                    SimpleNamespace(status_code=308, headers={"Range": "bytes=0-2"}),
                    SimpleNamespace(status_code=201, headers={}),
                ][len(calls) - 1]

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "model.safetensors"
            path.write_bytes(b"abcdef")
            upload_file(
                path,
                "https://storage.example/one-file-slot",
                Session(),
                time.monotonic() + 30,
            )
        self.assertEqual([body for body, _ in calls], [b"abcdef", None, b"def"])
        self.assertEqual(calls[-1][1]["Content-Range"], "bytes 3-5/6")

    def test_transport_exception_never_leaks_scoped_upload_url(self):
        secret = "https://storage.example/private-scoped-upload"

        class Session:
            def put(self, url, **kwargs):
                if kwargs.get("data"):
                    raise RequestException(secret)
                return SimpleNamespace(status_code=404, headers={})

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "model.safetensors"
            path.write_bytes(b"x")
            with self.assertRaises(RuntimeError) as caught:
                upload_file(path, secret, Session(), time.monotonic() + 30)
        self.assertNotIn(secret, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
