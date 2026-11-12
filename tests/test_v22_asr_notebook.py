import unittest
from pathlib import Path

from v22_asr_notebook import candidate_command


class NotebookTests(unittest.TestCase):
    def test_process_gpu_isolation_and_immutable_qwen_source(self):
        root = Path("bundle")
        pins = {"vinai/PhoWhisper-large": {"revision": "pinned"}}
        command0, env0 = candidate_command(root, "W-PL", pins, 0, Path("out"), 100)
        command1, env1 = candidate_command(root, "Q-X", pins, 1, Path("out"), 100)
        self.assertEqual(env0["CUDA_VISIBLE_DEVICES"], "0")
        self.assertEqual(env1["CUDA_VISIBLE_DEVICES"], "1")
        self.assertIn("pinned", command0)
        self.assertIn(str(root / "asr2"), command1)
        self.assertNotIn("--crossfit-base-only", command1)


if __name__ == "__main__":
    unittest.main()
