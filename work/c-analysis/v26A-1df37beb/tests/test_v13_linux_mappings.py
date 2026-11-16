"""Synthetic Linux ranges exercise file ownership and native address permissions."""

from __future__ import annotations

import copy
import unittest

import v13_linux_mappings as mappings


def fixture():
    path = "/cache/space name/image.so"
    file = {
        "path": path,
        "resolved_path": path,
        "sha256": "a" * 64,
        "bytes": 16384,
        "status": "ok",
        "stable_during_read": True,
        "device": 0x802,
        "inode": 17,
    }
    raw = (
        f"1000-2000 r--p 0000 08:02 17 {path}\n"
        f"3000-4000 r-xp 1000 08:02 17 {path}\n"
        f"4000-5000 rw-p 3000 08:02 17 {path}\n"
        "9000-a000 r-xp 0000 08:02 88 /ordinary/system.so\n"
    ).encode()
    loads = [
        {
            "load_index": 0,
            "file": file,
            "exports": {
                "launch": {
                    "kind": "function",
                    "native": {"path": path, "address": 0x3100, "image_base": 0x1000},
                },
                "PyCUtensorMap": {
                    "kind": "static_type",
                    "native": {"path": path, "address": 0x4100, "image_base": 0x1000},
                },
            },
        }
    ]
    return raw, loads, {path: copy.deepcopy(file)}


class LinuxMappingsTests(unittest.TestCase):
    def test_ranges_spaces_and_distinct_text_data_permissions(self):
        raw, loads, files = fixture()
        report = mappings.bind(raw, "/cache", loads, current_files=files)
        self.assertTrue(report["accepted"])
        self.assertEqual(report["images"][loads[0]["file"]["path"]], [0, 1, 2])
        self.assertEqual([row["address_mapping"] for row in report["bindings"]], [1, 2])
        self.assertNotEqual(
            report["rows"][1]["start"] - report["rows"][1]["offset"], 0x1000
        )

    def test_mapping_record_refusals(self):
        raw, loads, files = fixture()
        cases = [
            raw.replace(b"r-xp", b"r--p", 1),
            raw.replace(b"rw-p", b"---p", 1),
            raw.replace(b"08:02", b"08:03", 1),
            raw.replace(b"17 /cache", b"18 /cache", 1),
            raw.replace(b"image.so", b"image.so (deleted)", 1),
            raw.replace(b"3000-4000", b"1000-4000"),
            raw + raw.splitlines(keepends=True)[-1],
            raw.replace(b"3000-4000", b"4000-3000"),
            raw.replace(b"9000-a000", b"malformed"),
            raw.replace(b"image.so", b"unknown.so", 1),
            raw.replace(b"4000-5000 rw-p", b"4000-5000 --xp"),
        ]
        for changed in cases:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                mappings.bind(changed, "/cache", loads, current_files=files)

    def test_captured_and_current_identity_refusals(self):
        for field, value in (
            ("address", 0),
            ("address", 0x2000),
            ("image_base", 0x9000),
            ("path", "/foreign.so"),
        ):
            raw, loads, files = fixture()
            loads[0]["exports"]["launch"]["native"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                mappings.bind(raw, "/cache", loads, current_files=files)
        for field, value in (
            ("sha256", "b" * 64),
            ("inode", 18),
            ("stable_during_read", False),
        ):
            raw, loads, files = fixture()
            next(iter(files.values()))[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                mappings.bind(raw, "/cache", loads, current_files=files)


if __name__ == "__main__":
    unittest.main()
