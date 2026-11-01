import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("detach_job", scripts / "detach_job.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from launch_job import process_identity


class DetachTests(unittest.TestCase):
    def test_handshake_survives_parent_launcher_return(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            state = root / "state.json"
            state.write_text(json.dumps({"phase": "P0", "running_jobs": []}))
            command = [
                sys.executable,
                str(scripts / "launch_job.py"),
                "--state",
                str(state),
                "--id",
                "detached-test",
                "--partition",
                "dev-A",
                "--purpose",
                "unit-test",
                "--log",
                str(root / "worker.log"),
                "--output",
                str(root / "output"),
                "--",
                sys.executable,
                "-c",
                "import time; time.sleep(0.3); print('finished')",
            ]
            result = module.detach(
                command, root / "supervisor.log", state, "detached-test"
            )
            self.assertEqual(result["id"], "detached-test")
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                current = json.loads(state.read_text())
                if current.get("last_job", {}).get("id") == "detached-test":
                    break
                time.sleep(0.05)
            self.assertEqual(current["last_job"]["returncode"], 0)
            self.assertEqual(current["running_jobs"], [])
            self.assertEqual((root / "worker.log").read_text().strip(), "finished")

    def test_an_existing_live_job_prevents_detach(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            path.write_text(
                json.dumps(
                    {
                        "running_jobs": [
                            {
                                "pid": os.getpid(),
                                "identity": process_identity(os.getpid()),
                            }
                        ]
                    }
                )
            )
            with self.assertRaises(RuntimeError):
                module.detach(
                    [sys.executable, "-c", "raise Exception('must not run')"],
                    Path(folder) / "log",
                    path,
                    "blocked",
                )
