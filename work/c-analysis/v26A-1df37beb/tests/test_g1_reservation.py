import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from autopilot_state import reserve_run
from reserve_g1_pair import reserve_pair


def members():
    return {
        role: {
            "id": "G1-" + role,
            "command": [sys.executable, "-c", f"print('{role}')"],
        }
        for role in ("control", "candidate")
    }


class G1PairTests(unittest.TestCase):
    def make_state(self, root, **overrides):
        path = Path(root) / "state.json"
        path.write_text(
            json.dumps(
                {
                    "phase": "P2",
                    "rule_version": "v3",
                    "pending_gate": "G1",
                    "dev_b_uses": 1,
                    "validation_uses": 0,
                    **overrides,
                }
            )
        )
        return path

    def test_actual_launcher_pair_and_resume_charge_once(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            path = self.make_state(folder)
            plan = members()
            result = reserve_pair(path, "G1-pair", plan)
            self.assertEqual(result["dev_b_uses"], 2)
            reserve_pair(path, "G1-pair", plan)
            for member in [plan["control"], plan["candidate"], plan["candidate"]]:
                result = subprocess.run(
                    [
                        sys.executable,
                        str(repo / "scripts/launch_job.py"),
                        "--state",
                        str(path),
                        "--id",
                        member["id"],
                        "--partition",
                        "dev-B",
                        "--purpose",
                        "g1-confirmation",
                        "--log",
                        str(Path(folder) / (member["id"] + ".log")),
                        "--output",
                        str(Path(folder) / (member["id"] + ".json")),
                        "--",
                        *member["command"],
                    ],
                    check=False,
                    cwd=repo,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(path.read_text())["dev_b_uses"], 2)
            state = json.loads(path.read_text())
            self.assertEqual(state["validation_uses"], 0)
            self.assertEqual(len(state["reserved_runs"]), 2)
            reserve_run(path, "separate", "dev-B", "candidate", "fingerprint")
            self.assertEqual(json.loads(path.read_text())["dev_b_uses"], 3)

    def test_wrong_gate_budget_or_reusing_historical_reservation_is_atomic(self):
        for overrides in (
            {"pending_gate": "G4"},
            {"rule_version": "v2.1"},
            {"dev_b_uses": 6},
            {"reserved_runs": {"G1-control": {"historical": True}}},
        ):
            with (
                self.subTest(overrides=overrides),
                tempfile.TemporaryDirectory() as folder,
            ):
                path = self.make_state(folder, **overrides)
                original = path.read_bytes()
                with self.assertRaises(ValueError):
                    reserve_pair(path, "G1-pair", members())
                self.assertEqual(path.read_bytes(), original)

    def test_changed_member_cannot_resume_and_third_member_cannot_join(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.make_state(folder)
            plan = members()
            reserve_pair(path, "pair", plan)
            original = path.read_bytes()
            changed = copy.deepcopy(plan)
            changed["candidate"]["command"][-1] = "print('changed')"
            with self.assertRaisesRegex(ValueError, "different provenance"):
                reserve_pair(path, "pair", changed)
            with self.assertRaisesRegex(ValueError, "exactly"):
                reserve_pair(path, "pair", {**plan, "third": plan["candidate"]})
            with self.assertRaisesRegex(ValueError, "differ"):
                reserve_pair(
                    path,
                    "pair2",
                    {"control": plan["control"], "candidate": plan["control"]},
                )
            with self.assertRaisesRegex(ValueError, "different provenance"):
                reserve_run(path, "G1-candidate", "dev-B", "g1-confirmation", "changed")
            self.assertEqual(path.read_bytes(), original)
