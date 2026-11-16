import json
import tempfile
import unittest
from pathlib import Path

from export_v13_evidence import export, sha


class ExportEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bus = self.root / "bus"
        (self.bus / "tickets").mkdir(parents=True)
        (self.bus / "PIPELINE-SPEC.md").write_text(
            "Candidate; see S01b. Evidence outputs/kaggle/example/report.json.\n"
        )
        (self.bus / "DECISIONS.md").write_text("No promotion.\n")
        (self.bus / "SOURCES.jsonl").write_text(
            json.dumps({"id": "S01b", "url": "https://example.org/paper"}) + "\n"
        )
        self.ticket = {
            "id": "T-001",
            "title": "Fixture",
            "sources": ["S01b"],
            "stage": "decided",
            "result": {"private_rows": "DO_NOT_EXPORT"},
        }
        (self.bus / "tickets/T-001.json").write_text(json.dumps(self.ticket))
        (self.bus / "INBOX-ENG.md").write_text("PRIVATE_INBOX")
        self.plan = self.root / "plan.json"
        self.output = self.root / "export"
        self.freeze()

    def freeze(self):
        paths = [
            "PIPELINE-SPEC.md",
            "DECISIONS.md",
            "SOURCES.jsonl",
            "tickets/T-001.json",
        ]
        self.plan.write_text(
            json.dumps(
                {
                    "schema": 1,
                    "created_at": "2026-11-06",
                    "source_sha256": {
                        p: sha((self.bus / p).read_bytes()) for p in paths
                    },
                }
            )
        )

    def run_export(self):
        return export(self.bus, self.plan, self.output)

    def test_projection_and_receipt_bind_every_published_document(self):
        manifest = self.run_export()
        text = "".join(p.read_text() for p in self.output.iterdir())
        self.assertNotIn("DO_NOT_EXPORT", text)
        self.assertNotIn("PRIVATE_INBOX", text)
        self.assertNotIn(
            "result", json.loads((self.output / "tickets.json").read_text())[0]
        )
        for path, digest in manifest["files_sha256"].items():
            self.assertEqual(sha((self.output / path).read_bytes()), digest)
        self.assertEqual(
            (self.output / "COMPLETE").read_text().strip(),
            sha((self.output / "manifest.json").read_bytes()),
        )

    def test_existing_export_is_never_replaced(self):
        self.output.mkdir()
        sentinel = self.output / "sentinel"
        sentinel.write_text("preserve")
        with self.assertRaises(ValueError):
            self.run_export()
        self.assertEqual(sentinel.read_text(), "preserve")

    def test_changed_pin_or_ticket_membership_rejects_before_publication(self):
        (self.bus / "DECISIONS.md").write_text("new decision")
        with self.assertRaises(ValueError):
            self.run_export()
        self.assertFalse(self.output.exists())
        self.freeze()
        (self.bus / "tickets/T-002.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.run_export()
        self.assertFalse(self.output.exists())

    def test_symlink_and_nonmetadata_path_are_rejected(self):
        p = self.bus / "PIPELINE-SPEC.md"
        p.unlink()
        outside = self.root / "outside"
        outside.write_text("outside")
        p.symlink_to(outside)
        self.freeze()
        with self.assertRaises(ValueError):
            self.run_export()
        p.unlink()
        p.write_text("Candidate S01")
        self.freeze()
        plan = json.loads(self.plan.read_text())
        plan["source_sha256"]["../outside"] = sha(outside.read_bytes())
        self.plan.write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            self.run_export()

    def test_sensitive_metadata_and_missing_source_fail_closed(self):
        for content in (
            "path /Users/example/private",
            "https://example.org/?token=secret",
            "See S99",
        ):
            with self.subTest(content=content):
                (self.bus / "PIPELINE-SPEC.md").write_text(content)
                self.freeze()
                with self.assertRaises(ValueError):
                    self.run_export()
                self.assertFalse(self.output.exists())

    def test_existing_bus_lock_is_preserved(self):
        lock = self.bus / ".lockdir"
        lock.mkdir()
        with self.assertRaises(FileExistsError):
            self.run_export()
        self.assertTrue(lock.is_dir())
        self.assertFalse(self.output.exists())

    def test_duplicate_json_keys_and_unknown_source_fields_fail(self):
        source = self.bus / "SOURCES.jsonl"
        for line in ('{"id":"S01","id":"S02"}', '{"id":"S01","rows":["secret"]}'):
            source.write_text(line + "\n")
            self.freeze()
            with self.assertRaises(ValueError):
                self.run_export()
            self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
