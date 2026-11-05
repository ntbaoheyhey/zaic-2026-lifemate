import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from score_v13_checkpoint_pair import verify_complete_pair
from v13_teacher import digest


class CheckpointScoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "research-manifest.json").write_text("{}")
        self.ids = [f"s{i}" for i in range(250)]
        self.cfg = {
            "panels": {"train100": self.ids[:100], "heldout150": self.ids[100:]},
            "runtime": {"timeout": 30},
            "adapter_sha256": {"200": {}, "307": {}},
        }
        for arm in ("200", "307"):
            self.write(
                f"checkpoint-{arm}.run.json",
                {
                    "ticket": "T-007",
                    "arm": arm,
                    "status": "complete",
                    "samples": 250,
                    "input_manifest_sha256": digest(
                        self.root / "research-manifest.json"
                    ),
                    "config": self.cfg["runtime"],
                    "runtime": {
                        "gpu": ["Tesla T4", "Tesla T4"],
                        "dtype": "torch.float16",
                        "versions": {"torch": "pinned"},
                    },
                },
            )
            self.write(
                f"merge-{arm}.json",
                {
                    "arm": arm,
                    "status": "export-complete",
                    "adapter_sha256": {},
                    "llm_parameters": 4539265536,
                    "total_parameters": 5321691648,
                    "historical200_exact": arm == "200",
                },
            )
            for suffix in (".jsonl", ".traces.jsonl"):
                (self.root / f"checkpoint-{arm}{suffix}").write_text(
                    "".join(
                        json.dumps(
                            {
                                "id": sid,
                                "watchdog_seconds": 30,
                                "watchdog_kind": "spawn-process-sigkill",
                            }
                        )
                        + "\n"
                        for sid in self.ids
                    )
                )

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value))

    def verify(self):
        with (
            patch("score_v13_checkpoint_pair.verify_files"),
            patch("score_v13_checkpoint_pair.verify_input", return_value=self.cfg),
        ):
            return verify_complete_pair(self.root, self.root)

    def test_complete_pair_passes_and_runtime_drift_fails(self):
        self.assertEqual(set(self.verify()[1]), {"200", "307"})
        p = self.root / "checkpoint-307.run.json"
        run = json.loads(p.read_text())
        run["runtime"]["versions"]["torch"] = "different"
        self.write(p.name, run)
        with self.assertRaises(ValueError):
            self.verify()

    def test_partial_arm_and_missing_prediction_fail_closed(self):
        p = self.root / "checkpoint-307.run.json"
        run = json.loads(p.read_text())
        run["status"] = "running"
        self.write(p.name, run)
        with self.assertRaises(ValueError):
            self.verify()
        run["status"] = "complete"
        self.write(p.name, run)
        p = self.root / "checkpoint-307.jsonl"
        p.write_text("\n".join(p.read_text().splitlines()[:-1]) + "\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_nonmatching_control_export_fails(self):
        p = self.root / "merge-200.json"
        merged = json.loads(p.read_text())
        merged["historical200_exact"] = False
        self.write(p.name, merged)
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == "__main__":
    unittest.main()
