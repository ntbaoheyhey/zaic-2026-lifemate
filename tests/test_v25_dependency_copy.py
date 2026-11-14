import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from v25_dependency_copy import (
    RangeReader,
    check_upload,
    select_mirror,
    validate_mirror,
)


class DependencyCopyTests(unittest.TestCase):
    def response(self, payload, status=200, **headers):
        response = MagicMock()
        response.url = "https://fixture.invalid/raw"
        response.status_code = status
        response.headers = {
            "Content-Length": str(len(payload)),
            "ETag": "same",
            **headers,
        }
        response.content = payload
        response.__enter__.return_value = response
        return response

    def test_multiple_bounded_ranges_produce_the_exact_source_hash(self):
        payload = b"fixture" * (2**20)
        requested = []

        def get(url, *, headers, stream, timeout):
            self.assertTrue(stream)
            first, last = map(int, headers["Range"].removeprefix("bytes=").split("-"))
            requested.append((first, last))
            self.assertLessEqual(last - first + 1, 4 * 2**20)
            return self.response(
                payload[first : last + 1],
                206,
                **{"Content-Range": f"bytes {first}-{last}/{len(payload)}"},
            )

        reader = RangeReader(self.response(payload), len(payload), get=get)
        self.assertEqual(reader.read(0), b"")
        total = 0
        while chunk := reader.read(12 * 2**20):
            self.assertLessEqual(len(chunk), 2**20)
            total += len(chunk)
        self.assertEqual(total, len(payload))
        self.assertEqual(len(requested), 2)
        expected = {
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self.assertFalse(
            check_upload(reader, expected, 200)["local_weight_file_written"]
        )
        with self.assertRaises(ValueError):
            check_upload(reader, {**expected, "sha256": "changed"}, 200)
        with self.assertRaises(ValueError):
            check_upload(reader, expected, 503)

    def test_wrong_raw_size_is_rejected_before_any_read(self):
        get = Mock()
        with self.assertRaises(ValueError):
            RangeReader(self.response(b"abc"), 4, get=get)
        get.assert_not_called()

    def test_ignored_range_etag_change_and_truncation_cannot_be_uploaded(self):
        for bad in ("status", "etag", "range", "size", "body"):
            with self.subTest(bad=bad):
                part = self.response(b"abc", 206, **{"Content-Range": "bytes 0-2/3"})
                if bad == "status":
                    part.status_code = 200
                elif bad == "etag":
                    part.headers["ETag"] = "changed"
                elif bad == "range":
                    part.headers["Content-Range"] = "bytes 1-3/4"
                elif bad == "size":
                    part.headers["Content-Length"] = "4"
                else:
                    part.content = b"ab"
                reader = RangeReader(
                    self.response(b"abc"), 3, get=Mock(return_value=part)
                )
                with self.assertRaises(ValueError):
                    reader.read()
                self.assertEqual(reader.position, 0)

    def fixture(self):
        files = {"config.json": {"bytes": 3, "sha256": "expected"}}
        row = {
            "source": "original/pinned",
            "source_version": 1,
            "destination": "owned/zaic26-v25d-dependency-fixture",
            "dataset_id": 12,
            "files": files,
            "private": True,
            "group_editor_verified": True,
            "source_policy_changed": False,
            "local_weight_file_written": False,
        }
        return files, row

    def test_mirror_requires_original_pins_and_private_no_tensor_receipts(self):
        files, record = self.fixture()
        self.assertEqual(
            validate_mirror(record, record["source"], files), record["destination"]
        )
        for key, value in (
            ("source", "wrong"),
            ("source_version", 2),
            ("private", False),
            ("group_editor_verified", False),
            ("source_policy_changed", True),
            ("local_weight_file_written", True),
            ("destination", "other/foreign"),
            ("files", {}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_mirror({**record, key: value}, record["source"], files)

    def test_destination_read_required_and_only_forbidden_read_can_fall_back(self):
        files, record = self.fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "outputs/handoff/v22/v25D-dependencies/fixture/mirror.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps(record))
            api = MagicMock()
            metadata = Mock(return_value={"id": 12})
            with patch("v25_launch.read_dataset_file") as read:
                result = select_mirror(
                    root,
                    api,
                    metadata,
                    record["source"],
                    files,
                    "config.json",
                    root / "read",
                )
                self.assertEqual(result, record["destination"])
                read.assert_called_once()
            for status in (403, 500):
                error = RuntimeError("fixture read error")
                error.response = Mock(status_code=status)
                with patch("v25_launch.read_dataset_file", side_effect=error):
                    if status == 403:
                        self.assertIsNone(
                            select_mirror(
                                root,
                                api,
                                metadata,
                                record["source"],
                                files,
                                "config.json",
                                root / "read",
                            )
                        )
                    else:
                        with self.assertRaises(RuntimeError):
                            select_mirror(
                                root,
                                api,
                                metadata,
                                record["source"],
                                files,
                                "config.json",
                                root / "read",
                            )
            changed = copy.deepcopy(record)
            changed["files"]["config.json"]["sha256"] = "wrong"
            source.write_text(json.dumps(changed))
            with (
                patch("v25_launch.read_dataset_file") as read,
                self.assertRaises(ValueError),
            ):
                select_mirror(
                    root,
                    api,
                    metadata,
                    record["source"],
                    files,
                    "config.json",
                    root / "read",
                )
            read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
