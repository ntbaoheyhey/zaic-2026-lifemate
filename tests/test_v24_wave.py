import copy
import tempfile
import time
import unittest
from pathlib import Path

from v22_training import (
    checkpoint_due,
    fingerprint,
    probe_stop,
    resumed_state,
    training_epoch_rows,
)
from v24_wave import configure, validate_budget, verdict, wait_for_pilot


class V24WaveTests(unittest.TestCase):
    def setUp(self):
        self.pools = {
            "GOLD_ALL": [
                {"id": f"gold{i}", "parent_id": f"train_{i}"} for i in range(800)
            ],
            "NOISY_ALL": [
                {"id": f"noise{i}", "parent_id": f"train_{i}"} for i in range(800)
            ],
            "REPLAY_PUBLIC": [
                {"id": f"replay{i}", "parent_id": f"train_{i}"} for i in range(450)
            ],
            "REPLAY_MASKED": [
                {"id": f"masked{i}", "parent_id": f"train_{i}"} for i in range(250)
            ],
            "SYNTH": [
                {"id": f"synth{i}", "parent_id": f"synth_{i}"} for i in range(3000)
            ],
        }
        self.config = {
            "arm_name": "F5",
            "excluded_ancestry": [],
            "arm": {
                "datasets": {
                    "GOLD_ALL": "all",
                    "NOISY_ALL": "all",
                    "REPLAY_PUBLIC": 450,
                    "REPLAY_MASKED": 250,
                },
                "learning_rate": 5e-5,
                "warmup_ratio": 0.03,
                "seed": 2026,
                "gradient_accumulation": 2,
                "epochs": None,
                "time_cap_hours": 44,
                "final_all_data": True,
            },
            "pool_pins": {k: k + "-pin" for k in self.pools if k != "SYNTH"},
        }
        self.state = {
            "epoch": 1,
            "cursor": 7,
            "sources_seen": 3007,
            "attempted_updates": 1600,
            "updates": 1500,
            "fingerprint": fingerprint(self.config["arm"], self.config["pool_pins"]),
        }

    def configured(self, name="F5-c", share=None):
        pins = copy.deepcopy(self.config["pool_pins"])
        if share:
            pins["SYNTH"] = "new-synth-pin"
        return configure(
            self.config, self.state, name, self.pools, pins, synth_share=share
        )

    def test_fresh_schedule_preserves_optimizer_counters_and_cursor(self):
        config = self.configured()
        state = resumed_state(config, self.state)
        self.assertEqual(state["sources_seen"], 3007)
        self.assertEqual((state["epoch"], state["cursor"]), (1, 7))
        self.assertEqual(state["updates"], 1500)
        self.assertEqual(state["attempted_updates"] - config["lr_schedule_offset"], 0)
        self.assertEqual(config["arm"]["learning_rate"], 2.5e-5)
        self.assertEqual(config["arm"]["time_cap_hours"], 9)
        self.assertGreaterEqual(config["planned_updates"], 1800)
        # A later in-wave resume must not reapply the parent transition.
        state.update(cursor=727, sources_seen=3727, attempted_updates=1960)
        self.assertEqual(resumed_state(config, state), state)
        bad = {**self.state, "attempted_updates": 1601}
        with self.assertRaises(ValueError):
            resumed_state(config, bad)

    def test_epoch_boundary_cannot_precede_the_wave_pilot(self):
        config = self.configured()
        self.assertFalse(checkpoint_due(config, 3100, epoch_end=True))
        self.assertFalse(checkpoint_due(config, 3726, epoch_end=False))
        self.assertTrue(checkpoint_due(config, 3727, epoch_end=False))
        self.assertTrue(checkpoint_due(config, 4447, epoch_end=False))
        self.assertTrue(checkpoint_due(self.config, 3100, epoch_end=True))

    def test_w2b_second_seed_preserves_optimizer_and_changes_data_order(self):
        config = configure(
            self.config,
            self.state,
            "W2b-top-seed2",
            self.pools,
            self.config["pool_pins"],
            wave="W2b",
            seed=2027,
            hypothesis="A second shuffle may improve the same-line soup.",
        )
        state = resumed_state(config, self.state)
        self.assertEqual((state["epoch"], state["cursor"]), (0, 0))
        for key in ("sources_seen", "updates", "attempted_updates"):
            self.assertEqual(state[key], self.state[key])
        self.assertEqual(config["pool_pins"], self.config["pool_pins"])
        self.assertEqual(config["arm"]["learning_rate"], 2.5e-5)
        self.assertEqual(config["arm"]["time_cap_hours"], 10.5)
        self.assertEqual(config["wave_pilot"]["sources"], 720)
        self.assertEqual(config["wave_pilot"]["wave"], "W2b")
        self.assertNotEqual(
            training_epoch_rows(config, self.pools, 0),
            training_epoch_rows(self.config, self.pools, 0),
        )
        state.update(cursor=720, sources_seen=3727, attempted_updates=1960)
        self.assertEqual(resumed_state(config, state), state)

    def test_w2b_unchanged_synthetic_recipe_keeps_absolute_hold_floor(self):
        parent = self.configured("F5-S50", 0.5)
        state = resumed_state(parent, self.state)
        config = configure(
            parent,
            state,
            "W2b-top",
            self.pools,
            parent["pool_pins"],
            wave="W2b",
            hypothesis="Continue the public-selected recipe.",
        )
        self.assertEqual(config["arm"]["datasets"], parent["arm"]["datasets"])
        self.assertEqual(config["pool_pins"], parent["pool_pins"])
        self.assertTrue(config["wave_pilot"]["synth"])
        self.assertEqual(config["arm"]["learning_rate"], 1.25e-5)

    def test_w2b_requires_a_hypothesis_and_authorized_budget(self):
        options = {
            "wave": "W2b",
            "hypothesis": "Continue the measured winning line.",
        }
        for changed in (
            {"hypothesis": " "},
            {"hours": 10.51},
            {"hours": 0},
            {"seed": -1},
            {"seed": True},
            {"synth_share": 0.4},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                configure(
                    self.config,
                    self.state,
                    "W2b-top",
                    self.pools,
                    self.config["pool_pins"],
                    **{**options, **changed},
                )

    def test_w2b_fifty_percent_fallback_uses_six_hours_and_exact_parent(self):
        config = configure(
            self.config,
            self.state,
            "W2b-s50",
            self.pools,
            {**self.config["pool_pins"], "SYNTH": "new-synth-pin"},
            wave="W2b",
            hours=6,
            synth_share=0.5,
            hypothesis="Synthetic data tied its twin; test a larger share.",
        )
        counts = config["arm"]["datasets"]
        self.assertEqual(counts["SYNTH"] / sum(counts.values()), 0.5)
        self.assertEqual(config["arm"]["time_cap_hours"], 6)
        self.assertEqual(resumed_state(config, self.state)["sources_seen"], 3007)

    def test_wave_budget_keeps_w2a_at_nine_hours_and_w2b_before_freeze(self):
        plan = {
            "config": {"wave_pilot": {"wave": "W2b"}},
            "authorization": "USER-APPROVED v25-A W2b",
            "hard_wall_seconds": 37800,
            "finish_by": "2026-11-15T23:00:00+07:00",
        }
        validate_budget(plan, "exact-parent")
        for changed in (
            {"hard_wall_seconds": 37801},
            {"authorization": "unregistered"},
            {"finish_by": "2026-11-15T23:00:01+07:00"},
            {"finish_by": "2026-11-15T23:00:00"},
            {"finish_by": ""},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate_budget({**plan, **changed}, "exact-parent")
        with self.assertRaises(ValueError):
            validate_budget(plan, None)
        plan["config"]["wave_pilot"] = {"sources": 720}
        with self.assertRaises(ValueError):
            validate_budget(plan, "exact-parent")
        plan["hard_wall_seconds"] = 32400
        validate_budget(plan, "exact-parent")

    def test_fifty_percent_resamples_synth_without_changing_natural_pins(self):
        config = self.configured("F5-S50", 0.5)
        counts = config["arm"]["datasets"]
        self.assertEqual(counts["SYNTH"] / sum(counts.values()), 0.5)
        self.assertEqual(counts["REPLAY_PUBLIC"], 450)
        self.assertEqual(counts["REPLAY_MASKED"], 250)
        self.assertEqual(resumed_state(config, self.state)["cursor"], 0)
        pins = {**self.config["pool_pins"], "NOISY_ALL": "changed", "SYNTH": "pin"}
        with self.assertRaisesRegex(ValueError, "noise pins"):
            configure(
                self.config, self.state, "F5-S50", self.pools, pins, synth_share=0.5
            )

    def measurements(self, sources):
        return {
            p: {
                "complete": True,
                "sources_seen": sources,
                "watchdog": 50,
                "asr": "same-pinned-asr" if p == "A152" else "gold",
                "value": 94.0 if p == "SYNTH_HOLD" else 75.0,
                "empty": 10,
                "timeouts": 0,
            }
            for p in ("H20", "A152", "SYNTH_HOLD")
        }

    def test_gate_boundaries_and_incomplete_evidence(self):
        parent, child = self.measurements(3007), self.measurements(3727)
        child["A152"].update(value=74.0, empty=12)
        child["SYNTH_HOLD"]["value"] = 92.0
        args = {"synth": True, "parent_sources": 3007}
        self.assertEqual(verdict(child, parent, **args)["value"], "pass")
        for panel, key, value in (
            ("A152", "value", 73.99),
            ("A152", "empty", 13),
            ("SYNTH_HOLD", "value", 91.99),
            ("H20", "timeouts", 1),
        ):
            bad = copy.deepcopy(child)
            bad[panel][key] = value
            self.assertEqual(verdict(bad, parent, **args)["value"], "fail")
        self.assertEqual(verdict({}, parent, **args)["status"], "INCOMPLETE")
        child["A152"]["asr"] = "other-asr"
        with self.assertRaisesRegex(ValueError, "ASR differ"):
            verdict(child, parent, **args)

    def test_synth_absolute_floor_and_only_v24_stop_rules(self):
        parent, child = self.measurements(3007), self.measurements(3727)
        parent["SYNTH_HOLD"]["value"] = 92
        child["SYNTH_HOLD"]["value"] = 91.7
        self.assertEqual(
            verdict(child, parent, synth=True, parent_sources=3007)["value"], "fail"
        )
        history = [
            {"complete": True, "value": score, "timeouts": 0} for score in (90, 10, 10)
        ]
        self.assertIsNone(probe_stop(history, score_drop=False))
        self.assertEqual(probe_stop(history), "two-consecutive-low-H20")
        history[-1]["timeouts"] = 8
        self.assertEqual(probe_stop(history, score_drop=False), "H20-timeouts")

    def test_expired_pilot_cannot_continue(self):
        with tempfile.TemporaryDirectory() as folder:
            result = wait_for_pilot(
                self.configured(), Path(folder), "c00003727", time.monotonic() - 1
            )
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIsNone(result["value"])


if __name__ == "__main__":
    unittest.main()
