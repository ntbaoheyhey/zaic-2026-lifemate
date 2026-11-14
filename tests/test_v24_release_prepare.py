import base64
import copy
import hashlib
import json
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from v24_release_prepare import notebook, overlay, prepare, restore
from v24_release_qualification import ids_sha256, panel_contract
from v24_release_worker import assemble_panel, command, mount_alias


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class ReleaseStagingTests(unittest.TestCase):
    def test_measured_reference_stages_production_defaults_without_mutating_contract(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, baseline = root / "repo", root / "baseline"
            source = repo / "scripts/v24_release_worker.py"
            source.parent.mkdir(parents=True)
            source.write_text("# Invented source fixture\n")
            baseline.mkdir()
            dockerfile = baseline / "Dockerfile"
            dockerfile.write_text("FROM scratch\n")
            old = {"status": "sealed", "source_sha256": {"Dockerfile": sha(dockerfile.read_bytes())}}
            (baseline / "release.json").write_text(json.dumps(old))
            contract = {
                "controller": {"controller": "native", "timeout": 50,
                               "fewshot_token_budget": 0, "min_generation_seconds": 3.0,
                               "block_repeated_calls": True},
                "packages": {"torch": "2.11.0"}, "spec_sha256": "spec-pin",
                "public_result": {"public_sha256": "public-pin"},
            }
            original = copy.deepcopy(contract)
            rows = [{"id": f"invented-{i:04d}"} for i in range(634)]
            with patch("v24_release_prepare.subprocess.run"), patch(
                "v24_release_prepare.subprocess.check_output",
                side_effect=["source-commit\n", "scripts/v24_release_worker.py\n"],
            ):
                release = prepare(repo, baseline, root / "context", contract, rows)
            self.assertEqual(release["status"], "source-only")
            self.assertEqual(release["controller"]["timeout"], 30)
            self.assertEqual(release["controller"]["soft_deadline_seconds"], 27)
            self.assertEqual(release["controller"]["min_generation_seconds"], 3.0)
            self.assertTrue(release["controller"]["block_repeated_calls"])
            self.assertEqual(contract, original)
            self.assertEqual(json.loads((baseline / "release.json").read_text()), old)
            self.assertEqual(json.loads((root / "context/release.json").read_text()), release)
            invalid = copy.deepcopy(contract)
            invalid["controller"]["timeout"] = 60
            with self.assertRaisesRegex(ValueError, "hard budget"):
                prepare(repo, baseline, root / "invalid", invalid, rows)
            self.assertFalse((root / "invalid").exists())


class ReleaseTransportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.base = self.root / "p0-plan.zlib"
        original = {"scripts/stable.py": b"STABLE = True\n", "scripts/changed.py": b"OLD = True\n"}
        self.base.write_bytes(zlib.compress(json.dumps({
            "files": {key: base64.b64encode(raw).decode() for key, raw in original.items()},
            "pins": {key: sha(raw) for key, raw in original.items()},
        }).encode()))
        self.context = self.root / "context"
        self.contents = {
            "package/scripts/stable.py": original["scripts/stable.py"],
            "package/scripts/changed.py": b"UPDATED = True\n",
            "package/scripts/new.py": b"NEW = True\n",
            "predict.sh": b"#!/bin/sh\nexit 0\n",
        }
        for name, raw in self.contents.items():
            path = self.context / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        self.release = {"source_sha256": {key: sha(raw) for key, raw in self.contents.items()}}
        (self.context / "release.json").write_text(json.dumps(self.release))

    def test_overlay_reconstructs_every_frozen_byte_without_old_or_extra_files(self):
        payload = overlay(self.context, self.base, sha(self.base.read_bytes()))
        self.assertNotIn("package/scripts/stable.py", payload["overrides"])
        destination = self.root / "restored"
        restore(payload, self.base, destination)
        self.assertEqual((destination / "release.json").read_bytes(),
                         (self.context / "release.json").read_bytes())
        for name, raw in self.contents.items():
            self.assertEqual((destination / name).read_bytes(), raw)
        self.assertTrue((destination / "predict.sh").stat().st_mode & 0o111)
        plan = {"job": "fixture", "hard_wall_seconds": 1800, "physical_gpu_hour_cap": 1.0}
        result = notebook(payload, plan)
        compile("".join(result["cells"][0]["source"]), "remote-notebook", "exec")
        self.assertLess(len(json.dumps(result).encode()), 1_000_000)

    def test_changed_transport_or_traversal_fails_before_writing_payload(self):
        payload = overlay(self.context, self.base, sha(self.base.read_bytes()))
        changed = copy.deepcopy(payload)
        changed["overrides"]["package/scripts/changed.py"] = "TAMPERED = True\n"
        unsafe = copy.deepcopy(payload)
        manifest = json.loads(unsafe["release"])
        manifest["source_sha256"]["../escaped.py"] = sha(b"bad")
        unsafe["release"] = json.dumps(manifest)
        unsafe["overrides"]["../escaped.py"] = "bad"
        for index, bad in enumerate((changed, unsafe)):
            destination = self.root / f"rejected-{index}"
            with self.assertRaises(ValueError):
                restore(bad, self.base, destination)
            self.assertFalse(destination.exists())
        (self.context / "package/scripts/new.py").write_text("CHANGED = True\n")
        with self.assertRaises(ValueError):
            overlay(self.context, self.base, sha(self.base.read_bytes()))


class MountedPanelTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.roots = [self.root / f"part-{index}" for index in (0, 1)]
        self.rows = [{"id": f"invented-{index:04d}", "audio": "audio/absent.wav"}
                     for index in range(634)]
        for index, root in enumerate(self.roots):
            rows = self.rows[index * 317:(index + 1) * 317]
            contents = {
                "data/public_test/public_test.jsonl": "".join(json.dumps(row) + "\n" for row in rows),
                "data/public_test/public_test_tools_catalog.json": '{"apps": []}',
                "data/public_test/zaic_tools/__init__.py": "# Invented fixture runtime\n",
            }
            pins = {}
            for name, value in contents.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value)
                pins[name] = sha(target.read_bytes())
            (root / "manifest.json").write_text(json.dumps({
                "index": index, "samples": 317, "selection_sha256": ids_sha256(rows),
                "files_sha256": pins,
            }))

    def test_both_halves_reconstruct_the_full_panel_before_selection(self):
        destination = self.root / "data"
        receipt = assemble_panel(self.roots, destination, panel_contract(self.rows))
        rows = [json.loads(line) for line in
                (destination / "public_test/public_test.jsonl").read_text().splitlines()]
        self.assertEqual(rows, self.rows)
        self.assertEqual(receipt["samples"], 634)
        self.assertEqual(receipt["files"], 2)
        self.assertFalse((destination / "manifest.json").exists())
        with self.assertRaises(ValueError):
            assemble_panel(self.roots, destination, panel_contract(self.rows))

    def test_partial_reordered_or_changed_runtime_cannot_be_used_for_parity(self):
        for index, roots in enumerate((self.roots[:1], list(reversed(self.roots)))):
            with self.assertRaises(ValueError):
                assemble_panel(roots, self.root / f"invalid-{index}", panel_contract(self.rows))
        name = "data/public_test/zaic_tools/__init__.py"
        path = self.roots[1] / name
        path.write_text("# Different supplied runtime\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            assemble_panel(self.roots, self.root / "tampered", panel_contract(self.rows))
        manifest_path = self.roots[1] / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files_sha256"][name] = sha(path.read_bytes())
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "disagree"):
            assemble_panel(self.roots, self.root / "conflicting", panel_contract(self.rows))

    def test_commands_cannot_enable_unregistered_watchdogs_or_overwrite_mounts(self):
        args = command("release", "data", "submission.jsonl", 50, 1)
        self.assertIn("--qualification-only", args)
        self.assertEqual(args[-4:], ["--qualification-watchdog", "50", "--qualification-shard", "1"])
        for seconds, shard in ((60, 0), (30, 2), (True, 1)):
            with self.assertRaises(ValueError):
                command("release", "data", "submission.jsonl", seconds, shard)
        target = self.root / "unrelated"
        target.mkdir()
        with self.assertRaisesRegex(ValueError, "Preserve"):
            mount_alias(target, self.root / "output")


if __name__ == "__main__":
    unittest.main()
