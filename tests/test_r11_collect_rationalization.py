import json
import os
import tempfile
import unittest
from pathlib import Path

from r11_collect_rationalization import collect
from r11_rationalize import digest, summarize


class CollectRationalizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.temp.name)
        self.ids = [f"train_{i}" for i in range(64)]
        self.plan = Path("plan.json")
        self.plan.write_text(json.dumps({"ids": self.ids}))
        self.parts = [Path(f"part{i}") for i in range(4)]
        for part_index, part in enumerate(self.parts):
            part.mkdir()
            ids = self.ids[part_index * 16 : (part_index + 1) * 16]
            records = [
                {
                    "id": sid,
                    "trial": trial,
                    "prediction": {"tool_calls": [], "state_hash": "verified"},
                    "metrics": {
                        "score_with_recorded_timeouts": int(
                            trial > 0 or int(sid[6:]) % 2 == 0
                        ),
                        "hash_valid": True,
                        "schema_rejections": 0,
                    },
                }
                for sid in ids
                for trial in range(5)
            ]
            kept = [
                {
                    "id": f"{sid}:r3:1",
                    "source_id": sid,
                    "item": {"context": {}, "history": [], "request": "hello"},
                    "steps": [],
                    "replay_hash": "verified",
                }
                for sid in ids
            ]
            for name, rows in [
                ("rollouts.jsonl", records),
                ("stripped-trajectories.jsonl", kept),
            ]:
                (part / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
            report = {
                **summarize(records, ids),
                "kept_unique_trajectories": len(kept),
                "files_sha256": {
                    str(part / n): digest(part / n)
                    for n in ("rollouts.jsonl", "stripped-trajectories.jsonl")
                },
            }
            (part / "report.json").write_text(json.dumps(report))
            run = {
                "part": part_index,
                "status": "complete",
                "plan_sha256": digest(self.plan),
                "ids": ids,
                "model": "same",
                "model_identity": {
                    "manifest_sha256": "same",
                    "files_sha256": {"weights": "same"},
                },
                "fewshot": {"sha": "same"},
                "source_sha256": {"agent": "same"},
                "timeout": 60,
            }
            (part / "run.json").write_text(json.dumps(run))

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def test_gate_counts_only_new_successes_across_all64_sources(self):
        result = collect(self.plan, list(reversed(self.parts)), Path("out"))
        self.assertEqual(result["new_correct_rollouts"], 128)
        self.assertEqual(result["new_correct_rollout_fraction"], 0.5)
        self.assertEqual(result["kept_unique_trajectories"], 64)
        self.assertTrue(result["expand_gate_met"])

    def test_partial_or_duplicate_parts_cannot_pass_gate(self):
        for parts in [self.parts[:3], [self.parts[0]] * 4]:
            with self.assertRaises(ValueError):
                collect(self.plan, parts, Path("out"))
            self.assertFalse(Path("out").exists())

    def test_changed_rollouts_are_rejected(self):
        with (self.parts[0] / "rollouts.jsonl").open("a") as handle:
            handle.write("{}\n")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            collect(self.plan, self.parts, Path("out"))

    def test_different_runtime_identity_is_rejected(self):
        path = self.parts[2] / "run.json"
        run = json.loads(path.read_text())
        run["source_sha256"]["agent"] = "other"
        path.write_text(json.dumps(run))
        with self.assertRaisesRegex(ValueError, "differs across"):
            collect(self.plan, self.parts, Path("out"))

    def test_same_model_path_with_changed_weights_is_rejected(self):
        path = self.parts[2] / "run.json"
        run = json.loads(path.read_text())
        run["model_identity"]["files_sha256"]["weights"] = "other"
        path.write_text(json.dumps(run))
        with self.assertRaisesRegex(ValueError, "differs across"):
            collect(self.plan, self.parts, Path("out"))

    def test_oracle_field_cannot_enter_training_even_with_matching_fingerprint(self):
        part = self.parts[1]
        path = part / "stripped-trajectories.jsonl"
        rows = [json.loads(s) for s in path.read_text().splitlines()]
        rows[0]["item"]["oracle"] = "hint"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        report = json.loads((part / "report.json").read_text())
        report["files_sha256"][str(path)] = digest(path)
        (part / "report.json").write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "unstripped"):
            collect(self.plan, self.parts, Path("out"))


if __name__ == "__main__":
    unittest.main()
