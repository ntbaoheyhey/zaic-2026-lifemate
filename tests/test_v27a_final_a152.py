"""Synthetic checks for final-public/A152 identity and unrounded parent gates."""
import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_assets import externalize
from v26a_kaggle import same_g1_controller_contract
from v26a_measure import digest
from v27a_final_a152 import matched_parent_gate, matched_spec, parent_reference


class FinalA152Tests(unittest.TestCase):
    def fixture(self):
        public = {
            "job": "v26a-final-public", "training": False, "mode": "public-audio",
            "g1_checkpoint": {"mode": "continuation", "sources_seen": 2600},
            "g1_review": {"data": "approved"}, "controller_freeze_sha256": "freeze",
            "model": "pinned-model", "packages": {"torch": "fixed"},
            "v26_flags": {"recover_empty_search": True, "date_table": True,
                          "untranslated_fallback": False}, "files": {}, "pins": {},
        }
        for name, obj in (("spec.json", {"adapter_sha256": {"weight": "fixed"}}),
                          ("reference.json", {"reference": "fixed"}),
                          ("src/lifemate/pipeline.py", {"source": "fixed"})):
            raw = json.dumps(obj).encode()
            public["files"][name] = base64.b64encode(raw).decode()
            public["pins"][name] = digest(raw)
        plan = copy.deepcopy(public)
        plan["g1_matched_public"] = {"job": public["job"], "plan_sha256": "plan-pin"}
        return plan, public

    def test_exact_public_spec_is_retained(self):
        plan, public = self.fixture()
        self.assertEqual(matched_spec(plan, public, "plan-pin"),
                         {"adapter_sha256": {"weight": "fixed"}})

    def test_partial_checkpoint_and_changed_flags_or_freeze_are_rejected(self):
        plan, public = self.fixture()
        for field, value in (
            ("g1_checkpoint", {"mode": "continuation", "sources_seen": 2596}),
            ("controller_freeze_sha256", "new-freeze"),
            ("v26_flags", {"recover_empty_search": False, "date_table": True,
                          "untranslated_fallback": False}),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                matched_spec({**plan, field: value}, public, "plan-pin")
        public["g1_checkpoint"]["sources_seen"] = 2596
        plan["g1_checkpoint"]["sources_seen"] = 2596
        with self.assertRaises(ValueError):
            matched_spec(plan, public, "plan-pin")

    def test_changed_source_dependencies_and_extra_code_are_rejected(self):
        for kind in ("source", "missing", "extra", "model", "packages"):
            plan, public = self.fixture()
            name = "src/lifemate/pipeline.py"
            if kind in {"model", "packages"}:
                plan[kind] = "changed"
            elif kind == "missing":
                del plan["files"][name]
            else:
                if kind == "extra":
                    name = "src/lifemate/unreviewed.py"
                raw = b"changed"
                plan["files"][name] = base64.b64encode(raw).decode()
                plan["pins"][name] = digest(raw)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                matched_spec(plan, public, "plan-pin")

    def test_changed_spec_and_source_plan_are_rejected(self):
        plan, public = self.fixture()
        with self.assertRaises(ValueError):
            matched_spec(plan, public, "different-plan")
        raw = b'{"adapter_sha256":{"weight":"another"}}'
        plan["files"]["spec.json"] = base64.b64encode(raw).decode()
        plan["pins"]["spec.json"] = digest(raw)
        with self.assertRaises(ValueError):
            matched_spec(plan, public, "plan-pin")

    def test_externalized_spec_is_rehydrated_and_tampering_rejected(self):
        plan, public = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            assets = Path(tmp)
            packed = externalize(plan, assets)
            self.assertNotIn("spec.json", packed["files"])
            self.assertEqual(matched_spec(packed, public, "plan-pin", assets),
                             {"adapter_sha256": {"weight": "fixed"}})
            asset = assets / packed["external_assets"][0]["name"]
            asset.write_bytes(asset.read_bytes() + b"changed")
            with self.assertRaises(ValueError):
                matched_spec(packed, public, "plan-pin", assets)

    def test_parent_reference_follows_initializer(self):
        self.assertEqual(parent_reference("v22a-f4-seg02-r02"),
                         "v26d-f4-a152-recovery-date-01")
        self.assertEqual(parent_reference("v22a-f5-seg02-r02"),
                         "v26d-f5-a152-recovery-date-v27-01")
        with self.assertRaises(ValueError):
            parent_reference("unregistered")

    def test_freeze_metadata_can_change_but_measurement_contract_cannot(self):
        previous = {
            "status": "G1_EARLY_MEASUREMENT_ONLY", "commit": "a" * 40,
            "flags": {"recover_empty_search": True, "date_table": True,
                      "untranslated_fallback": False}, "max_recovery_calls": 3,
            "code_frozen": False,
        }
        final = {**copy.deepcopy(previous), "status": "FROZEN",
                 "code_frozen": True, "time": "later", "default_configs": {}}
        self.assertTrue(same_g1_controller_contract(previous, final))
        for change in ({"commit": "b" * 40}, {"max_recovery_calls": 1},
                       {"status": "NO-GO"}, {"status": "REVOKED"},
                       {"revoked": True}, {"controller_commit": "b" * 40},
                       {"flags": None},
                       {"flags": {**final["flags"], "date_table": False}}):
            with self.subTest(change=change):
                self.assertFalse(same_g1_controller_contract(previous, final | change))

    def test_parent_policy_and_unrounded_delta_boundary(self):
        parent = {"job": "parent", "status": "MEASURED", "samples": 152,
                  "value": 89.5, "stack": {"controller": {"date_table": True}}}
        child = {**copy.deepcopy(parent), "job": "child", "value": 88.5}
        self.assertEqual(matched_parent_gate(child, parent, "parent")["verdict"], "PASS")
        child["value"] -= 0.00001
        self.assertEqual(matched_parent_gate(child, parent, "parent")["verdict"], "FAIL")
        for change in ({"job": "wrong-parent"}, {"samples": 151},
                       {"stack": {"controller": {"date_table": False}}},
                       {"value": float("nan")}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                matched_parent_gate(child, {**parent, **change}, "parent")


if __name__ == "__main__":
    unittest.main()
