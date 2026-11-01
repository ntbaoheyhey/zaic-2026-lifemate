import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_baseline import FakeEnv

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location(
    "diagnose_runs", scripts / "diagnose_runs.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

CATALOG = {
    "light.list": {"kind": "read", "parameters": {"properties": {}}},
    "light.set": {
        "kind": "write",
        "parameters": {
            "properties": {"id": {}, "power": {}, "note": {}},
            "required": ["id"],
        },
    },
    "sys.ask_missing_info": {"kind": "meta", "parameters": {"properties": {}}},
}


def call(name, **arguments):
    return {"name": name, "arguments": arguments}


class DiagnosticsTests(unittest.TestCase):
    def test_paired_bootstrap_uses_same_ids_and_is_reproducible(self):
        control = {
            "details": [
                {"id": str(i), "score": 0.0, "state_match": False} for i in range(12)
            ]
        }
        candidate = {
            "details": [
                {"id": str(i), "score": 1.0, "state_match": True} for i in range(12)
            ]
        }
        result = module.paired_bootstrap(control, candidate)
        self.assertEqual(result["ci95"], [100.0, 100.0])
        self.assertEqual(result["higher"], 12)
        self.assertEqual(result, module.paired_bootstrap(control, candidate))
        with self.assertRaises(ValueError):
            module.paired_bootstrap(control, {"details": candidate["details"][:-1]})

    def test_taxonomy_is_exclusive_for_gold_groups(self):
        ask = call("sys.ask_missing_info")
        read = call("light.list")
        write = call("light.set", id="l1", power="on")
        for calls, expected in [
            ([], "empty"),
            ([ask], "ask_only"),
            ([read], "read_only"),
            ([write], "has_write"),
            ([ask, write], "ask_plus_action"),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(module.gold_category(calls, CATALOG), expected)

    def test_noop_uses_environment_hash_not_target_state(self):
        opened = []

        def environment(*args, **kwargs):
            env = FakeEnv()
            opened.append(env)
            return env

        rows = [
            {
                "id": "a",
                "label": {
                    "tool_calls": [call("light.set", id="l1", power="on")],
                    "final_state": {"secret": "must not become prediction"},
                },
            }
        ]
        runtime = SimpleNamespace(ToolEnv=environment)
        noop = module.baseline_predictions(rows, runtime, None, "do-nothing")
        self.assertEqual(noop, [{"id": "a", "tool_calls": [], "state_hash": "off"}])
        replay = module.baseline_predictions(rows, runtime, None, "gold-replay")
        self.assertEqual(replay[0]["state_hash"], "on")
        self.assertEqual(len(opened), 2)

    def test_optional_args_and_early_stop_are_evidence_flags(self):
        gold = call("light.set", id="l1", power="on")
        self.assertTrue(
            module.extra_optional(
                call("light.set", id="l1", power="on", note="extra"), gold, CATALOG
            )
        )
        self.assertFalse(
            module.extra_optional(
                call("light.set", id="l1", power="off", note="extra"), gold, CATALOG
            )
        )
        flags, _, _ = module.taxonomy(
            {"label": {"tool_calls": [gold]}},
            {"tool_calls": []},
            {"score": 0},
            {"stop_reason": "done"},
            CATALOG,
        )
        self.assertIn("possible_premature_stop", flags)
        self.assertIn("missing_write", flags)
