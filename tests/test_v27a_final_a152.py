"""Synthetic checks for final-public/A152 identity and unrounded parent gates."""
import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_assets import externalize
from v26a_kaggle import same_g1_controller_contract
from v26a_measure import OVERLAYS, digest
from v27a_final_a152 import (
    checked_parent_score,
    matched_parent_gate,
    matched_spec,
    parent_reference,
    parent_score_record,
)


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

    def test_only_exact_authorized_retained_middle_contract_is_accepted(self):
        for change in ({}, {"sources_seen": 1080}, {"arm": "G1a"},
                       {"retained_from_complete_sources": 2472}, {"mode": "continuation"}):
            plan, public = self.fixture()
            checkpoint = {"mode": "retained", "arm": "G1d", "sources_seen": 1440,
                          "prefix": "fit/checkpoints/c00001440",
                          "retained_from_complete_sources": 2600} | change
            plan["g1_checkpoint"] = public["g1_checkpoint"] = checkpoint
            with self.subTest(change=change):
                if change:
                    with self.assertRaises(ValueError):
                        matched_spec(plan, public, "plan-pin")
                else:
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

    def test_d_parent_report_uses_exact_fifty_second_metric_and_spec(self):
        spec = {"controller": {"date_table": True}, "alpha": 1,
                "asr_sha256": {"asr": "pinned"}, "base_sha256": {"base": "pinned"},
                "evaluation_manifest_sha256": "panel"}
        report = {"job": "parent", "score": 87.19098883572569, "spec": spec,
                  "at_50": {"samples": 152, "watchdog": 50,
                            "value": 87.19098883572569}}
        normalized = parent_score_record(report)
        self.assertEqual(normalized["stack"], spec)
        self.assertEqual(normalized["value"], 87.19098883572569)
        for change in ({"samples": 151}, {"watchdog": 30},
                       {"value": float("nan")}, {"value": 87.19}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                parent_score_record({**report, "at_50": report["at_50"] | change})

    def test_parent_collection_and_controller_source_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            directory = repo / "outputs/kaggle/parent"
            spec = {"controller": {"date_table": True}, "alpha": 1,
                    "asr_sha256": {}, "base_sha256": {},
                    "evaluation_manifest_sha256": "panel"}
            pins = {n: digest(n.encode()) for n in OVERLAYS}

            def write(name, value):
                path = directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                raw = json.dumps(value).encode()
                path.write_bytes(raw)
                return digest(raw)

            plan_pin = write("launch/plan.local.json", {"pins": pins})
            write("launch/cpu-preflight.json", {
                "plan_sha256": plan_pin, "checkpoint_spec": spec,
                "source_overlay_sha256": pins,
            })
            provenance = write("collected/input-provenance.json", {
                "job": "parent", "spec": spec, "pins": pins,
            })
            wall = write("collected/wall-result.json", {"exit_code": 0})
            collection_pin = write("collected/collection.json", {
                "job": "parent", "remote_status": "COMPLETE",
                "files_sha256": {"input-provenance.json": provenance,
                                 "wall-result.json": wall},
            })
            report = {"job": "parent", "score": 89.0, "spec": spec,
                      "at_50": {"samples": 152, "watchdog": 50, "value": 89.0},
                      "collection_sha256": collection_pin,
                      "source_overlay_sha256": pins}
            child = {"g1_matched_parent_job": "parent", "pins": pins}
            self.assertEqual(checked_parent_score(repo, child, report)["value"], 89.0)
            with self.assertRaises(ValueError):
                checked_parent_score(repo, child, {**report, "collection_sha256": "wrong"})
            with self.assertRaises(ValueError):
                checked_parent_score(repo, {**child, "pins": {}}, report)


if __name__ == "__main__":
    unittest.main()
