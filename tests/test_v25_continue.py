import copy
import unittest

from v20_train_core import cosine_lr
from v22_training import epoch_rows, fingerprint, resumed_state
from v25_continue_prepare import configure
from v25_score_training import k1_verdict
from v25_train_worker import validate_plan


class CardContinuationTests(unittest.TestCase):
    def test_r1_preserves_optimizer_and_requires_its_complete_mixed_pool(self):
        k1, saved = self.fixture()
        transition = k1["wave_transition"]
        parent = {
            "arm": transition["from_arm"],
            "pool_pins": transition["from_pool_pins"],
        }
        reference = copy.deepcopy(k1)
        reference["arm"]["datasets"] = {"RFT_MIX": 4}
        reference["pool_pins"] = {"RFT_MIX": "reviewed-mix"}
        pools = {
            "RFT_MIX": [
                {"id": f"rftmix:{kind}:{i:08d}:row", "parent_id": f"train_{i}"}
                for i in range(2)
                for kind in ("rewarded", "normal")
            ]
        }
        config = configure(reference, parent, saved, pools, arm_name="R1")
        resumed = resumed_state(config, saved)
        self.assertEqual(config["arm"]["time_cap_hours"], 6)
        self.assertEqual(config["arm"]["learning_rate"], 2.5e-5)
        self.assertEqual(resumed["attempted_updates"], saved["attempted_updates"])
        self.assertEqual(resumed["updates"], saved["updates"])
        self.assertEqual(config["checkpoint_source_offset"], saved["sources_seen"])
        for epoch in range(3):
            rows = epoch_rows(config["arm"], pools, epoch, set())
            self.assertEqual(rows, epoch_rows(config["arm"], pools, epoch, set()))
            self.assertEqual(
                {r["id"] for r in rows}, {r["id"] for r in pools["RFT_MIX"]}
            )
            for end in (2, 4):
                self.assertEqual(
                    sum(":rewarded:" in row["id"] for row in rows[:end]), end // 2
                )
        wrong_pairs = copy.deepcopy(pools)
        wrong_pairs["RFT_MIX"][1]["id"] = "rftmix:rewarded:00000000:duplicate"
        with self.assertRaisesRegex(ValueError, "pair identity"):
            epoch_rows(config["arm"], wrong_pairs, 0, set())
        for counts in ({"RFT_MIX": 2}, {"RFT_MIX": "all"}, {"SYNTH": 4}):
            wrong = copy.deepcopy(reference)
            wrong["arm"]["datasets"] = counts
            with self.assertRaisesRegex(ValueError, "mixed pool"):
                configure(wrong, parent, saved, pools, arm_name="R1")
        plan = {
            "authorization": "USER-APPROVED v25-D R1",
            "training": True,
            "config": config,
            "resume": {"receipt_sha256": "pin"},
            "pins": {},
            "hard_wall_seconds": 14400,
            "evaluation_reserve_seconds": 3600,
        }
        self.assertEqual(validate_plan(plan), 3600)
        for change in ({"hard_wall_seconds": 21601}, {"resume": None}):
            with self.assertRaisesRegex(ValueError, "authorized"):
                validate_plan({**plan, **change})

    def fixture(self):
        counts = {
            "GOLD_ALL": 6,
            "NOISY_ALL": 6,
            "REPLAY_PUBLIC": 1,
            "REPLAY_MASKED": 1,
            "SYNTH": 6,
        }
        pools = {
            k: [{"id": f"{k}-{n}", "parent_id": f"train_{n}"} for n in range(v)]
            for k, v in counts.items()
        }
        reference = {
            "arm": {
                "init": "base",
                "datasets": counts,
                "seed": 2026,
                "final_all_data": True,
                "gradient_accumulation": 2,
            },
            "pool_pins": {k: "card-" + k for k in counts},
        }
        parent = {
            "arm": {**reference["arm"], "init": "old"},
            "pool_pins": {k: "old-" + k for k in counts},
        }
        saved = {
            "fingerprint": fingerprint(parent["arm"], parent["pool_pins"]),
            "epoch": 0,
            "cursor": 1646,
            "sources_seen": 1646,
            "attempted_updates": 823,
            "updates": 819,
            "skips": 4,
            "nonfinite_loss": False,
        }
        return configure(reference, parent, saved, pools), saved

    def test_exact_optimizer_counters_survive_fresh_cosine_and_new_cards(self):
        config, saved = self.fixture()
        state = resumed_state(config, saved)
        self.assertEqual(
            [
                state[k]
                for k in ("updates", "attempted_updates", "skips", "sources_seen")
            ],
            [819, 823, 4, 1646],
        )
        self.assertEqual((state["epoch"], state["cursor"]), (0, 0))
        self.assertEqual(config["arm"]["source_budget"], 3806)
        self.assertEqual(config["planned_updates"], 1080)
        self.assertEqual(config["checkpoint_source_offset"], 1646)
        peak = config["arm"]["learning_rate"]
        first = cosine_lr(
            state["attempted_updates"] - config["lr_schedule_offset"],
            config["planned_updates"],
            peak=peak,
        )
        self.assertLess(first, peak)
        self.assertEqual(resumed_state(config, state), state)
        with self.assertRaisesRegex(ValueError, "optimizer"):
            resumed_state(config, {**saved, "attempted_updates": 824})

    def test_k1_cannot_launch_without_exact_state_or_with_uploaded_labels(self):
        config, _ = self.fixture()
        plan = {
            "authorization": "USER-APPROVED v25-D K1",
            "training": True,
            "config": {**config, "arm_name": "K1"},
            "resume": {"receipt_sha256": "pinned"},
            "pins": {},
            "hard_wall_seconds": 14400,
            "evaluation_reserve_seconds": 3600,
        }
        self.assertEqual(validate_plan(plan), 3600)
        for changes in (
            {"resume": None},
            {"pins": {"scoring/gold.jsonl": "pin"}},
            {"hard_wall_seconds": 28801},
        ):
            with self.assertRaisesRegex(ValueError, "authorized"):
                validate_plan({**plan, **changes})

    def test_k1_pilot_requires_720_sources_and_every_authorized_gate(self):
        parent = {
            k: {"complete": True, "value": 92, "empty": 5, "timeouts": 0}
            for k in ("A152", "H20", "SYNTH_HOLD")
        }
        panels = {"on": copy.deepcopy(parent), "off": copy.deepcopy(parent)}
        panels["on"]["A152"].update(value=91, empty=7)
        panels["off"]["A152"]["value"] = 89
        panels["on"]["SYNTH_HOLD"]["value"] = 91.8
        self.assertEqual(k1_verdict(panels, parent)["value"], "pass")
        self.assertIsNone(k1_verdict(panels, parent, complete_sources=False)["value"])
        self.assertIsNone(k1_verdict(panels, None)["value"])
        for cards, name, key, value in (
            ("on", "A152", "value", 90.99),
            ("on", "A152", "empty", 8),
            ("off", "A152", "value", 88.99),
            ("on", "SYNTH_HOLD", "value", 91.79),
            ("on", "H20", "timeouts", 1),
        ):
            failed = copy.deepcopy(panels)
            failed[cards][name][key] = value
            self.assertEqual(k1_verdict(failed, parent)["value"], "fail")


if __name__ == "__main__":
    unittest.main()
