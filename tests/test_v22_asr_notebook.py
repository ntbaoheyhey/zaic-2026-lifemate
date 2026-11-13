import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_asr_notebook import candidate_command, mounted_asr2


class NotebookTests(unittest.TestCase):
    def test_external_checkpoint_must_match_the_exact_retained_weights(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = root / "original" / "model.safetensors"
            expected.parent.mkdir()
            expected.write_bytes(b"retained-asr2")
            unrelated = root / "model.safetensors"
            unrelated.write_bytes(b"different-checkpoint")
            checksum = hashlib.sha256(expected.read_bytes()).hexdigest()
            with patch("v22_asr_notebook.ASR2_SHA256", checksum):
                self.assertEqual(mounted_asr2(root), expected)
                duplicate = root / "v22-asr2-301ea95a.safetensors"
                duplicate.write_bytes(expected.read_bytes())
                with self.assertRaisesRegex(ValueError, "one exact"):
                    mounted_asr2(root)
                duplicate.unlink()
                expected.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "one exact"):
                    mounted_asr2(root)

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
