import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_collect import LIGHT_PATTERN
from v22_jobs import digest
from v23_synth_hold import encoded
from v24_mining import inference_rows, main
from v24_mining_prepare import without_labels


class V24MiningTests(unittest.TestCase):
    def assets(self):
        rows = [
            {"id": f"syn-test-{i}", "context": {}, "history": [], "audio_text": "text"}
            for i in range(4)
        ]
        payloads = {
            "gold.jsonl": b"".join(encoded(row) for row in rows),
            "scoring.jsonl": encoded({"label": {"final_state": {"answer": 42}}}),
        }
        manifest = {
            "invented_fixtures_only": True,
            "ids": [r["id"] for r in rows],
            "files_sha256": {name: digest(value) for name, value in payloads.items()},
        }
        payloads["manifest.json"] = encoded(manifest)
        return {"synth-hold/" + name: value for name, value in payloads.items()}

    def test_only_visible_inputs_reach_both_gpu_shards(self):
        assets = self.assets()
        stripped, labels = without_labels(assets)
        self.assertEqual(labels, assets["synth-hold/scoring.jsonl"])
        self.assertNotIn("synth-hold/scoring.jsonl", stripped)
        self.assertIn("synth-hold/scoring.jsonl", assets)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, value in stripped.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(value)
            bundle = root / "synth-hold"
            left, _ = inference_rows(bundle, 0)
            right, _ = inference_rows(bundle, 1)
            self.assertEqual(len(left) + len(right), 4)
            self.assertFalse({r["id"] for r in left} & {r["id"] for r in right})
            (bundle / "scoring.jsonl").write_bytes(labels)
            with self.assertRaisesRegex(ValueError, "label-free"):
                inference_rows(bundle, 0)
            (bundle / "scoring.jsonl").unlink()
            (bundle / "gold.jsonl").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                inference_rows(bundle, 0)

    def test_sealed_notebook_entrypoint_accepts_plan_without_subcommand(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps({"training": False}))
            with (
                patch("sys.argv", ["worker.py", "--plan", str(path)]),
                patch("v24_mining.run") as run,
            ):
                main()
                run.assert_called_once_with({"training": False})

    def test_light_collection_includes_mining_but_never_tensors(self):
        for name in [
            "mining-p0.jsonl",
            "mining-p1.traces.jsonl",
            "mining-p0.run.json",
            "mining-p1.log",
        ]:
            self.assertIsNotNone(re.search(LIGHT_PATTERN, name))
        for name in ["adapter_model.safetensors", "optimizer.pt", "base/model.bin"]:
            self.assertIsNone(re.search(LIGHT_PATTERN, name))


if __name__ == "__main__":
    unittest.main()
