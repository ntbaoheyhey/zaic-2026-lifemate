"""Mid measurements must select the saved adapter and never inherit pilot A152."""

import base64
import copy
import hashlib
import json
import shutil
import unittest
import zlib
from unittest.mock import patch

import test_v26a_measure as measure_tests
import test_v26a_public as public_tests
from v22_assets import externalize
from v22_jobs import seal
from v26a_kaggle import current_review, sealed, validate_g1_a152
from v26a_measure import bind_mid_a152, flags_for, revised_public
from v26a_public import checkpoint_evidence
from v26a_public_results import checkpoint_a152
from v26a_score import standalone_checkpoint
from v26a_training_plan import sha

from lifemate.run_io import atomic_json


class MidA152Tests(unittest.TestCase):
    def setUp(self):
        fixture = public_tests.G1PublicCheckpointTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root, self.training = fixture.root, fixture.plan
        original = measure_tests.MeasurementTests().fixture(self.root / "source")
        spec = json.loads(base64.b64decode(original["files"]["spec.json"]))
        spec.update(base_sha256={}, evaluation_manifest_sha256="fixed-panel")
        raw, pin = measure_tests.encoded(spec)
        for shard in (original, original["paired_shard"]):
            shard["files"]["spec.json"], shard["pins"]["spec.json"] = raw, pin
        self.public = revised_public(
            original, self.root / "source", "date", "v26a-mid-a152-fixture"
        )
        self.spec = fixture.spec
        self.spec["controller"] = {
            **spec["controller"],
            **flags_for("date"),
            "max_recovery_calls": 3,
        }
        self.training["config"]["evaluation_spec"] = copy.deepcopy(self.spec)
        controller = "src/lifemate/grounding_controller.py"
        self.training["pins"][controller] = self.public["pins"][controller]
        provenance = self.root / fixture.prefix / "input-provenance.json"
        atomic_json(
            provenance,
            {
                "job": fixture.job,
                "file_pins": self.training["pins"],
                "g1_review": self.training["g1_review"],
            },
        )
        self.spec["training_provenance_sha256"] = sha(provenance)
        atomic_json(self.root / "g1-spec.json", self.spec)
        receipt = {
            "job": fixture.job,
            "remote_status": "COMPLETE",
            "files_sha256": {
                str(p.relative_to(self.root)): sha(p)
                for p in self.root.rglob("*.json")
                if p.name != "collection.json"
            },
        }
        atomic_json(self.root / "collection.json", receipt)
        directory = self.root / "outputs/kaggle" / fixture.job
        self.collected, self.launch = directory / "collected", directory / "launch"
        self.collected.mkdir(parents=True)
        for name in ("fit", "g1-spec.json", "wall-result.json", "collection.json"):
            shutil.move(self.root / name, self.collected / name)
        atomic_json(self.launch / "plan.local.json", self.training)
        self.pre = {"plan_sha256": sha(self.launch / "plan.local.json")}
        self.checkpoint = checkpoint_evidence(self.training, self.collected, receipt)[1]
        self.checkpoint["source_plan_sha256"] = self.pre["plan_sha256"]

    def probe(self):
        with (
            patch("v26a_kaggle.sealed", return_value=(self.training, self.pre, {})),
            patch("v26a_kaggle.current_review") as review,
        ):
            plan, spec = bind_mid_a152(self.root, self.public, self.launch)
            review.assert_called_once_with(self.root, self.training)
        plan = {k: v for k, v in plan.items() if k not in ("paired_shard", "mode")}
        plan.update(
            training=False, promotion=False, samples=152, hard_wall_seconds=5400
        )
        name = "g1-evaluation/manifest.json"
        plan["files"][name], plan["pins"][name] = measure_tests.encoded({})
        return plan, spec

    def sealed_probe(self):
        plan, _ = self.probe()
        plan["g1_review"].update(
            arm="G1a", training_sha256="mix", arms_report_sha256="approved-report"
        )
        directory = self.root / "outputs/kaggle" / plan["job"]
        packed = externalize(plan, directory / "shared-assets")
        launch = directory / "launch"
        pre = seal(packed, b"# Synthetic probe worker", launch)
        pre.update(panel="A152", passed=True)
        atomic_json(launch / "cpu-preflight.json", pre)
        return sealed(launch)[0], directory / "shared-assets"

    def test_externalized_sealed_probe_reaches_current_C_review_without_mutation(self):
        plan, _ = self.sealed_probe()
        before = copy.deepcopy(plan)
        self.assertNotIn("spec.json", plan["files"])
        report = self.root / "review.json"
        atomic_json(report, {})
        with (
            patch("v26a_training_plan.review_files", return_value=({}, {}, report)),
            patch(
                "v26a_training_plan.approved_review", return_value=plan["g1_review"]
            ) as review,
        ):
            current_review(self.root, plan)
            review.assert_called_once()
        self.assertEqual(plan, before)
        with (
            patch(
                "v26a_training_plan.review_files", side_effect=ValueError("C revoked")
            ),
            self.assertRaisesRegex(ValueError, "C revoked"),
        ):
            current_review(self.root, plan)

    def test_externalized_probe_rejects_changed_archive_and_inner_spec_pins(self):
        plan, assets = self.sealed_probe()
        asset = next(a for a in plan["external_assets"] if "evaluation" in a["name"])
        path = assets / asset["name"]
        raw = path.read_bytes()
        path.write_bytes(raw + b"changed")
        with self.assertRaisesRegex(ValueError, "asset differs from its pin"):
            current_review(self.root, plan)
        entries = json.loads(zlib.decompress(raw))
        spec = json.loads(base64.b64decode(entries["spec.json"]))
        spec["controller"]["date_table"] = False
        entries["spec.json"] = measure_tests.encoded(spec)[0]
        replacement = zlib.compress(json.dumps(entries).encode())
        path.write_bytes(replacement)
        asset["sha256"] = hashlib.sha256(replacement).hexdigest()
        with self.assertRaisesRegex(ValueError, "file differs from its sealed pin"):
            current_review(self.root, plan)

    def test_mid_evaluation_binds_saved_weights_and_preserves_the_date_only_spec(self):
        plan, spec = self.probe()
        self.assertEqual(spec, self.spec)
        self.assertEqual(plan["g1_checkpoint"], self.checkpoint)
        actual = json.loads(base64.b64decode(plan["files"]["spec.json"]))
        self.assertEqual(actual["adapter_sha256"], self.spec["adapter_sha256"])
        self.assertEqual(plan["g1_measurement"], "date_only_A152")
        validate_g1_a152(plan)

    def test_separate_date_probe_cannot_replace_public_freeze_or_bypass_C(self):
        plan, _ = self.probe()
        for change in (
            {"samples": 634},
            {"mode": "public-audio"},
            {"paired_shard": {}},
            {"v26_flags": flags_for("all")},
            {"g1_measurement": "unknown"},
            {"g1_checkpoint": {**self.checkpoint, "mode": "pilot"}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_g1_a152(plan | change)
        with (
            patch(
                "v26a_training_plan.review_files", side_effect=ValueError("C missing")
            ),
            self.assertRaisesRegex(ValueError, "C missing"),
        ):
            current_review(self.root, plan)

    def test_separate_score_rechecks_actual_checkpoint_and_rejects_a_stale_cursor(self):
        plan, _ = self.probe()
        with (
            patch("v26a_kaggle.sealed", return_value=(self.training, self.pre, {})),
            patch("v26a_kaggle.current_review"),
        ):
            self.assertEqual(standalone_checkpoint(self.root, plan)[2], self.spec)
            plan["g1_checkpoint"] = {**self.checkpoint, "sources_seen": 360}
            with self.assertRaisesRegex(ValueError, "different collected checkpoint"):
                standalone_checkpoint(self.root, plan)

    def test_ranking_requires_own_mid_A152_and_rejects_pilot_or_mismatched_score(self):
        plan, _ = self.probe()
        directory = self.root / "outputs/kaggle" / plan["job"]
        atomic_json(directory / "launch/plan.local.json", plan)
        atomic_json(
            directory / "collected/collection.json",
            {"job": plan["job"], "remote_status": "COMPLETE", "files_sha256": {}},
        )
        score = {
            "job": plan["job"],
            "status": "MEASURED",
            "samples": 152,
            "mode": "mid",
            "sources_seen": 1440,
            "value": 84.5,
            "g1_checkpoint": self.checkpoint,
            "plan_sha256": sha(directory / "launch/plan.local.json"),
            "collection_sha256": sha(directory / "collected/collection.json"),
            "stack": {
                k: self.spec[k]
                for k in (
                    "controller",
                    "alpha",
                    "asr_sha256",
                    "base_sha256",
                    "evaluation_manifest_sha256",
                )
            },
        }
        path = self.root / "mid-score.json"
        with self.assertRaisesRegex(ValueError, "own measured A152"):
            checkpoint_a152(self.root, self.checkpoint, None)
        with patch(
            "v26a_public_results.standalone_checkpoint",
            return_value=(self.training, self.pre, self.spec),
        ):
            atomic_json(path, score)
            self.assertEqual(
                checkpoint_a152(self.root, self.checkpoint, path),
                (84.5, "exact mid checkpoint"),
            )
            for change in (
                {"mode": "pilot"},
                {"sources_seen": 360},
                {"samples": 151},
                {"value": float("nan")},
                {"g1_checkpoint": {}},
                {"stack": {}},
                {"plan_sha256": "old"},
                {"collection_sha256": "old"},
            ):
                path.write_text(json.dumps(score | change))
                with self.subTest(change=change), self.assertRaises(ValueError):
                    checkpoint_a152(self.root, self.checkpoint, path)


if __name__ == "__main__":
    unittest.main()
