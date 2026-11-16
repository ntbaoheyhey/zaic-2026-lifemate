import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class JobLauncherTests(unittest.TestCase):
    def test_cpu_worker_records_identity_exit_and_clears_active_job(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            state = root / "state.json"
            state.write_text(json.dumps({"phase": "P0", "running_jobs": []}))
            log = root / "worker.log"
            result = subprocess.run(
                [
                    sys.executable,
                    str(repo / "scripts/launch_job.py"),
                    "--state",
                    str(state),
                    "--id",
                    "synthetic-worker",
                    "--partition",
                    "dev-A",
                    "--purpose",
                    "unit-test",
                    "--log",
                    str(log),
                    "--output",
                    str(root / "result.json"),
                    "--",
                    sys.executable,
                    "-c",
                    "print('synthetic worker')",
                ],
                cwd=repo,
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            final = json.loads(state.read_text())
            self.assertEqual(final["running_jobs"], [])
            self.assertEqual(final["last_job"]["returncode"], 0)
            self.assertIn("synthetic-worker", final["reserved_runs"])
            self.assertEqual(log.read_text().strip(), "synthetic worker")
