import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from v26_measure import OVERLAYS
from v26_results import (
    bind_public_measurement,
    checked_collection,
    controller_review,
    delivery_gates,
    sha,
)


class ControllerReviewTests(unittest.TestCase):
    def fixture(self, root, current=None, archived=None):
        bus = root / "outputs/handoff/v22"
        (bus / "C").mkdir(parents=True)
        review = {"reviewer": "C", "commit": "measured", "status": "GO"}
        (bus / "C2D.json").write_text(
            json.dumps({"rule_review": current or {**review, "commit": "newer"}})
        )
        receipt = bus / "C/measured-review.json"
        receipt.write_text(json.dumps(archived or review))
        return receipt

    def test_new_revision_review_keeps_pinned_measured_revision_usable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = self.fixture(root)
            review, evidence = controller_review(
                root, "measured", receipt, sha(receipt)
            )
            self.assertEqual(review["commit"], "measured")
            self.assertEqual(review["status"], "GO")
            self.assertEqual(evidence["sha256"], sha(receipt))
            self.assertEqual(evidence["review"], review)
            current, _ = controller_review(root, "newer")
            self.assertEqual(current["commit"], "newer")

    def test_current_no_go_for_same_revision_cannot_be_bypassed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = self.fixture(
                root, current={"commit": "measured", "status": "NO-GO"}
            )
            review, _ = controller_review(root, "measured", receipt, sha(receipt))
            self.assertEqual(review["status"], "NO-GO")

    def test_wrong_hash_revision_or_reviewer_is_rejected(self):
        for mismatch in ("hash", "commit", "reviewer"):
            with self.subTest(mismatch=mismatch), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                receipt = self.fixture(root)
                original_hash = sha(receipt)
                if mismatch != "hash":
                    review = json.loads(receipt.read_text())
                    review[mismatch] = "other"
                    receipt.write_text(json.dumps(review))
                    original_hash = sha(receipt)
                with self.assertRaises(ValueError):
                    controller_review(
                        root,
                        "measured",
                        receipt,
                        "changed" if mismatch == "hash" else original_hash,
                    )

    def test_history_no_go_cannot_be_hidden_by_a_new_revision_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = self.fixture(root)
            message_path = root / "outputs/handoff/v22/C2D.json"
            message = json.loads(message_path.read_text())
            message["rule_review_history"] = [
                {"commit": "measured", "status": "GO"},
                {"commit": "measured", "status": "NO-GO"},
            ]
            message_path.write_text(json.dumps(message))
            review, _ = controller_review(root, "measured", receipt, sha(receipt))
            self.assertEqual(review["status"], "NO-GO")

    def test_outside_c_receipt_and_incomplete_pin_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = self.fixture(root)
            outside = root / "other.json"
            outside.write_bytes(receipt.read_bytes())
            for path, pin in ((outside, sha(outside)), (receipt, None), (None, "hash")):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    controller_review(root, "measured", path, pin)


