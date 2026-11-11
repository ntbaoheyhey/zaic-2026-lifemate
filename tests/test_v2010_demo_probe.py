import copy
import unittest
from types import SimpleNamespace

from v208_merge_worker import probe_spec
from v2010_demo_probe import validate_inputs, verdict


class DemonstrationPilotTests(unittest.TestCase):
    def fixture(self):
        ids = [f"held-{i}" for i in range(50)]
        control = {
            "controller": "native",
            "timeout": 30,
            "max_tokens": 256,
            "context_limit": 16384,
            "fewshot_token_budget": 0,
        }
        cfg = {
            "initiative": "I19",
            "authorization": "USER PRE-APPROVED v20.6",
            "training": False,
            "sample_ids": ids,
            "excluded_ancestry": ids,
            "control_controller": control,
            "controller": {**control, "fewshot_token_budget": 2048},
            "bank_pins": {"pin": "fixed"},
        }
        evaluation = {"panels": {"h50": ids}}
        rows = [{"id": sid} for sid in ids]
        bank = SimpleNamespace(
            pin=cfg["bank_pins"], examples=[{"id": f"train-{i}"} for i in range(530)]
        )
        return cfg, evaluation, rows, bank

    def test_heldout_ancestry_and_evaluation_labels_are_rejected(self):
        fixture = self.fixture()
        self.assertEqual(len(validate_inputs(*fixture)), 50)
        for mutation in (
            lambda c, e, r, b: b.examples[0].update(id="held-0"),
            lambda c, e, r, b: r[0].update(tool_calls=[]),
            lambda c, e, r, b: r.reverse(),
            lambda c, e, r, b: c["controller"].update(timeout=31),
            lambda c, e, r, b: c["controller"].update(max_tokens=512),
            lambda c, e, r, b: c["controller"].update(fewshot_token_budget=4096),
        ):
            changed = copy.deepcopy(fixture)
            mutation(*changed)
            with self.assertRaises(ValueError):
                validate_inputs(*changed)

    def test_quality_gain_does_not_waive_timeouts_errors_or_cap(self):
        control = {
            "complete": True,
            "score": 61.86666666666668,
            "timeouts": 1,
            "execution_errors": 0,
        }
        good = {**control, "score": control["score"] + 3}
        self.assertEqual(verdict(good, control, 1, 3600)["status"], "PASS_I19_PILOT")
        for change in (
            {"timeouts": 2},
            {"execution_errors": 1},
            {"score": 64},
            {"complete": False},
        ):
            self.assertFalse(
                verdict({**good, **change}, control, 1, 3600)[
                    "full_heldout_evaluation_eligible"
                ]
            )
        for hours, seconds in ((1.001, 3500), (1, 3601)):
            self.assertFalse(verdict(good, control, hours, seconds)["cap_pass"])
        for key in ("g1_pass", "g3_recipe_eligible", "promotion"):
            self.assertFalse(verdict(good, control, 1, 3600)[key])

    def test_worker_refuses_training_or_more_than_one_hour(self):
        plan = {
            "initiative": "I19",
            "authorization": "USER PRE-APPROVED v20.6",
            "training": False,
            "hard_wall_seconds": 3600,
        }
        self.assertEqual(probe_spec(plan), (3600, "v2010_demo_probe.py"))
        for change in ({"training": True}, {"hard_wall_seconds": 3601}):
            with self.assertRaises(ValueError):
                probe_spec({**plan, **change})
