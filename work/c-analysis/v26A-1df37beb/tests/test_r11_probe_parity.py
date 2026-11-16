import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from r11_mlx_backward_probe import digest
from r11_probe_parity import compare


class ProbeParityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def fixture(self, name, values, **changes):
        directory = self.root / name
        directory.mkdir()
        values = np.asarray(values, dtype=np.float32)
        np.savez(directory / "gradients.npz", **{"layer.lora_b": values})
        report = {
            "status": "complete",
            "mode": "blanket" if name == "control" else "frozen-prefix",
            "gate_pass": True,
            "finite_gradients": True,
            "updates": 1,
            "update_audit": {"adapter_only_update": True},
            "loss": 1.0,
            "reference_loss": 1.0,
            "gradients_sha256": digest(directory / "gradients.npz"),
            "gradient_l2": math.sqrt(float(np.square(values.astype(float)).sum())),
            "layers": 16,
            "tokens": 32,
            "completion_tokens": 16,
            "whole_pair": False,
            "input": "synthetic runtime input",
            "source_sha256": "pinned probe source",
            "trainable_parameters": 2,
            "model": "models/pinned",
            "model_identity": {"manifest_sha256": "pinned model"},
            "seed": 2026,
            "lora_config": {"rank": 4},
            "runtime_versions": {"mlx": "pinned"},
            "input_token_sha256": "pinned input",
            **changes,
        }
        (directory / "run.json").write_text(json.dumps(report))
        return directory

    def test_small_roundoff_passes_but_large_gradient_change_fails(self):
        a = self.fixture("control", [1, 2])
        b = self.fixture("close", [1.00001, 2.00001])
        c = self.fixture("different", [1.1, 2])
        self.assertTrue(compare(a, b)["gate_pass"])
        self.assertFalse(compare(a, c)["gate_pass"])

    def test_token_source_and_gradient_shape_mismatch_are_rejected(self):
        a = self.fixture("control", [1, 2])
        for name, values, changes in [
            ("length", [1, 2], {"tokens": 128}),
            ("source", [1, 2], {"source_sha256": "changed"}),
            ("shape", [[1, 2]], {}),
            ("model", [1, 2], {"model_identity": {"manifest_sha256": "changed"}}),
            ("seed", [1, 2], {"seed": 7}),
            ("adapter", [1, 2], {"lora_config": {"rank": 8}}),
            ("runtime", [1, 2], {"runtime_versions": {"mlx": "changed"}}),
            ("tokens", [1, 2], {"input_token_sha256": "changed"}),
        ]:
            with self.assertRaisesRegex(ValueError, "differs"):
                compare(a, self.fixture(name, values, **changes))

    def test_missing_identity_cannot_pass_as_a_matched_pair(self):
        a = self.fixture("control", [1, 2], model_identity=None)
        b = self.fixture("treatment", [1, 2], model_identity=None)
        with self.assertRaisesRegex(ValueError, "pinned"):
            compare(a, b)

    def test_corrupt_nonfinite_zero_and_incomplete_gradients_fail_closed(self):
        a = self.fixture("control", [1, 2])
        for name, values, changes in [
            ("nan", [float("nan"), 1], {}),
            ("zero", [0, 0], {}),
            ("incomplete", [1, 2], {"status": "failed"}),
            ("norm", [1, 2], {"gradient_l2": 99}),
            ("loss", [1, 2], {"loss": 1.5}),
            ("fingerprint", [1, 2], {"gradients_sha256": "wrong"}),
        ]:
            with self.assertRaises(ValueError):
                compare(a, self.fixture(name, values, **changes))


if __name__ == "__main__":
    unittest.main()
