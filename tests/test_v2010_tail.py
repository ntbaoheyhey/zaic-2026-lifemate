import copy
import random
import unittest

from v2010_epoch import decision
from v2010_score import boundary
from v2010_stable import GUARD, fingerprint, recipe, source_order
from v2010_tail import (
    PARALLEL_LAUNCH,
    require_launch_verdicts,
    validate_parent,
    validate_start,
)


class RetainedTailTests(unittest.TestCase):
    def fixture(self):
        full = [f"clean-{i}" for i in range(3267)]
        order = list(full)
        random.Random(2026).shuffle(order)
        pins = {"adapter_config.json": "a" * 64, "adapter_model.safetensors": "b" * 64}
        config = {
            "authorization": "USER-APPROVED v20.10",
            "initiative": "I18",
            "variant": "G1",
            "fit_arm": "I18",
            "epochs": 1,
            "rank": 64,
            "supervision": "all",
            "parallelism": "single",
            "compact_json": False,
            "lora_input_autocast": True,
            "grad_clip": 1.0,
            "warmup_ratio": 0.05,
            "collapse_guard": copy.deepcopy(GUARD),
            "attempt_cap_seconds": 43200,
            "hard_wall_seconds": 14400,
            "learning_rate": 2.5e-5,
            "gradient_accumulation": 4,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "source_ids": order[1546:],
            "excluded_ancestry": ["heldout"],
            "messages_sha256": "c" * 64,
            "controller": {"timeout": 30},
            "prefix_support": {
                "full_source_ids": full,
                "seen_source_ids": order[:1546],
                "parent_job": "v20-i13-lr-b-01",
                "parent_status": "INCOMPLETE",
                "parent_g1_pass": False,
                "training_sha256": "d" * 64,
                "adapter_sha256": pins,
            },
            "warm_start_spec": {
                "job": "v20-i13-lr-b-01",
                "checkpoint_complete": False,
                "checkpoint_record": "fit/training.json",
                "adapter_directory": "fit/adapter",
                "checkpoint_record_sha256": "d" * 64,
                "adapter_sha256": pins,
            },
        }
        parent = {
            "attempts": 1546,
            "source_config": {
                "initiative": "I13",
                "source_ids": order[:1600],
                "parent_source_ids": full,
                "excluded_ancestry": ["heldout"],
            },
            "adapter_sha256": pins,
        }
        return config, parent

    def test_prefix_identity_no_replay_or_heldout_leakage(self):
        cfg, parent = self.fixture()
        rows = [{"id": sid} for sid in cfg["source_ids"]]
        self.assertEqual(recipe(cfg, rows)["schedule_total_updates"], 431)
        validate_parent(cfg, parent)
        broken = copy.deepcopy(cfg)
        broken["source_ids"][0] = broken["prefix_support"]["seen_source_ids"][0]
        with self.assertRaisesRegex(ValueError, "disjoint"):
            recipe(broken, [{"id": sid} for sid in broken["source_ids"]])
        with self.assertRaisesRegex(ValueError, "ancestry"):
            recipe(cfg, [{**rows[0], "parent_id": "heldout"}] + rows[1:])
        broken = copy.deepcopy(parent)
        broken["attempts"] = 1600
        with self.assertRaisesRegex(ValueError, "mounted I13"):
            validate_parent(cfg, broken)
        broken = copy.deepcopy(cfg)
        broken["warm_start_spec"]["checkpoint_complete"] = True
        with self.assertRaisesRegex(ValueError, "incomplete I13"):
            recipe(broken, rows)

    def test_cpu_preparation_cannot_launch_ahead_of_current_arms(self):
        cfg, _ = self.fixture()
        plan = {"initiative": "I18", "hard_wall_seconds": 14400}
        with self.assertRaisesRegex(ValueError, "waits"):
            validate_start(plan, cfg)
        reports = {
            arm: {
                "arm": arm,
                "epoch": 1,
                "epoch_complete": False,
                "guard_status": "STOP",
                "continuation_eligible": False,
            }
            for arm in ("S2", "S3")
        }
        validate_start({**plan, "i18_launch_guards": reports}, cfg)
        reports["S3"]["guard_status"] = "CONTINUE"
        with self.assertRaisesRegex(ValueError, "waits"):
            require_launch_verdicts(reports["S2"], reports["S3"])

    def test_short_or_erroneous_probe_cannot_authorize_full_tail(self):
        cfg, _ = self.fixture()
        plan = {"job": "pilot", "hard_wall_seconds": 14400}
        quality = {
            "complete": True,
            "expected": 20,
            "score": 40,
            "timeouts": 1,
            "execution_errors": 0,
        }
        order = source_order(1721, 0)
        for count, errors, eligible in (
            (796, 0, False),
            (800, 1, False),
            (800, 0, True),
        ):
            with self.subTest(count=count, errors=errors):
                training = {
                    "source_config": cfg,
                    "epoch": 1,
                    "complete": False,
                    "segment_sources": count,
                    "next_position": {"epoch": 0, "cursor": count},
                    "guard": {
                        "fingerprint": fingerprint(cfg),
                        "epoch": 0,
                        "cursor": count,
                        "sources_seen": count,
                        "loss_guard_stop": False,
                    },
                }
                steps = [
                    {"source": cfg["source_ids"][order[p]], "position": p, "epoch": 1}
                    for p in range(count)
                ]
                result = boundary(
                    plan,
                    cfg,
                    training,
                    steps,
                    {**quality, "execution_errors": errors},
                    {"job": "pilot", "gpu_hours_actual": 2},
                    {"elapsed_seconds": 7100, "hard_budget_seconds": 14400},
                )
                self.assertEqual(result["continuation_eligible"], eligible)
                self.assertFalse(result["g1_pass"])

    def test_explicit_parallel_policy_preserves_measured_guard_verdicts(self):
        cfg, _ = self.fixture()
        stopped = {
            "arm": "S2",
            "epoch": 1,
            "epoch_complete": False,
            "guard_status": "STOP",
            "continuation_eligible": False,
        }
        continuing = {
            **stopped,
            "arm": "S3",
            "guard_status": "CONTINUE",
            "continuation_eligible": True,
            "sources_seen": 800,
            "loss_guard_stop": False,
            "h20": {
                "complete": True,
                "score": 35.666667,
                "timeouts": 1,
                "execution_errors": 0,
            },
        }
        plan = {
            "initiative": "I18",
            "hard_wall_seconds": 14400,
            "i18_launch_policy": PARALLEL_LAUNCH,
            "i18_launch_guards": {"S2": stopped, "S3": continuing},
        }
        before = copy.deepcopy(plan)
        validate_start(plan, cfg)
        self.assertEqual(plan, before)
        with self.assertRaisesRegex(ValueError, "waits"):
            require_launch_verdicts(stopped, continuing)
        for changed in (
            {"sources_seen": 799},
            {"guard_status": "STOP"},
            {"continuation_eligible": False},
            {"loss_guard_stop": True},
            {"h20": {**continuing["h20"], "complete": False}},
            {"h20": {**continuing["h20"], "timeouts": 5}},
            {"h20": {**continuing["h20"], "score": 29.99}},
            {"h20": {**continuing["h20"], "execution_errors": 1}},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                require_launch_verdicts(
                    stopped, {**continuing, **changed}, policy=PARALLEL_LAUNCH
                )
        with self.assertRaises(ValueError):
            require_launch_verdicts(stopped, continuing, policy="unregistered")
        with self.assertRaises(ValueError):
            require_launch_verdicts(
                {**stopped, "continuation_eligible": True},
                continuing,
                policy=PARALLEL_LAUNCH,
            )

    def test_full_clean_gate_does_not_authorize_a_second_tail_epoch(self):
        quality = {
            "status": "PASS",
            "public_candidate": True,
            "panels": {
                name: {"complete": True, "score": score, "execution_errors": 0}
                for name, score in (("H150", 60), ("A152", 35))
            },
        }
        context = {
            "arm": "I18",
            "epoch": 1,
            "guard_status": "CONTINUE",
            "parent_job": "fit",
            "evaluation_job": "eval",
            "evaluation_cap_seconds": 7200,
            "prior_charged_seconds": 18000,
        }
        result = decision(
            quality,
            context,
            {"job": "eval", "gpu_hours_actual": 1},
            {"hard_budget_seconds": 7200, "elapsed_seconds": 3500},
        )
        self.assertTrue(result["g1_pass"])
        self.assertFalse(result["continuation_eligible"])
