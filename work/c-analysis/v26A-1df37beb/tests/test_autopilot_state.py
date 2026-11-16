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


class V5CheckpointTests(unittest.TestCase):
    def test_submission_reservation_preserves_other_state_and_blocks_other_jobs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            original = {
                "rule_version": "v5",
                "p2_v5": {"user_paused": False, "other_session": {"unchanged": 1}},
                "reservations": [{"id": "pub-synthetic-01", "status": "active"}],
            }
            state.update_state(path, lambda old: original)
            with self.assertRaisesRegex(ValueError, "owns the Mac model slot"):
                state.reserve_run(path, "other", "dev-A", "candidate", "source")
            for run in ("pub-synthetic-01-smoke", "pub-synthetic-01"):
                state.reserve_run(path, run, "public_test", "submission", "source")
            current = json.loads(path.read_text())
            self.assertEqual(current["p2_v5"]["other_session"], {"unchanged": 1})
            current["reservations"][0]["status"] = "released"
            state.update_state(path, lambda old: current)
            state.reserve_run(path, "other", "dev-A", "candidate", "source")

    def test_migration_preserves_archive_budget_and_historical_provenance(self):
        with tempfile.TemporaryDirectory(dir=".") as folder:
            path, archive = Path(folder) / "state.json", Path(folder) / "archive.json"
            old = {
                "rule_version": "v4",
                "user_paused": True,
                "dev_b_uses": 2,
                "validation_uses": 0,
                "history": {"keep": [1, 2]},
                "reserved_runs": {
                    "old-run": {
                        "partition": "dev-A",
                        "purpose": "candidate",
                        "fingerprint": "abc",
                    }
                },
            }
            state.atomic_write(path, old)
            result = state.migrate_v5(path, archive)
            self.assertEqual(json.loads(archive.read_text()), old)
            self.assertEqual(set(result), state.V5_KEYS)
            self.assertFalse(result["p2_v5"]["user_paused"])
            state.migrate_v5(path, archive)
            state.reserve_run(path, "old-run", "dev-A", "candidate", "abc")
            with self.assertRaises(ValueError):
                state.reserve_run(path, "old-run", "dev-A", "candidate", "different")
            for run, partition in [
                ("new", "dev-B"),
                ("new", "validation"),
                ("pub-baseline-01", "public_test"),
            ]:
                with self.assertRaises(ValueError):
                    state.reserve_run(path, run, partition, "candidate", "abc")
            state.reserve_run(path, "new-a", "dev-A", "asr-only", "abc")
            state.reserve_run(path, "new-a", "dev-A", "asr-only", "abc")
            current = json.loads(path.read_text())
            self.assertEqual(current["dev_b_uses"], 2)
            self.assertEqual(len(current["p2_v5"]["reserved_runs"]), 1)
            self.assertEqual(json.loads(archive.read_text()), old)
            with self.assertRaises(ValueError):
                state.update_state(path, lambda old: {**old, "unbounded_history": {}})

    def test_migration_does_not_overwrite_an_existing_archive(self):
        with tempfile.TemporaryDirectory(dir=".") as folder:
            path, archive = Path(folder) / "state.json", Path(folder) / "archive.json"
            state.atomic_write(path, {"rule_version": "v4", "dev_b_uses": 2})
            state.atomic_write(archive, {"different": True})
            with self.assertRaises(ValueError):
                state.migrate_v5(path, archive)
            self.assertEqual(json.loads(archive.read_text()), {"different": True})
            self.assertEqual(json.loads(path.read_text())["rule_version"], "v4")
