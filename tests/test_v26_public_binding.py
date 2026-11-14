"""The public manifest changes contract hashes only, after original pins pass."""

import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v208_public_worker import bound_public_manifest, stage_public_input


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class PublicInputBindingTests(unittest.TestCase):
    def fixture(self):
        data = b'{"id":"synthetic-fixture"}\n'
        manifest = {
            "index": 0,
            "count": 2,
            "samples": 317,
            "training_eligible": False,
            "reference_sha256": "original-reference",
            "spec_sha256": "original-spec",
            "selection_sha256": "fixed-selection",
            "initial_state_hashes": {"synthetic-fixture": "unchanged"},
            "files_sha256": {"data/visible.jsonl": digest(data)},
        }
        raw = json.dumps(manifest).encode()
        files = {
            "spec.json": b'{"controller":{"recover_empty_search":true}}',
            "reference.json": b'{"measurement_policy":"v22-public-measurement"}',
        }
        plan = {
            "index": 0,
            "v26_authorization": "USER-APPROVED v26-D D3",
            "input_manifest_sha256": digest(raw),
            "input_archive_sha256": "unused",
            "v26_input_binding": {
                "reference_sha256": "original-reference",
                "spec_sha256": "original-spec",
            },
            "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
            "pins": {k: digest(v) for k, v in files.items()},
        }
        return raw, plan, data

    def test_only_the_two_contract_hashes_change(self):
        raw, plan, _ = self.fixture()
        before = copy.deepcopy(plan)
        expected = json.loads(raw)
        expected.update(
            reference_sha256=plan["pins"]["reference.json"],
            spec_sha256=plan["pins"]["spec.json"],
        )
        self.assertEqual(json.loads(bound_public_manifest(raw, plan)), expected)
        self.assertEqual(plan, before)
        del plan["v26_input_binding"]
        self.assertEqual(bound_public_manifest(raw, plan), raw)

    def test_wrong_origin_authorization_shard_and_target_pin_fail(self):
        raw, plan, _ = self.fixture()
        for changed in ("origin", "authorization", "shard", "target"):
            item = copy.deepcopy(plan)
            if changed == "origin":
                item["v26_input_binding"]["spec_sha256"] = "other"
            if changed == "authorization":
                item["v26_authorization"] = "other"
            if changed == "shard":
                item["index"] = 1
            if changed == "target":
                item["pins"]["spec.json"] = "other"
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                bound_public_manifest(raw, item)
        with self.assertRaises(ValueError):
            bound_public_manifest(raw + b" ", plan)

    def test_second_round_retains_the_same_manifest_binding(self):
        raw, plan, _ = self.fixture()
        original = bound_public_manifest(raw, plan)
        plan["v26_authorization"] = "USER-APPROVED v26-D D4"
        self.assertEqual(bound_public_manifest(raw, plan), original)
        plan["v26_authorization"] = "USER-APPROVED v26-D D5"
        with self.assertRaises(ValueError):
            bound_public_manifest(raw, plan)

    def test_expanded_input_is_verified_before_rebinding(self):
        raw, plan, data = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "mounted"
            (source / "data").mkdir(parents=True)
            (source / "manifest.json").write_bytes(raw)
            (source / "data/visible.jsonl").write_bytes(data)
            receipt = stage_public_input(source, root / "stage", plan)
            self.assertTrue(receipt["input_file_pins_unchanged"])
            self.assertEqual(
                receipt["bound_manifest_sha256"],
                digest(bound_public_manifest(raw, plan)),
            )
            self.assertEqual((root / "stage/data/visible.jsonl").read_bytes(), data)
            self.assertEqual((source / "manifest.json").read_bytes(), raw)
            (source / "data/visible.jsonl").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Expanded public input changed"):
                stage_public_input(source, root / "bad-stage", plan)
            self.assertFalse((root / "bad-stage").exists())


if __name__ == "__main__":
    unittest.main()
