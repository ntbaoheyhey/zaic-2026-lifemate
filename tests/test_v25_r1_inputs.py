import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_training import sha
from v25_r1_inputs import attach
from v25_score_cards import verdict


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class RewardedLaunchInputsTests(unittest.TestCase):
    def fixture(self, root, cards_on):
        directory, gate, kp1 = root / "mix", root / "gate", root / "kp1.json"
        directory.mkdir()
        measured = {
            "panels": {
                "off": {"complete": True, "value": 50, "empty": 1},
                "on": {"complete": True, "value": 54 if cards_on else 51, "empty": 1},
            },
            "score_on": "Mac CPU",
            "cards_sha256": "cards-pin",
        }
        measured["gate"] = verdict(measured["panels"])
        write(kp1, measured)
        write(
            gate / "report.json",
            {
                "metric": "R_fixable_gate",
                "verdict": "pass",
                "training_authorized": True,
                "summary": {"fixable": 300},
                "weighted_rft_rows": 900,
            },
        )
        rows, ancestry = [], []
        for i in range(900):
            for kind in ("normal", "rewarded"):
                identity = f"rftmix:{kind}:{i:08d}:invented"
                rows.append(
                    {"id": identity, "parent_id": f"train_{i}", "dataset": "RFT_MIX"}
                )
                ancestry.append({"id": identity, "kind": kind})
        for name, values in (
            ("training.jsonl", rows),
            ("messages.jsonl", rows),
            ("ancestry.jsonl", ancestry),
        ):
            (directory / name).write_text(
                "".join(json.dumps(row) + "\n" for row in values)
            )
        write(directory / "rendered-5.json", [])
        report = {
            "status": "RFT_MIX_READY_FOR_LEAK_SCAN_AND_REVIEW",
            "training_authorized": False,
            "rows": 1800,
            "normal_rows": 900,
            "weighted_rft_rows": 900,
            "seed": 2026,
            "cards_sha256": "cards-pin" if cards_on else None,
            "card_dropout": 0.3 if cards_on else None,
            "template_sha256": "template-pin",
            "input_pins": {"gate": sha(gate / "report.json"), "kp1": sha(kp1)},
            "files_sha256": {p.name: sha(p) for p in directory.iterdir()},
        }
        write(directory / "report.json", report)
        plan = {
            "template_sha256": "template-pin",
            "tool_cards": {"path": "cards.json", "sha256": "cards-pin"},
            "config": {
                "pools": {"SYNTH": "data/normal.jsonl"},
                "pool_pins": {"SYNTH": "old"},
                "arm": {"seed": 2026, "final_all_data": True, "datasets": {"SYNTH": 2}},
            },
        }
        files = {"data/normal.jsonl": b"normal", "runtime.py": b"unchanged"}
        return plan, files, directory, gate, kp1

    def test_actual_card_decision_selects_prompt_policy_and_only_mixed_rows(self):
        for cards_on in (False, True):
            with (
                self.subTest(cards_on=cards_on),
                tempfile.TemporaryDirectory() as folder,
            ):
                args = self.fixture(Path(folder), cards_on)
                before = copy.deepcopy(args[:2])
                config, files, pools, cards = attach(*args)
                self.assertEqual(config["arm"]["datasets"], {"RFT_MIX": 1800})
                self.assertEqual(len(pools["RFT_MIX"]), 1800)
                self.assertEqual(config["tool_cards"], cards)
                self.assertEqual(bool(cards), cards_on)
                self.assertEqual(set(files), {"runtime.py", "data/rft-mix.jsonl"})
                self.assertEqual(
                    config["pool_pins"]["RFT_MIX"], sha(args[2] / "training.jsonl")
                )
                self.assertEqual(args[:2], before)

    def test_unmeasured_gate_changed_pack_and_mismatched_cards_cannot_stage(self):
        for failure in ("gate", "rows", "cards", "ratio", "missing-cards"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as folder:
                args = self.fixture(Path(folder), True)
                plan, _, directory, gate, _ = args
                if failure == "gate":
                    result = json.loads((gate / "report.json").read_text())
                    result["summary"]["fixable"] = 299
                    write(gate / "report.json", result)
                elif failure == "rows":
                    with (directory / "training.jsonl").open("a") as stream:
                        stream.write("{}\n")
                elif failure == "cards":
                    plan["tool_cards"]["sha256"] = "different-cards"
                elif failure == "missing-cards":
                    plan["tool_cards"] = None
                else:
                    result = json.loads((directory / "report.json").read_text())
                    result["normal_rows"] = 899
                    write(directory / "report.json", result)
                with self.assertRaises(ValueError):
                    attach(*args)


if __name__ == "__main__":
    unittest.main()
