"""Mock loader/observer integration; no foundation model or corpus is read."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from v13_train_paired import execute_training


class MockModel(torch.nn.Linear):
    def __init__(self):
        super().__init__(2, 2)

    def save_pretrained(self, path, safe_serialization):
        assert safe_serialization is True
        path.mkdir()
        (path / "adapter_model.safetensors").write_bytes(b"artificial-test-placeholder")


class PairedIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name) / "run"
        self.model = MockModel()
        self.config = {"loss_reduction": "token_mean"}
        self.plan = SimpleNamespace(total_groups=307)
        self.examples = [([1, 2, 3], 2)]

    def execute(self):
        return execute_training(
            self.config,
            self.plan,
            self.examples,
            "unused-model",
            self.output,
            {"scope": "mock CPU"},
        )

    def test_exact_reviewed_loader_observer_arguments_and_final_only_export(self):
        with (
            patch(
                "v13_cuda_readiness.load_foundation",
                return_value=(self.model, {"mock": True}),
            ) as loader,
            patch(
                "strict_training_observer.train_strict",
                return_value={"audit": {"valid": True, "applied": 307}},
            ) as observer,
        ):
            result = self.execute()
        loader.assert_called_once_with("unused-model", self.config)
        args, kwargs = observer.call_args
        self.assertEqual(args, (self.model, self.examples, self.plan))
        self.assertEqual(kwargs["loss_reduction"], "token_mean")
        self.assertEqual(kwargs["device"], "cuda:0")
        self.assertIs(kwargs["dtype"], torch.float16)
        self.assertEqual(kwargs["output"], self.output / "training")
        self.assertTrue(result["valid"])
        self.assertEqual(result["final_attempt"], 307)
        self.assertFalse(result["quality_claim"])
        self.assertTrue((self.output / "initial-adapter.json").exists())
        with self.assertRaises(FileExistsError):
            self.execute()

    def test_loader_or_training_failure_persists_terminal_without_export(self):
        for stage in ["loader", "observer"]:
            with self.subTest(stage=stage):
                self.output = self.output.parent / stage
                with (
                    patch(
                        "v13_cuda_readiness.load_foundation",
                        side_effect=ValueError("load failed")
                        if stage == "loader"
                        else None,
                        return_value=(self.model, {}),
                    ),
                    patch(
                        "strict_training_observer.train_strict",
                        side_effect=ValueError("step failed"),
                    ),
                    self.assertRaises(ValueError),
                ):
                    self.execute()
                terminal = json.loads((self.output / "terminal.json").read_text())
                self.assertFalse(terminal["valid"])
                self.assertIn("error", terminal)
                self.assertFalse((self.output / "final-adapter").exists())

    def test_incomplete_observer_never_exports(self):
        with (
            patch("v13_cuda_readiness.load_foundation", return_value=(self.model, {})),
            patch(
                "strict_training_observer.train_strict",
                return_value={"audit": {"valid": True, "applied": 306}},
            ),
            self.assertRaisesRegex(ValueError, "Incomplete"),
        ):
            self.execute()
        self.assertFalse((self.output / "final-adapter").exists())


if __name__ == "__main__":
    unittest.main()
