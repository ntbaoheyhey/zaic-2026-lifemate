import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from v22_asr_publish_prepare import allocate, dataset_request, digest, notebook


class PublicationPreparationTests(unittest.TestCase):
    def fixture(self, root):
        export = root / "export.json"
        record = {
            "name": "W-PM",
            "kind": "whisper",
            "revision": "released-revision",
            "licence": "BSD-3-Clause",
            "release_date": "2024-02-18",
            "parameters_conservative": 763857920,
            "status": "EXPORTED_SANITY_PENDING",
            "files_sha256": {"config.json": "a" * 64, "model.safetensors": "b" * 64},
            "files_bytes": {"config.json": 123, "model.safetensors": 456},
        }
        export.write_text(json.dumps(record))
        sanity = root / "sanity.json"
        sanity.write_text(
            json.dumps({"clips": 20, "empty": 0, "export_sha256": digest(export)})
        )
        return export, sanity, record

    def api(self, calls, fail_at=None):
        def start(request):
            calls.append(request.name)
            if len(calls) == fail_at:
                raise ConnectionError("fixture transport failure")
            return SimpleNamespace(
                create_url="https://example.invalid/slot/" + request.name,
                token="local-create-" + request.name,
            )

        @contextmanager
        def client():
            yield SimpleNamespace(
                blobs=SimpleNamespace(
                    blob_api_client=SimpleNamespace(start_blob_upload=start)
                )
            )

        return SimpleNamespace(build_kaggle_client=client)

    def test_interrupted_allocation_resumes_without_replacing_existing_slots(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            export, sanity, _ = self.fixture(root)
            slots, calls = root / "slots.json", []
            with self.assertRaises(ConnectionError):
                allocate(
                    self.api(calls, fail_at=2),
                    export,
                    sanity,
                    slots,
                    vietnamese_review_passed=True,
                )
            self.assertEqual(
                list(json.loads(slots.read_text())["files"]), ["config.json"]
            )
            calls.clear()
            plan = allocate(
                self.api(calls), export, sanity, slots, vietnamese_review_passed=True
            )
            self.assertEqual(calls, ["model.safetensors"])
            self.assertEqual(slots.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("local-create-", json.dumps(plan))
            self.assertEqual(len(notebook(b"print('fixture')", plan)["cells"]), 1)
            with self.assertRaisesRegex(ValueError, "scoped worker"):
                notebook(b"print('fixture')", {**plan, "token": "account-secret"})

    def test_unreviewed_or_changed_sanity_allocates_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            export, sanity, _ = self.fixture(root)
            calls = []
            with self.assertRaisesRegex(ValueError, "Vietnamese review"):
                allocate(
                    self.api(calls),
                    export,
                    sanity,
                    root / "slots.json",
                    vietnamese_review_passed=False,
                )
            sanity.write_text(json.dumps({"clips": 20, "empty": 1}))
            with self.assertRaisesRegex(ValueError, "Vietnamese review"):
                allocate(
                    self.api(calls),
                    export,
                    sanity,
                    root / "slots.json",
                    vietnamese_review_passed=True,
                )
            self.assertEqual(calls, [])

    def test_only_complete_exact_upload_can_create_a_private_dataset(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            export, sanity, record = self.fixture(root)
            slots = root / "slots.json"
            allocate(self.api([]), export, sanity, slots, vietnamese_review_passed=True)
            receipt = {
                "status": "UPLOADED_DATASET_CREATE_PENDING",
                "export_sha256": digest(export),
                "files_sha256": record["files_sha256"],
                "files_bytes": record["files_bytes"],
                "api_credentials_received": False,
                "weights_downloaded_to_mac": False,
            }
            request = dataset_request(
                "fixture-owner", "final-asr", export, slots, receipt
            )
            self.assertTrue(request.is_private)
            self.assertEqual(len(request.files), 2)
            for changed in (
                {**receipt, "files_bytes": {}},
                {**receipt, "status": "RUNNING"},
                {**receipt, "export_sha256": "c" * 64},
                {**receipt, "api_credentials_received": True},
            ):
                with self.assertRaisesRegex(ValueError, "completion"):
                    dataset_request(
                        "fixture-owner", "final-asr", export, slots, changed
                    )

    def test_changed_export_cannot_reuse_creation_tokens(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            export, sanity, record = self.fixture(root)
            slots, calls = root / "slots.json", []
            allocate(
                self.api(calls), export, sanity, slots, vietnamese_review_passed=True
            )
            record["files_sha256"]["model.safetensors"] = "c" * 64
            export.write_text(json.dumps(record))
            sanity.write_text(
                json.dumps({"clips": 20, "empty": 0, "export_sha256": digest(export)})
            )
            calls.clear()
            with self.assertRaisesRegex(ValueError, "different export"):
                allocate(
                    self.api(calls),
                    export,
                    sanity,
                    slots,
                    vietnamese_review_passed=True,
                )
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
