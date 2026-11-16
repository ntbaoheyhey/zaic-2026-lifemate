import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v2010_dose import pilot_pass
from v2010_stable import fingerprint, groups, recipe, source_order


class GoldDoseTests(unittest.TestCase):
    def config(self, count=1282):
        from test_v2010_stable import StableTests

        control = dict(
            StableTests().config(count), fit_arm="S3", attempt_cap_seconds=28800
        )
        config = dict(
            control,
            fit_arm="I24",
            initiative="I24",
            learning_rate=5e-5,
            gradient_accumulation=1,
            attempt_cap_seconds=43200,
            dose_control_fingerprint=fingerprint(control),
        )
        rows = [{"id": sid, "kind": "gold"} for sid in control["source_ids"]]
        return control, config, rows

    def test_more_updates_preserve_exact_sources_and_guard_boundaries(self):
        control, config, rows = self.config()
        self.assertEqual(recipe(control, rows)["schedule_total_updates"], 162)
        self.assertEqual(recipe(config, rows)["schedule_total_updates"], 2564)
        self.assertNotEqual(fingerprint(control), fingerprint(config))
        batches = groups(len(rows), 0, 1) + groups(len(rows), 800, 1)
        self.assertEqual([p for batch in batches for p in batch], list(range(1282)))
        self.assertTrue(all(len(batch) == 1 for batch in batches))

    def test_rejects_other_recipe_and_unverified_initialization(self):
        _, config, rows = self.config()
        for change in (
            {"learning_rate": 1e-4},
            {"gradient_accumulation": 4},
            {"warm_start_spec": {"job": "old"}},
            {"warm_start_directory": "old"},
            {"freeze_output_head": True},
            {"attempt_cap_seconds": 50000},
            {"hard_wall_seconds": 14401},
            {"epochs": 3},
            {"dose_control_fingerprint": "changed"},
            {"collapse_guard": {"sources": 1000}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                recipe({**config, **change}, rows)

    def test_rejects_masked_synthetic_or_heldout_sources(self):
        _, config, rows = self.config()
        for change in (
            {"kind": "U2"},
            {"function_masked": True},
            {"parent_id": "heldout"},
        ):
            altered = [{**rows[0], **change}] + rows[1:]
            with self.subTest(change=change), self.assertRaises(ValueError):
                recipe(config, altered)

    def test_boundary_needs_complete_pilot_and_never_bypasses_guard(self):
        from v2010_score import boundary

        _, config, _ = self.config(1800)
        state = {
            "fingerprint": fingerprint(config),
            "epoch": 0,
            "cursor": 800,
            "sources_seen": 800,
            "loss_guard_stop": False,
        }
        training = {
            "source_config": config,
            "epoch": 1,
            "complete": False,
            "segment_sources": 800,
            "next_position": {"epoch": 0, "cursor": 800},
            "guard": state,
        }
        steps = [
            {"source": str(i), "position": p, "epoch": 1}
            for p, i in enumerate(source_order(1800, 0)[:800])
        ]
        quality = {
            "complete": True,
            "expected": 20,
            "score": 39,
            "timeouts": 0,
            "execution_errors": 0,
        }
        plan = {"job": "fixture", "hard_wall_seconds": 12600}
        collection = {"job": "fixture", "gpu_hours_actual": 1}
        wall = {"elapsed_seconds": 3500, "hard_budget_seconds": 12600}
        run = lambda: boundary(plan, config, training, steps, quality, collection, wall)
        self.assertFalse(run()["continuation_eligible"])
        quality["score"] = 40
        self.assertTrue(run()["continuation_eligible"])
        self.assertFalse(run()["g1_pass"])
        self.assertEqual(run()["remaining_seconds"], 39600)
        state["loss_guard_stop"] = True
        self.assertFalse(run()["continuation_eligible"])
        state["loss_guard_stop"] = False
        quality["execution_errors"] = 1
        self.assertFalse(run()["continuation_eligible"])

    def test_pilot_thresholds_and_complete_evidence(self):
        report = {
            "sources_seen": 800,
            "guard_status": "CONTINUE",
            "h20": {
                "complete": True,
                "score": 40,
                "timeouts": 4,
                "execution_errors": 0,
            },
        }
        self.assertTrue(pilot_pass(report))
        for key, value in (("sources_seen", 799), ("guard_status", "STOP")):
            self.assertFalse(pilot_pass({**report, key: value}))
        for key, value in (
            ("complete", False),
            ("score", 39.99),
            ("timeouts", 5),
            ("execution_errors", 1),
        ):
            changed = copy.deepcopy(report)
            changed["h20"][key] = value
            self.assertFalse(pilot_pass(changed))


if __name__ == "__main__":
    unittest.main()
