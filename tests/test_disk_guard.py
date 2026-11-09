import contextlib
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from disk_guard import apply_copy, inventory, level, main, relative_file


class DiskGuardTests(unittest.TestCase):
    def fixture(self, root, session="P", status="done"):
        root = root.resolve()
        handoff = root / "outputs/handoff"
        handoff.mkdir(parents=True)
        (handoff / "kaggle-claims.json").write_text(
            json.dumps(
                {
                    "claims": [
                        {
                            "job": "test-push",
                            "session": session,
                            "status": status,
                            "submitted_at": "then",
                        }
                    ]
                }
            )
        )
        target = root / "outputs/kaggle/test-push/payload/weights.bin"
        source = root / "models/hf-qwen3.5-4b/weights.bin"
        for p in (target, source):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"a" * 2**20)
            os.utime(p, (time.time() - 10000,) * 2)
        return root, str(target.relative_to(root)), str(source.relative_to(root))

    def test_disk_boundaries(self):
        self.assertEqual(level(200), "NORMAL")
        self.assertIn("CLEAN", level(199.99))
        self.assertIn("CLEAN", level(120))
        self.assertIn("NO_NEW", level(119.99))
        self.assertIn("NO_NEW", level(60))
        self.assertEqual(level(59.99), "STOP_MAC_JOBS")

    def test_v181_checkpoints_remain_protected_after_candidate_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, source = self.fixture(Path(tmp), session="R")
            folder = root / "models/ckpt/rejected-run/step-30"
            folder.mkdir(parents=True)
            for name in ("adapter_model.safetensors", "optimizer.pt"):
                path = folder / name
                path.write_bytes(b"a" * 2**20)
                os.utime(path, (time.time() - 10000,) * 2)
            (root / "outputs/handoff/candidates.json").write_text(
                json.dumps(
                    {"candidates": [{"status": "rejected", "path": "models/ckpt"}]}
                )
            )
            rows = [
                r
                for r in inventory(root, "R")["files"]
                if r["path"].startswith("models/ckpt/")
            ]
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertIn("BEST-or-live-reference", row["blocked"])
                with self.assertRaisesRegex(ValueError, "eligible"):
                    apply_copy(root, "R", row["path"], source)
                self.assertTrue((root / row["path"]).is_file())

    def test_default_dry_run_never_changes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, _ = self.fixture(Path(tmp))
            before = {
                str(p.relative_to(root)): p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            }
            with contextlib.redirect_stdout(io.StringIO()) as out:
                main(["--root", str(root)])
            self.assertEqual(json.loads(out.getvalue())["mode"], "dry-run")
            after = {
                str(p.relative_to(root)): p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            }
            self.assertEqual(before, after)

    def test_live_and_other_session_never_eligible(self):
        for session, status in [("R", "done"), ("P", "running"), ("P", "claimed")]:
            with (
                self.subTest(session=session, status=status),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root, target, source = self.fixture(Path(tmp), session, status)
                self.assertTrue(inventory(root)["files"][0]["blocked"])
                with self.assertRaisesRegex(ValueError, "eligible"):
                    apply_copy(root, "P", target, source)
                self.assertTrue((root / target).exists())

    def test_symlink_traversal_and_outside_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, target, _ = self.fixture(Path(tmp))
            (root / "shortcut").symlink_to(root / "outputs", target_is_directory=True)
            for value in (
                str(root / target),
                "../outside",
                "shortcut/kaggle/test-push/payload/weights.bin",
            ):
                with self.assertRaises(ValueError):
                    relative_file(root, value)

    def test_apply_writes_hash_tombstone_and_ledger_keeps_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, target, source = self.fixture(Path(tmp))
            meta = (root / target).parent / "run.json"
            meta.write_text('{"keep":true}')
            os.utime(meta, (time.time() - 10000,) * 2)
            with (
                patch("disk_guard.subprocess.check_output", return_value=b""),
                patch(
                    "disk_guard.subprocess.run",
                    return_value=subprocess.CompletedProcess([], 1, "", ""),
                ),
            ):
                result = apply_copy(root, "P", target, source)
            self.assertFalse((root / target).exists())
            self.assertTrue((root / source).exists())
            self.assertEqual(meta.read_text(), '{"keep":true}')
            self.assertEqual(len(result["sha256"]), 64)
            self.assertEqual(
                json.loads((root / (target + ".DELETED.json")).read_text()), result
            )
            self.assertEqual(
                len((root / "outputs/cleanup/ledger.jsonl").read_text().splitlines()), 1
            )
            self.assertFalse((root / "outputs/handoff/disk-cleanup.lockdir").exists())

    def test_tracked_open_and_hash_mismatch_keep_original(self):
        for failure in ("tracked", "open", "hash"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root, target, source = self.fixture(Path(tmp))
                if failure == "hash":
                    (root / source).write_bytes(b"different")
                with (
                    patch(
                        "disk_guard.subprocess.check_output",
                        return_value=(target.encode() if failure == "tracked" else b""),
                    ),
                    patch(
                        "disk_guard.subprocess.run",
                        return_value=subprocess.CompletedProcess(
                            [], 0 if failure == "open" else 1, "", ""
                        ),
                    ),
                    self.assertRaises(ValueError),
                ):
                    apply_copy(root, "P", target, source)
                self.assertTrue((root / target).exists())
                self.assertFalse((root / (target + ".DELETED.json")).exists())

    def test_existing_cleanup_and_mac_locks_are_respected(self):
        for name in ("disk-cleanup.lockdir", "mac-model.lockdir"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root, target, source = self.fixture(Path(tmp))
                lock = root / "outputs/handoff" / name
                lock.mkdir()
                with self.assertRaises((FileExistsError, ValueError)):
                    apply_copy(root, "P", target, source)
                self.assertTrue(lock.exists())
                self.assertTrue((root / target).exists())
