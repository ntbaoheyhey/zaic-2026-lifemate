import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from autopilot_state import atomic_write, reserve_run
from reserve_v7_audio_pair import PURPOSE, records_for, reserve_pair


class V7AudioPairTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(folder.name)
        Path("outputs").mkdir()
        Path("outputs/dev-ab.json").write_text('{"fixture": "full-manifest"}')
        self.state = Path("outputs/state.json")
        self.journal = Path("experiments.jsonl")
        self.original = {
            "rule_version": "v7-A",
            "user_paused": False,
            "best": {"id": "retained"},
            "dev_b_uses": 2,
            "validation_uses": 0,
            "running_jobs": [],
            "reservations": [{"id": "foreign", "status": "waiting", "opaque": 7}],
            "foreign_metadata": {"preserve": True},
        }
        self.state.write_text(json.dumps(self.original))
        self.control = {"id": "C1+L3+E5+L5", "scores_mac": {"dev_a_audio": 14.0}}
        self.best = {"id": "retained", "scores_mac": {"dev_a_audio": 17.0}}
        self.summary = {
            "decision": "keep",
            "gate": {"passed": True},
            "report": {
                "partition": "dev-A",
                "runs": [
                    {"samples": 152, "mode": "live-audio", "score": score}
                    for score in (14.0, 17.0)
                ],
                "paired": {"samples": 152},
            },
        }
        self.members = {
            role: {
                "id": role,
                "command": [
                    sys.executable,
                    "-c",
                    "pass",
                    "--partition",
                    "dev-B",
                    "--manifest",
                    "outputs/dev-ab.json",
                    "--asr-backend",
                    "mlx",
                    "--asr-model",
                    "models/" + role,
                ],
            }
            for role in ("control", "candidate")
        }

    def reserve(self):
        return reserve_pair(
            self.state,
            self.journal,
            "pair",
            self.members,
            self.best,
            self.control,
            self.summary,
            "test-commit",
        )

    def test_launcher_both_members_and_resume_charge_only_once(self):
        result = self.reserve()
        self.assertEqual(result["dev_b_uses"], 3)
        self.assertEqual(result["reservations"], self.original["reservations"])
        self.assertEqual(result["foreign_metadata"], self.original["foreign_metadata"])
        for role in ("control", "candidate", "candidate"):
            member = self.members[role]
            launched = subprocess.run(
                [
                    sys.executable,
                    str(REPO / "scripts/launch_job.py"),
                    "--state",
                    str(self.state),
                    "--id",
                    role,
                    "--partition",
                    "dev-B",
                    "--purpose",
                    PURPOSE,
                    "--log",
                    "outputs/" + role + ".log",
                    "--output",
                    "outputs/" + role + ".jsonl",
                    "--",
                    *member["command"],
                    "--resume",
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(launched.returncode, 0, launched.stderr)
        result = self.reserve()
        self.assertEqual(result["dev_b_uses"], 3)
        self.assertEqual(result["validation_uses"], 0)
        self.assertEqual(len(self.journal.read_text().splitlines()), 1)
        with self.assertRaises(ValueError):
            reserve_run(self.state, "third", "dev-B", PURPOSE, "unreserved")

    def test_active_reservation_job_pause_and_budget_fail_without_charge(self):
        for changes in (
            {"reservations": [{"id": "foreign", "status": "active"}]},
            {"running_jobs": [{"id": "in-progress"}]},
            {"user_paused": True},
            {"rule_version": "v6"},
            {"dev_b_uses": 6},
            {"best": {"id": "changed"}},
            {"reserved_runs": {"control": {"historical": True}}},
        ):
            with self.subTest(changes=changes):
                self.state.write_text(json.dumps({**self.original, **changes}))
                before = self.state.read_bytes()
                with self.assertRaises(ValueError):
                    self.reserve()
                self.assertEqual(self.state.read_bytes(), before)
                self.assertFalse(self.journal.exists())

    def test_insufficient_gain_failed_gate_or_partial_evidence_rejected(self):
        original = copy.deepcopy(self.summary)
        for mutate in (
            lambda s: s.update(decision="discard"),
            lambda s: s["gate"].update(passed=False),
            lambda s: s["report"].update(partition="dev-B"),
            lambda s: s["report"]["runs"][0].update(samples=151),
            lambda s: s["report"]["runs"][1].update(mode="gold"),
            lambda s: s["report"]["paired"].update(samples=151),
            lambda s: s["report"]["runs"][1].update(score=18.0),
        ):
            self.summary = copy.deepcopy(original)
            mutate(self.summary)
            with self.assertRaises(ValueError):
                self.reserve()
        self.summary = original
        for score in (16.99, float("nan"), float("inf")):
            self.best["scores_mac"]["dev_a_audio"] = score
            with self.assertRaises(ValueError):
                self.reserve()
        self.assertFalse(self.journal.exists())
        self.assertEqual(json.loads(self.state.read_text()), self.original)

    def test_audio_subset_and_ambiguous_options_are_rejected(self):
        for extra in (
            ["--limit", "2"],
            ["--limit=2"],
            ["--transcripts=cache.json"],
            ["--partition", "dev-A"],
            ["--partition=dev-A"],
            ["--manifest", "subset.json"],
            ["--manifest=subset.json"],
            ["--asr-model"],
        ):
            with self.subTest(extra=extra):
                members = copy.deepcopy(self.members)
                members["candidate"]["command"].extend(extra)
                with self.assertRaises(ValueError):
                    records_for(members)
        with self.assertRaises(ValueError):
            records_for({**self.members, "third": self.members["control"]})

    def test_source_command_manifest_and_evidence_changes_cannot_reuse(self):
        self.reserve()
        before = self.state.read_bytes()
        self.members["candidate"]["command"].append("--changed")
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.reserve()
        self.members["candidate"]["command"].pop()
        Path("src/lifemate").mkdir(parents=True)
        source = Path("src/lifemate/test_source.py")
        source.write_text("# changed source\n")
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.reserve()
        source.unlink()
        Path("outputs/dev-ab.json").write_text('{"fixture": "changed"}')
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.reserve()
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(len(self.journal.read_text().splitlines()), 1)

    def test_journal_precedes_state_and_interrupted_write_recovers_once(self):
        def fail_write(path, value):
            self.assertTrue(self.journal.exists())
            self.assertEqual(json.loads(self.state.read_text())["dev_b_uses"], 2)
            raise OSError("simulated interruption")

        with (
            patch("autopilot_state.atomic_write", side_effect=fail_write),
            self.assertRaises(OSError),
        ):
            self.reserve()
        with patch("autopilot_state.atomic_write", wraps=atomic_write):
            result = self.reserve()
        self.assertEqual(result["dev_b_uses"], 3)
        self.assertEqual(len(self.journal.read_text().splitlines()), 1)
        self.reserve()
        self.assertEqual(len(self.journal.read_text().splitlines()), 1)

    def test_interrupted_charge_with_changed_budget_requires_reconciliation(self):
        with (
            patch("autopilot_state.atomic_write", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            self.reserve()
        self.state.write_text(json.dumps({**self.original, "dev_b_uses": 3}))
        with self.assertRaisesRegex(ValueError, "reconciliation"):
            self.reserve()
        self.assertEqual(json.loads(self.state.read_text())["dev_b_uses"], 3)

    def test_missing_reservation_journal_cannot_silently_resume(self):
        self.reserve()
        self.journal.unlink()
        with self.assertRaisesRegex(ValueError, "missing provenance"):
            self.reserve()


if __name__ == "__main__":
    unittest.main()
