import copy
import unittest
from unittest.mock import patch

import plan_execute_experiment as exp
from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item
from test_plan_execute import program, step


def summary(valid=4):
    return {
        "samples": 4,
        "watchdog_verified": True,
        "timeouts": 0,
        "execution_errors": 0,
        "sources_with_valid_program": valid,
    }


class PlanExecuteExperimentTests(unittest.TestCase):
    def review(self):
        return {
            "stage": "S1",
            "decision": "proceed",
            "manifest_sha256": "frozen",
            "runtime": {"same": True},
            "models": {"same": True},
            "all_12_traces_reviewed": True,
            "unresolved_blockers": [],
            "findings": ["Every trace manually inspected"],
            "limitations": ["Four samples do not establish quality"],
            "summaries": {a: summary() for a in exp.ARMS},
            "evidence_sha256": {
                f"preflight4-{a}{s}": "a" * 64
                for a in exp.ARMS
                for s in (".jsonl", ".traces.jsonl", ".summary.json")
            },
        }

    def test_full_rejects_missing_revise_or_unbound_review(self):
        valid = self.review()
        exp.require_review(valid, "frozen", {"same": True}, {"same": True})
        mutations = [
            {},
            {**valid, "decision": "revise"},
            {**valid, "all_12_traces_reviewed": False},
            {**valid, "evidence_sha256": {}},
            {**valid, "unresolved_blockers": ["bad bindings"]},
            {**valid, "limitations": []},
            {**valid, "manifest_sha256": "changed"},
        ]
        for review in mutations:
            with self.subTest(review=review), self.assertRaises(ValueError):
                exp.require_review(review, "frozen", {"same": True}, {"same": True})
        for runtime, models in (({}, {"same": True}), ({"same": True}, {})):
            with self.assertRaises(ValueError):
                exp.require_review(valid, "frozen", runtime, models)

    def test_preflight_requires_every_arm_and_retains_failures(self):
        summaries = {a: summary() for a in exp.ARMS}
        self.assertTrue(exp.technical_preflight(summaries))
        for change in (
            {"timeouts": 1},
            {"execution_errors": 1},
            {"samples": 3},
            {"watchdog_verified": False},
        ):
            broken = copy.deepcopy(summaries)
            broken["native-mmr"].update(change)
            self.assertFalse(exp.technical_preflight(broken))
        summaries["plan-execute"]["sources_with_valid_program"] = 0
        self.assertFalse(exp.technical_preflight(summaries))
        self.assertFalse(exp.technical_preflight({}))

    def test_summary_deduplicates_native_generation_but_not_different_turns(self):
        trace = {
            "id": "x",
            "elapsed_seconds": 1,
            "watchdog_seconds": 30,
            "watchdog_kind": "spawn-process-sigkill",
            "trace": [
                {"step": 0, "model_output": "two calls", "generated_tokens": 20},
                {"step": 0, "model_output": "two calls", "generated_tokens": 20},
                {"step": 1, "model_output": "done", "generated_tokens": 3},
            ],
        }
        measured = exp.stage_summary([{"id": "x", "tool_calls": []}], [trace], ["x"])
        self.assertEqual(measured["recorded_generations"], 2)
        self.assertEqual(measured["recorded_generated_tokens"], 23)

    def test_timeout_does_not_count_unparsed_program_as_valid(self):
        trace = {
            "id": "x",
            "controller": "plan-execute",
            "elapsed_seconds": 30,
            "timed_out": True,
            "trace": [{"turn": 0, "model_output": program()}],
        }
        measured = exp.stage_summary([{"id": "x", "tool_calls": []}], [trace], ["x"])
        self.assertEqual(measured["sources_with_valid_program"], 0)
        self.assertEqual(measured["timeouts"], 1)
        self.assertEqual(measured["token_counts_missing"], 1)

    def test_switching_candidate_clears_bank_and_uses_existing_environment(self):
        worker = object.__new__(exp.ArchitectureSample)
        worker.bank = object()
        worker.root, worker.catalog = ".", CATALOG
        worker.tensor_count = 0
        env = FakeEnv()
        worker.backend = ScriptedBackend([program(step("r", "light.list"))])
        row = {
            "id": "x",
            "audio": "x.wav",
            "audio_text": "Bật đèn",
            "history": [],
            "context": item()["context"],
        }
        worker.config = {**exp.arm_config("native-mmr"), "fewshot_bank": worker.bank}
        with patch.object(worker, "sample_environment", return_value=env) as create:
            result = worker(
                {**row, "_architecture_arm": "plan-execute"}, lambda x: None
            )
        create.assert_called_once()
        self.assertNotIn("fewshot_bank", worker.config)
        self.assertEqual(result["prediction"]["tool_calls"], env.get_tool_calls())
        self.assertEqual(result["trace"]["architecture_arm"], "plan-execute")
        self.assertEqual(worker.config["max_tokens"], 512)

    def test_arm_wrapper_does_not_mutate_input_or_close_shared_worker(self):
        from unittest.mock import Mock

        shared = Mock()
        arm = exp.ArmWatchdog(shared, "plan-execute")
        row = {"id": "x"}
        arm.run(row, "attempt")
        arm.close()
        self.assertEqual(row, {"id": "x"})
        shared.run.assert_called_once_with(
            {"id": "x", "_architecture_arm": "plan-execute"}, "attempt"
        )
        shared.close.assert_not_called()

    def test_unknown_arms_rejected_and_fixed_budgets(self):
        with self.assertRaises(ValueError):
            exp.arm_config("new")
        self.assertEqual(exp.arm_config("native-mmr")["fewshot_token_budget"], 2048)
        self.assertEqual(exp.arm_config("native-zero")["fewshot_token_budget"], 0)
        for arm in exp.ARMS:
            cfg = exp.arm_config(arm)
            self.assertEqual(cfg["timeout"], 30)
            self.assertEqual(cfg["context_limit"], 16384)

    def test_changed_reordered_and_duplicate_panels_rejected(self):
        for ids in (["x"] * 152, [str(i) for i in range(152)], []):
            with self.assertRaises(ValueError):
                exp.validate_rows([], ids)


if __name__ == "__main__":
    unittest.main()