class DeliveryGateTests(unittest.TestCase):
    def fixture(self):
        baseline = {"samples_over_27_5s_on_t4": 38}
        counters = {"samples_over_27_5s_on_t4": 48, "timeouts_at_50s": 0}
        spec = {"adapter_sha256": {"model": "fixed"}, "controller": {"timeout": 30}}
        control = {"at_50": {"value": 80.0}, "spec": spec}
        candidate = {
            "at_50": {"value": 79.0},
            "spec": {
                **spec,
                "controller": {**spec["controller"], "recover_empty_search": True},
            },
        }
        review = {"status": "GO", "commit": "fixture"}
        return counters, baseline, candidate, control, review, "fixture"

    def test_exact_user_thresholds_pass_without_mutating_pair(self):
        args = self.fixture()
        before = copy.deepcopy(args)
        result = delivery_gates(*args)
        self.assertTrue(result["pass"])
        self.assertEqual(result["A152_delta"], -1.0)
        self.assertEqual(result["T4_over27_5_delta"], 10)
        self.assertEqual(args, before)

    def test_timeouts_slowdown_drop_and_review_each_block_delivery(self):
        for kind in ("timeout", "slow", "collapse", "NO-GO", "stale"):
            args = self.fixture()
            if kind == "timeout":
                args[0]["timeouts_at_50s"] = 1
            elif kind == "slow":
                args[0]["samples_over_27_5s_on_t4"] = 49
            elif kind == "collapse":
                args[2]["at_50"]["value"] = 78.99
            elif kind == "NO-GO":
                args[4]["status"] = kind
            else:
                args[4]["commit"] = "old"
            result = delivery_gates(*args)
            self.assertFalse(result["pass"], kind)
            if kind == "slow":
                self.assertEqual(result["required_recovery_cap_if_slow_gate_fails"], 1)

    def test_mismatched_weights_cannot_be_a_controller_comparison(self):
        args = self.fixture()
        args[2]["spec"]["adapter_sha256"] = {"model": "other"}
        with self.assertRaises(ValueError):
            delivery_gates(*args)

    def test_enabled_control_cannot_hide_a_drop(self):
        args = self.fixture()
        args[3]["spec"]["controller"]["date_table"] = True
        with self.assertRaisesRegex(ValueError, "all three flags off"):
            delivery_gates(*args)

    def test_exact_public_a152_and_approved_source_binding(self):
        args = self.fixture()
        candidate, control = args[2:4]
        sources = {"source.py": "approved"}
        candidate["source_overlay_sha256"] = sources.copy()
        control["source_overlay_sha256"] = sources.copy()
        pre = {
            "checkpoint_spec": copy.deepcopy(candidate["spec"]),
            "source_overlay_sha256": sources.copy(),
        }
        bind_public_measurement(pre, candidate, control, sources)
        for field, value in (
            ("max_recovery_calls", 1),
            ("date_table", True),
            ("timeout", 50),
        ):
            changed = copy.deepcopy(pre)
            changed["checkpoint_spec"]["controller"][field] = value
            with self.assertRaisesRegex(ValueError, "configurations differ"):
                bind_public_measurement(changed, candidate, control, sources)
        changed = copy.deepcopy(pre)
        changed["checkpoint_spec"]["adapter_sha256"] = {"model": "other-parent"}
        with self.assertRaisesRegex(ValueError, "configurations differ"):
            bind_public_measurement(changed, candidate, control, sources)

    def test_same_settings_do_not_allow_other_controller_bytes(self):
        args = self.fixture()
        candidate, control = args[2:4]
        sources = {"source.py": "approved"}
        candidate["source_overlay_sha256"] = sources.copy()
        control["source_overlay_sha256"] = sources.copy()
        pre = {
            "checkpoint_spec": copy.deepcopy(candidate["spec"]),
            "source_overlay_sha256": sources.copy(),
        }
        for target in (pre, candidate, control):
            with self.subTest(target=target):
                target["source_overlay_sha256"]["source.py"] = "changed"
                with self.assertRaisesRegex(ValueError, "source differ"):
                    bind_public_measurement(pre, candidate, control, sources)
                target["source_overlay_sha256"]["source.py"] = "approved"
        with self.assertRaisesRegex(ValueError, "source differ"):
            bind_public_measurement(
                pre, candidate, control, {"source.py": "old-review"}
            )


class CollectionBindingTests(unittest.TestCase):
    def fixture(self, root, panel, mismatch=None):
        directory = root / "outputs/kaggle/v26d-fixture"

        def write(name, value):
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))
            return path

        spec = {"controller": {"recover_empty_search": True, "max_recovery_calls": 3}}
        raw = json.dumps(spec).encode()
        import hashlib

        pins = {
            **dict.fromkeys(OVERLAYS, "approved"),
            "spec.json": hashlib.sha256(raw).hexdigest(),
        }
        plan = {"pins": pins, "files": {"spec.json": base64.b64encode(raw).decode()}}
        plan_path = write("launch/plan.local.json", plan)
        pre = {
            "panel": panel,
            "plan_sha256": sha(plan_path),
            "checkpoint_spec": spec,
            "source_overlay_sha256": dict.fromkeys(OVERLAYS, "approved"),
        }
        write("launch/cpu-preflight.json", pre)
        provenance = {
            "job": "v26d-fixture",
            "spec": copy.deepcopy(spec),
            "pins": pins,
            "file_pins": pins,
        }
        if mismatch == "worker_spec":
            provenance["spec"]["controller"]["max_recovery_calls"] = 1
        write("collected/input-provenance.json", provenance)
        write("collected/wall-result.json", {"exit_code": 0})
        for i in (0, 1):
            run = {
                "spec_sha256": pins["spec.json"],
                "source_sha256": dict.fromkeys(OVERLAYS, "approved"),
            }
            if i == 1 and mismatch == "shard_source":
                run["source_sha256"][OVERLAYS[0]] = "other"
            if i == 1 and mismatch == "shard_spec":
                run["spec_sha256"] = "other"
            write(f"collected/p{i}/public.run.json", run)
        write(
            "collected/collection.json",
            {
                "job": "v26d-fixture",
                "remote_status": "COMPLETE",
                "weights_downloaded": False,
                "files_sha256": {
                    str(p.relative_to(directory / "collected")): sha(p)
                    for p in (directory / "collected").rglob("*.json")
                },
            },
        )

    def test_complete_evidence_is_bound_for_both_panels(self):
        for panel in ("A152", "public"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.fixture(root, panel)
                self.assertEqual(
                    checked_collection(root, "v26d-fixture")[1]["panel"], panel
                )

    def test_hashed_but_different_worker_settings_and_shard_bytes_fail(self):
        for panel, mismatch in (
            ("A152", "worker_spec"),
            ("public", "shard_spec"),
            ("public", "shard_source"),
        ):
            with (
                self.subTest(panel=panel, mismatch=mismatch),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                self.fixture(root, panel, mismatch)
                with self.assertRaises(ValueError):
                    checked_collection(root, "v26d-fixture")


if __name__ == "__main__":
    unittest.main()
