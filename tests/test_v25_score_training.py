import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_jobs import digest
from v22_training import fingerprint, sha
from v25_score_training import evaluation_payloads, kb_verdicts, score, score_group


class CardScoringTests(unittest.TestCase):
    def test_pilot_cannot_use_scores_from_another_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def write(path, value):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))

            config = {
                "arm_name": "R1",
                "arm": {"seed": 2026},
                "pool_pins": {},
                "evaluation_spec": {
                    "base_sha256": {},
                    "asr_sha256": {},
                    "evaluation_manifest_sha256": "fixture-panel",
                    "controller": {},
                },
                "synth_hold_manifest_sha256": "fixture-synth",
                "h20_ids": [],
            }
            plan = {
                "job": "v25d-fixture-pilot",
                "config": config,
                "pins": {},
                "tool_cards": None,
                "parent_checkpoint": "F4-c3000",
            }
            launch, collected = root / "launch", root / "collected"
            write(launch / "plan.local.json", plan)
            write(
                launch / "cpu-preflight.json",
                {"plan_sha256": sha(launch / "plan.local.json")},
            )
            provenance = {
                "job": plan["job"],
                "file_pins": {},
                "pool_pins": {},
                "base_pins": {},
                "arm": config["arm"],
                "tool_cards": None,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
            }
            checkpoint = collected / "fit/checkpoints/c00003720"
            write(collected / "fit/input-provenance.json", provenance)
            write(collected / "fit/latest.json", {"checkpoint": checkpoint.name})
            write(checkpoint / "input-provenance.json", provenance)
            write(
                checkpoint / "training.json",
                {"state": {"fingerprint": fingerprint(config["arm"], {})}},
            )
            write(
                checkpoint / "resume-receipt.json",
                {
                    "files_sha256": {
                        name: sha(checkpoint / name)
                        for name in ("training.json", "input-provenance.json")
                    }
                },
            )
            parent = root / "wrong-parent.json"
            write(parent, {"checkpoint": "F5-c1646"})
            with (
                patch("v25_score_training.local_panels") as panels,
                self.assertRaisesRegex(ValueError, "different parent checkpoint"),
            ):
                score(launch, root, collected, root / "score", parent)
            panels.assert_not_called()
            self.assertFalse((root / "score").exists())

    def test_kb_uses_only_the_authorized_collapse_alarm_and_final_gate(self):
        parent = {"complete": True, "value": 80.0, "empty": 5}
        panels = {"on": {"A152": {"complete": True, "value": 60.0, "empty": 99}}}
        result = kb_verdicts(panels, parent)
        self.assertFalse(result["segment1_alarm"])
        self.assertFalse(result["public_gate"])
        panels["on"]["A152"].update(value=59.99)
        self.assertTrue(kb_verdicts(panels, parent)["segment1_alarm"])
        panels["on"]["A152"].update(value=75.0, empty=15)
        self.assertTrue(kb_verdicts(panels, parent)["public_gate"])
        panels["on"]["A152"].update(empty=16)
        self.assertFalse(kb_verdicts(panels, parent)["public_gate"])
        self.assertEqual(kb_verdicts(panels)["status"], "BASELINE_PENDING")
        panels["on"]["A152"]["complete"] = False
        self.assertIsNone(kb_verdicts(panels, parent)["public_gate"])
        self.assertEqual(kb_verdicts({}, nonfinite=True)["status"], "STOP")

    def test_staging_rejects_changed_and_labelled_evaluation_inputs(self):
        raw = b'{"ids":["invented"]}'
        plan = {
            "files": {"synth-hold/manifest.json": base64.b64encode(raw).decode()},
            "pins": {"synth-hold/manifest.json": digest(raw)},
        }
        self.assertEqual(
            evaluation_payloads(plan, "."), {"synth-hold/manifest.json": raw}
        )
        for key in ("synth-hold/scoring.jsonl", "synth-hold/../outside"):
            polluted = copy.deepcopy(plan)
            polluted["files"][key] = base64.b64encode(b"{}").decode()
            polluted["pins"][key] = digest(b"{}")
            with self.assertRaisesRegex(ValueError, "label-free"):
                evaluation_payloads(polluted, ".")
        plan["pins"]["synth-hold/manifest.json"] = digest(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            evaluation_payloads(plan, ".")

    def test_real_replay_scoring_retains_timeouts_and_incomplete_variants(self):
        class Environment:
            def __init__(self, *args, **kwargs):
                pass

            def get_state(self):
                return {"value": 1}

            def get_state_hash(self):
                return "initial"

        class Runtime:
            ToolEnv = Environment

            @staticmethod
            def state_hash(state):
                return "initial"

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ids = ["fixture-1", "fixture-2"]
            labels = [
                {"id": sid, "label": {"tool_calls": [], "final_state": {}}}
                for sid in ids
            ]
            scoring = root / "labels.jsonl"
            scoring.write_text("".join(json.dumps(r) + "\n" for r in labels))
            predictions = root / "predictions"
            (predictions / "on").mkdir(parents=True)
            (predictions / "on/SYNTH_HOLD.jsonl").write_text(
                "".join(
                    json.dumps({"id": sid, "tool_calls": [], "state_hash": "initial"})
                    + "\n"
                    for sid in ids
                )
            )
            traces = [
                {
                    "id": sid,
                    "timed_out": False,
                    "execution_error": False,
                    "elapsed_seconds": duration,
                    "trace": [],
                }
                for sid, duration in zip(ids, (31, 51), strict=True)
            ]
            (predictions / "on/SYNTH_HOLD.traces.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in traces)
            )
            output = root / "result.json"
            with (
                patch("v25_score_training.panel_rows", return_value=(root, labels, {})),
                patch("v25_score_training.load_runtime", return_value=Runtime),
                patch("v25_score_training.tools_from_catalog", return_value={}),
            ):
                score_group({}, scoring, predictions, "synth", output)
            result = json.loads(output.read_text())
            on = result["on"]["SYNTH_HOLD"]
            self.assertEqual(on["value"], 50)
            self.assertEqual(on["timeouts"], 1)
            self.assertEqual(on["over_30_seconds"], 2)
            self.assertEqual(on["at_30"]["value"], 0)
            self.assertEqual(on["empty"], 2)
            self.assertFalse(result["off"]["SYNTH_HOLD"]["complete"])
            self.assertNotIn("value", result["off"]["SYNTH_HOLD"])


if __name__ == "__main__":
    unittest.main()
