import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from v26_g1_private import gold_fixture, pinned
from v26_g1_seeds import content_hash


class PrivateFixtureTests(unittest.TestCase):
    def fixture(self):
        action = {"name": "fixture.add", "arguments": {}}
        row = {
            "id": "syn-c-c50-000001",
            "audio_text": "Do the invented action.",
            "context": {"installed_apps": {"fixture": {"tools": ["fixture.add"]}}},
            "environment": {"_meta": {"fixture": True}, "app": {"count": 0}},
            "meta": {"source": "C", "environment_stage": "before_history"},
            "history": [
                {
                    "role": "assistant",
                    "tool_calls": [action],
                    "tool_results": [{"ok": True, "count": 1}],
                }
            ],
            "label": {
                "tool_calls": [action],
                "tool_results": [{"ok": True, "count": 2}],
            },
            "state_hash_final": content_hash({"app": {"count": 2}}),
        }

        class Env:
            def __init__(self, split, sid, root):
                initial = json.loads(
                    (
                        Path(root) / split / f"{split}_environment" / sid / "state.json"
                    ).read_text()
                )
                self.state = {k: v for k, v in initial.items() if k != "_meta"}
                self.calls = []

            def get_state(self):
                return copy.deepcopy(self.state)

            def get_state_hash(self):
                return content_hash(self.state)

            def get_tool_calls(self):
                return self.calls

            def validate(self, name, arguments):
                return {"ok": name == "fixture.add" and arguments == {}}

            def call(self, name, arguments):
                self.calls.append({"name": name, "arguments": arguments})
                self.state["app"]["count"] += 1
                return {"ok": True, "count": self.state["app"]["count"]}

        return (
            row,
            SimpleNamespace(ToolEnv=Env),
            {"fixture.add": {"name": "fixture.add", "parameters": {}}},
        )

    def test_history_is_executed_once_and_current_calls_restart_in_fresh_env(self):
        row, runtime, catalog = self.fixture()
        before = copy.deepcopy(row)
        with tempfile.TemporaryDirectory() as tmp:
            result, trajectory = gold_fixture(row, runtime, catalog, tmp)
            reopened = runtime.ToolEnv("train", row["id"], root=tmp)
            self.assertEqual(reopened.get_state(), {"app": {"count": 1}})
            self.assertEqual(reopened.get_tool_calls(), [])
            self.assertEqual(result["label"]["final_state"], {"app": {"count": 2}})
            self.assertEqual(len(trajectory["steps"]), 1)
            self.assertEqual(row, before)
            self.assertTrue(result["audio"].startswith("invented:"))

    def test_changed_gold_hash_and_fabricated_observations_are_rejected(self):
        for case in ("hash", "history", "gold", "schema", "stage"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                row, runtime, catalog = self.fixture()
                if case == "hash":
                    row["state_hash_final"] = "wrong"
                elif case == "history":
                    row["history"][0]["tool_results"][0]["count"] = 999
                elif case == "gold":
                    row["label"]["tool_results"][0]["count"] = 999
                elif case == "schema":
                    row["history"][0]["tool_calls"][0]["arguments"] = {"invented": True}
                else:
                    row["meta"]["environment_stage"] = "current"
                with self.assertRaises(ValueError):
                    gold_fixture(row, runtime, catalog, tmp)

    def test_pin_check_rejects_changed_sources_and_paths_outside_repo(self):
        import hashlib

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "repo").mkdir()
            (root / "fixture").write_bytes(b"original")
            pin = hashlib.sha256(b"original").hexdigest()
            with self.assertRaises(ValueError):
                pinned(root / "repo", {"path": "../fixture", "sha256": pin})
            (root / "repo/source").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                pinned(root / "repo", {"path": "source", "sha256": pin})


if __name__ == "__main__":
    unittest.main()
