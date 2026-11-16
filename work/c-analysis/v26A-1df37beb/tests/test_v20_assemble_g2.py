import copy
import json
import tempfile
import unittest
from pathlib import Path

from v20_assemble_g2 import assemble


class AcceptedG2AssemblyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.action = {"name": "notes.create", "arguments": {"title": "Meeting"}}
        self.observation = {"ok": True, "note_id": "n1"}
        self.task = {
            "id": "program1",
            "template_id": "notes-main",
            "training_eligible": True,
            "runtime_panel": "train",
            "catalog_path": "catalog.json",
            "initial_state": {"never_visible": "hidden-marker"},
            "reference_hash": "verified-final-hash",
            "reference_calls": [self.action],
            "reference_results": [self.observation],
            "visible_input": {
                "context": {
                    "current_time": "2026-08-01T08:00:00+07:00",
                    "timezone": "Asia/Ho_Chi_Minh",
                    "installed_apps": {
                        "notes": {"tools": ["notes.list", "notes.create"]}
                    },
                    "user_profile": {},
                },
                "history": [],
                "request": "Create a note titled Meeting.",
            },
        }
        self.save(
            "catalog.json",
            {
                "apps": [
                    {
                        "tools": [
                            {"name": name, "description": name, "parameters": {}}
                            for name in ["notes.create", "notes.list"]
                        ]
                    }
                ]
            },
        )
        self.save("program/report.json", {"training_eligible": True, "tasks": 1})
        self.save("program/tasks.json", [self.task])
        self.wording = copy.deepcopy(self.task)
        self.wording.update(id="wording1", parent_id="program1")
        self.wording["visible_input"]["request"] = "Please create a Meeting note."
        self.save(
            "wording/verdict.json",
            {
                "status": "PASS",
                "manual_passed": 18,
                "manual_total": 20,
                "eligible_rewrites": 1,
            },
        )
        self.save("wording/eligible-tasks.json", [self.wording])
        self.save("wording/rejected-known.json", [])
        self.teacher = {
            "id": "program1",
            "accepted": True,
            "trajectory": {
                "id": "program1",
                "state_hash": "verified-final-hash",
                "actual_calls": [self.action],
                "observations": [{"action": self.action, "result": self.observation}],
            },
        }
        self.save("teacher/verdict.json", {"g2c_eligible": 1})
        self.save("teacher/trajectories.json", [self.teacher, {"accepted": False}])

    def save(self, path, value):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def run_assembly(self):
        return assemble(
            self.root,
            ["program"],
            ["wording"],
            ["teacher"],
            self.root / "assembled",
        )

    def test_consumes_accepted_evidence_without_oracles_or_duplicate_weight(self):
        report = self.run_assembly()
        self.assertEqual(
            report["accepted_inputs"], {"program": 1, "wording": 1, "teacher": 1}
        )
        self.assertEqual(report["training_rows"], 2)
        self.assertEqual(report["identical_variants_omitted"][0]["kind"], "teacher")
        self.assertFalse(report["launch_authorized"])
        self.assertFalse(report["g3_frozen"])
        text = (self.root / "assembled/messages.jsonl").read_text()
        self.assertNotIn("hidden-marker", text)
        self.assertNotIn("verified-final-hash", text)
        rows = [json.loads(line) for line in text.splitlines()]
        self.assertIn("Please create a Meeting note.", json.dumps(rows[1]["messages"]))
        self.assertEqual(rows[1]["parent_id"], "program1")
        with self.assertRaisesRegex(ValueError, "fresh"):
            self.run_assembly()

    def test_preserves_verified_teacher_observations_in_actual_order(self):
        action = {"name": "notes.list", "arguments": {}}
        self.teacher["trajectory"]["actual_calls"].insert(0, action)
        self.teacher["trajectory"]["observations"].insert(
            0, {"action": action, "result": {"ok": True, "notes": []}}
        )
        self.save("teacher/trajectories.json", [self.teacher])
        report = self.run_assembly()
        self.assertEqual(report["training_rows"], 3)
        rows = [
            json.loads(line)
            for line in (self.root / "assembled/messages.jsonl")
            .read_text()
            .splitlines()
        ]
        calls = [
            call["function"]["name"]
            for message in rows[-1]["messages"]
            for call in message.get("tool_calls", [])
        ]
        self.assertEqual(calls, ["notes.list", "notes.create"])

    def test_rejects_quarantine_reentry_and_parent_drift_before_writing(self):
        for case in ["gate", "known_bad", "calls", "context"]:
            with self.subTest(case=case):
                self.save("wording/rejected-known.json", [])
                wording = copy.deepcopy(self.wording)
                verdict = {
                    "status": "PASS",
                    "manual_passed": 18,
                    "manual_total": 20,
                    "eligible_rewrites": 1,
                }
                if case == "gate":
                    verdict["manual_passed"] = 17
                elif case == "known_bad":
                    self.save("wording/rejected-known.json", [{"id": "wording1"}])
                elif case == "calls":
                    wording["reference_calls"][0]["arguments"]["title"] = "Other"
                else:
                    wording["visible_input"]["history"] = [
                        {"role": "user", "content": "Extra"}
                    ]
                self.save("wording/verdict.json", verdict)
                self.save("wording/eligible-tasks.json", [wording])
                with self.assertRaises(ValueError):
                    self.run_assembly()
                self.assertFalse((self.root / "assembled").exists())


if __name__ == "__main__":
    unittest.main()
