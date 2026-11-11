import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v208_public as public_fixtures
from v2010_epoch import decision
from v2010_epoch_public import prepare
from v2010_stable import sha


class GuardedPublicTests(unittest.TestCase):
    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def fixture(self, root, *, prior=18000, guard_status="CONTINUE", h150=60):
        repo, spec, _, _, evaluation, original_quality = (
            public_fixtures.G1PublicTests().fixture(root)
        )
        plan = json.loads(evaluation.read_text())
        parent = root / "parent.json"
        self.write(
            parent,
            {
                "job": plan["parent_job"],
                "files": {
                    "bundle/config.json": base64.b64encode(
                        json.dumps({"fit_arm": "I18"}).encode()
                    ).decode()
                },
            },
        )
        guard = root / "guard"
        self.write(guard / "h20.json", {"complete": True, "score": 40})
        self.write(
            guard / "report.json",
            {
                "job": plan["parent_job"],
                "arm": "I18",
                "epoch": 1,
                "epoch_complete": True,
                "guard_status": guard_status,
                "receipt_sha256": "retained-receipt",
                "charged_seconds": prior,
                "quality_sha256": sha(guard / "h20.json"),
            },
        )
        context = {
            "arm": "I18",
            "epoch": 1,
            "guard_status": "CONTINUE",
            "parent_job": plan["parent_job"],
            "evaluation_job": plan["job"],
            "evaluation_cap_seconds": 7200,
            "prior_charged_seconds": prior,
            "parent_plan_sha256": sha(parent),
            "guard_report_sha256": sha(guard / "report.json"),
            "parent_receipt_sha256": "retained-receipt",
        }
        self.write(evaluation.parent / "epoch-context.json", context)
        collection = {"job": plan["job"], "gpu_hours_actual": 1}
        wall = {"hard_budget_seconds": 7200, "elapsed_seconds": 3500}
        quality = json.loads(original_quality.read_text())
        quality["panels"]["H150"]["score"] = h150
        quality["status"] = "PASS" if h150 >= 60 else "FALLBACK_PUBLIC"
        verdict = root / "verdict"
        for name, value in (
            ("context.json", context),
            ("quality/report.json", quality),
            ("collection.json", collection),
            ("wall.json", wall),
        ):
            self.write(verdict / name, value)
        result = decision(quality, context, collection, wall)
        result.update(
            parent_plan_sha256=sha(parent),
            guard_report_sha256=sha(guard / "report.json"),
            quality_sha256=sha(verdict / "quality/report.json"),
            context_sha256=sha(verdict / "context.json"),
            spec_sha256=sha(spec),
        )
        self.write(verdict / "report.json", result)
        return (
            parent,
            guard,
            verdict,
            evaluation,
            spec.parent,
            repo,
            root / "public.json",
        )

    def test_tail_pass_and_existing_fallback_reach_public_without_epoch_two(self):
        for score, status in ((60, "PASS"), (50, "FALLBACK_PUBLIC")):
            with self.subTest(score=score), tempfile.TemporaryDirectory() as tmp:
                args = self.fixture(Path(tmp), h150=score)
                ref = prepare(*args)
                self.assertEqual(ref["quality"]["status"], status)
                report = json.loads((args[2] / "report.json").read_text())
                self.assertFalse(report["continuation_eligible"])
                self.assertNotIn("private_fixture_label", args[-1].read_text())

    def test_passing_inner_quality_cannot_bypass_arm_budget_or_failed_guard(self):
        for changed in ({"prior": 42000}, {"guard_status": "STOP"}):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as tmp:
                args = self.fixture(Path(tmp), **changed)
                with patch("v208_public.prepare_reference") as downstream:
                    with self.assertRaises(ValueError):
                        prepare(*args)
                    downstream.assert_not_called()
                self.assertFalse(args[-1].exists())

    def test_changed_verdict_spec_or_guard_evidence_is_rejected(self):
        for changed in ("report", "spec", "probe", "context"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as tmp:
                args = self.fixture(Path(tmp))
                path = {
                    "report": args[2] / "report.json",
                    "spec": args[4] / "g1-spec.json",
                    "probe": args[1] / "h20.json",
                    "context": args[3].parent / "epoch-context.json",
                }[changed]
                data = copy.deepcopy(json.loads(path.read_text()))
                data["charged_seconds"] = -1
                self.write(path, data)
                with patch("v208_public.prepare_reference") as downstream:
                    with self.assertRaises(ValueError):
                        prepare(*args)
                    downstream.assert_not_called()
