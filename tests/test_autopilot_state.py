import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "autopilot_state",
    Path(__file__).resolve().parents[1] / "scripts/autopilot_state.py",
)
state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state)


class CheckpointTests(unittest.TestCase):
    def test_heldout_reservations_are_charged_once_and_locked_by_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state.update_state(path, lambda old: {"phase": "P0"})
            with self.assertRaises(ValueError):
                state.reserve_run(path, "candidate", "dev-B", "candidate", "source")
            state.reserve_run(path, "replay", "dev-B", "gold-replay", "source")
            state.reserve_run(path, "replay", "dev-B", "gold-replay", "source")
            self.assertEqual(json.loads(path.read_text())["dev_b_uses"], 1)
            with self.assertRaises(ValueError):
                state.reserve_run(path, "replay", "dev-B", "gold-replay", "changed")
            with self.assertRaises(ValueError):
                state.reserve_run(path, "final", "validation", "candidate", "source")

    def test_failed_replace_keeps_old_checkpoint_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state.atomic_write(path, {"phase": "P0"})
            original = path.read_bytes()
            with (
                patch.object(state.os, "replace", side_effect=OSError("interrupted")),
                self.assertRaises(OSError),
            ):
                state.atomic_write(path, {"phase": "P1"})
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_non_json_value_never_damages_existing_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state.atomic_write(path, {"phase": "P0"})
            with self.assertRaises(ValueError):
                state.atomic_write(path, {"score": float("nan")})
            self.assertEqual(json.loads(path.read_text()), {"phase": "P0"})

    def test_use_counters_cannot_decrease_or_exceed_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state.update_state(path, lambda old: {**old, "dev_b_uses": 1})
            for count in (0, 7, -1, True):
                with self.subTest(count=count), self.assertRaises(ValueError):
                    state.update_state(
                        path, lambda old, count=count: {**old, "dev_b_uses": count}
                    )
            self.assertEqual(json.loads(path.read_text())["dev_b_uses"], 1)

            def mutate(old):
                old["dev_b_uses"] = 0
                return old

            with self.assertRaises(ValueError):
                state.update_state(path, mutate)

    def test_journal_append_only_and_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "experiments.jsonl"
            event = {
                "id": "E0-1",
                "partition": "dev-A",
                "commit": "test",
                "decision": "keep",
                "reason": "synthetic test",
            }
            state.append_experiment(path, event)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                state.append_experiment(path, event)
            state.append_experiment(path, {**event, "id": "E0-2"})
            self.assertTrue(path.read_bytes().startswith(before))
            with self.assertRaises(ValueError):
                state.append_experiment(path, {**event, "id": "bad", "label": {}})
