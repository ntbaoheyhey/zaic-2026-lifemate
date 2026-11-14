"""Reject changed or ambiguous reproduction inputs without inventing versions."""

import base64
import hashlib
import json
import tempfile
import unittest
import zlib
from pathlib import Path

from resource_membership import digest, verify


def write(path, value):
    path.write_text(json.dumps(value))


class ResourceMembershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.staging = self.root / "staging"
        folder = self.staging / "input"
        folder.mkdir(parents=True)
        self.folder = folder
        write(folder / "dataset-metadata.json", {"id": "owner/input"})
        content = b'{"invented": true}'
        pin = hashlib.sha256(content).hexdigest()
        asset = folder / "asset.zlib"
        asset.write_bytes(
            zlib.compress(
                json.dumps(
                    {"pools/example.jsonl": base64.b64encode(content).decode()}
                ).encode()
            )
        )
        plan = {
            "job": "fixture-job",
            "files": {},
            "pins": {"pools/example.jsonl": pin},
            "external_assets": [{"name": asset.name, "sha256": digest(asset)}],
            "config": {"pool_pins": {"example": pin}, "arm": {"seed": 2026}},
        }
        self.plan = self.root / "plan.json"
        write(self.plan, plan)
        (folder / "v22-plan.zlib").write_bytes(zlib.compress(self.plan.read_bytes()))
        (folder / "v22-worker.py").write_text('print("fixture")\n')
        self.uploads = self.root / "uploads.json"
        self.refresh_upload()
        self.notebook = self.root / "notebook.json"
        write(
            self.notebook,
            {
                "cells": [
                    {
                        "source": [
                            repr(
                                [
                                    digest(self.plan),
                                    digest(folder / "v22-plan.zlib"),
                                    digest(folder / "v22-worker.py"),
                                ]
                            )
                        ]
                    }
                ]
            },
        )
        self.provenance = self.root / "provenance.json"
        write(
            self.provenance,
            {"job": plan["job"], "file_pins": plan["pins"], **plan["config"]},
        )
        self.metadata = self.root / "metadata.json"
        write(self.metadata, {"dataset_sources": ["owner/input"]})

    def refresh_upload(self):
        files = [p for p in self.folder.iterdir() if p.name != "dataset-metadata.json"]
        write(
            self.uploads,
            {
                "datasets": {
                    "input": {
                        "ref": "owner/input",
                        "pins": {p.name: digest(p) for p in files},
                        "bytes": sum(p.stat().st_size for p in files),
                        "time": "recorded-time",
                    }
                }
            },
        )

    def run_check(self):
        return verify(
            self.uploads,
            self.staging,
            self.plan,
            self.notebook,
            self.provenance,
            self.metadata,
        )

    def test_success_is_not_remote_version_or_leak_clearance(self):
        result = self.run_check()
        self.assertEqual(result["status"], "PASS_LOCAL_MEMBERSHIP_VERSION_OPEN")
        self.assertEqual(result["expanded_files"], 1)
        self.assertIsNone(result["resources"][0]["revision"])
        self.assertNotIn("leak_check", result)
        self.assertNotIn("invented", json.dumps(result))

    def test_changed_bytes_and_unrecorded_members_fail(self):
        path = self.folder / "v22-worker.py"
        original = path.read_bytes()
        path.write_text('print("changed")\n')
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.run_check()
        path.write_bytes(original)
        (self.folder / "extra.txt").write_text("unrecorded")
        with self.assertRaisesRegex(ValueError, "membership"):
            self.run_check()

    def test_runtime_pin_mismatch_fails_even_when_upload_passes(self):
        runtime = json.loads(self.provenance.read_text())
        runtime["file_pins"] = {}
        write(self.provenance, runtime)
        with self.assertRaisesRegex(ValueError, "Runtime input provenance"):
            self.run_check()

    def test_ambiguous_staging_and_duplicate_attachments_fail(self):
        duplicate = self.staging / "duplicate"
        duplicate.mkdir()
        write(duplicate / "dataset-metadata.json", {"id": "owner/input"})
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.run_check()
        (duplicate / "dataset-metadata.json").unlink()
        write(self.metadata, {"dataset_sources": ["owner/input", "owner/input"]})
        with self.assertRaisesRegex(ValueError, "Duplicate attached"):
            self.run_check()

    def test_notebook_must_bind_plan_and_worker(self):
        write(self.notebook, {"cells": [{"source": ["pass"]}]})
        with self.assertRaisesRegex(ValueError, "Notebook"):
            self.run_check()

    def test_symlink_members_fail(self):
        path = self.folder / "v22-worker.py"
        target = self.root / "worker.py"
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Nonregular"):
            self.run_check()


if __name__ == "__main__":
    unittest.main()
