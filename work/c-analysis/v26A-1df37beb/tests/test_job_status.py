import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("job_status", scripts / "job_status.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class JobStatusTests(unittest.TestCase):
    def test_torn_final_line_is_read_only_and_middle_corruption_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "progress.jsonl"
            raw = b'{"id":"a"}\n{"id":'
            p.write_bytes(raw)
            self.assertEqual(module.complete_rows(p), [{"id": "a"}])
            self.assertEqual(p.read_bytes(), raw)
            p.write_bytes(b'broken\n{"id":"a"}\n')
            with self.assertRaises(ValueError):
                module.complete_rows(p)

    def test_only_complete_pairs_count_toward_progress(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(module, "active", return_value=True),
        ):
            out = Path(folder) / "run.jsonl"
            out.write_text('{"id":"a"}\n{"id":"b"}\n')
            out.with_suffix(".traces.jsonl").write_text(
                json.dumps({"id": "a", "elapsed_seconds": 10, "timed_out": False})
                + "\n"
            )
            out.with_suffix(".run.json").write_text(json.dumps({"samples": 3}))
            result = module.progress(
                {"id": "test", "pid": 1, "worker_pid": 2, "output": str(out)}
            )
            self.assertEqual(result["completed"], 1)
            self.assertEqual(result["eta_seconds"], 20)
