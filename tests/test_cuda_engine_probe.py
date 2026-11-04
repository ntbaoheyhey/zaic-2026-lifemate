import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cuda_engine_probe import bounded, probe


class EngineProbeTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "Process group watchdog requires POSIX")
    def test_timeout_kills_child_rank_as_well_as_launcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            late = folder / "child-survived"
            child = (
                "import time; from pathlib import Path; time.sleep(0.8); "
                f"Path({str(late)!r}).write_text('alive')"
            )
            parent = (
                "import subprocess,sys,time; "
                f"subprocess.Popen([sys.executable,'-c',{child!r}]); "
                "time.sleep(10)"
            )
            with self.assertRaises(subprocess.TimeoutExpired):
                bounded([sys.executable, "-c", parent], folder / "log", 0.2)
            time.sleep(0.9)
            self.assertFalse(late.exists(), "A timed-out engine rank survived")

    def test_model_probe_is_rejected_before_install_outside_kaggle(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "config.json"
            config.write_text(json.dumps({"id": "probe"}))
            with (
                patch("cuda_engine_probe.Path.is_dir", return_value=False),
                patch("cuda_engine_probe.bounded") as command,
                self.assertRaisesRegex(RuntimeError, "only on Kaggle"),
            ):
                probe(config, temporary)
            command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
