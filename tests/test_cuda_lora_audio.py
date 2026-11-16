import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_lora_audio import (
    LoraCudaAudioSample,
    configure_fp16_dispatch,
    contained,
    verify_adapter,
)
from kaggle_preflight import preflight


class AdapterProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.adapter = self.root / "lora-epoch/checkpoint-000001"
        self.adapter.mkdir(parents=True)
        run = {
            "status": "complete",
            "progress": {
                "finished": True,
                "best_checkpoint": self.adapter.name,
                "best_loss": 0.2,
            },
            "provenance": {
                "config": {
                    "model": {"repo_id": "synthetic/model", "revision": "a" * 40}
                }
            },
        }
        self.run_path = self.root / "lora-epoch/run.json"
        self.run_path.write_text(json.dumps(run))
        (self.adapter / "adapter_config.json").write_text(
            json.dumps({"peft_type": "LORA", "task_type": "CAUSAL_LM", "r": 2})
        )
        (self.adapter / "progress.json").write_text("{}")
        header = {
            "base_model.model.layer.lora_A.weight": {
                "shape": [2, 3],
                "dtype": "F16",
                "data_offsets": [0, 12],
            },
            "base_model.model.layer.lora_B.weight": {
                "shape": [4, 2],
                "dtype": "F16",
                "data_offsets": [12, 28],
            },
        }
        encoded = json.dumps(header).encode()
        (self.adapter / "adapter_model.safetensors").write_bytes(
            struct.pack("<Q", len(encoded)) + encoded + b"\0" * 28
        )
        self.spec = {
            "path": "lora-epoch/checkpoint-000001",
            "checkpoint": self.adapter.name,
            "training_run_path": "lora-epoch/run.json",
            "training_run_sha256": self.digest(self.run_path),
            "base_model": "synthetic/model",
            "base_revision": "a" * 40,
            "files_sha256": {f.name: self.digest(f) for f in self.adapter.iterdir()},
        }

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_counts_actual_adapter_headers_without_loading_weights(self):
        path, audit = verify_adapter(self.root, self.spec)
        self.assertEqual(path, self.adapter.resolve())
        self.assertEqual(audit, {"adapter_parameters": 14, "adapter_layers": 1})

    def test_changed_checkpoint_bytes_are_rejected(self):
        with (self.adapter / "adapter_model.safetensors").open("ab") as handle:
            handle.write(b"changed")
        with self.assertRaisesRegex(ValueError, "Adapter bytes differ"):
            verify_adapter(self.root, self.spec)

    def test_original_run_hash_and_base_pin_are_both_required(self):
        with self.assertRaisesRegex(ValueError, "pinned base"):
            verify_adapter(self.root, {**self.spec, "base_revision": "b" * 40})
        with self.assertRaisesRegex(ValueError, "Training run differs"):
            verify_adapter(self.root, {**self.spec, "training_run_sha256": "0" * 64})

    def test_unfinished_or_unselected_checkpoints_are_rejected(self):
        run = json.loads(self.run_path.read_text())
        run["progress"]["finished"] = False
        self.run_path.write_text(json.dumps(run))
        self.spec["training_run_sha256"] = self.digest(self.run_path)
        with self.assertRaisesRegex(ValueError, "heldout-selected"):
            verify_adapter(self.root, self.spec)

    def test_path_traversal_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "escapes"):
            contained(self.root, "../another-run.json")


class PlainLinearDispatchTests(unittest.TestCase):
    def setUp(self):
        class Parameter:
            dtype = "float16"
            device = SimpleNamespace(type="cuda")

        class Linear:
            def __init__(self):
                self.weight = Parameter()

        self.torch = SimpleNamespace(
            nn=SimpleNamespace(Linear=Linear, Parameter=Parameter), float16="float16"
        )
        self.layers = {"projection": Linear()}
        self.model = SimpleNamespace(get_submodule=self.layers.__getitem__)
        self.registered = {}
        self.config = SimpleNamespace(
            target_modules={"projection"},
            fan_in_fan_out=False,
            _register_custom_module=self.registered.update,
        )
        self.standard_peft_linear = object()

    def configure(self):
        configure_fp16_dispatch(
            self.config, self.model, self.torch, self.standard_peft_linear, 1
        )

    def test_ordinary_fp16_targets_use_exact_standard_peft_layer(self):
        self.configure()
        self.assertEqual(
            self.registered, {self.torch.nn.Linear: self.standard_peft_linear}
        )

    def test_rejects_layer_and_tensor_subclasses(self):
        for key in ("layer", "weight"):
            with self.subTest(key=key):
                self.setUp()
                if key == "layer":

                    class QuantizedLinear(self.torch.nn.Linear):
                        pass

                    self.layers["projection"] = QuantizedLinear()
                else:

                    class QuantizedWeight(self.torch.nn.Parameter):
                        pass

                    self.layers["projection"].weight = QuantizedWeight()
                with self.assertRaises(ValueError):
                    self.configure()
                self.assertEqual(self.registered, {})

    def test_rejects_wrong_dtype_or_device(self):
        for field, value in (
            ("dtype", "float32"),
            ("device", SimpleNamespace(type="cpu")),
        ):
            with self.subTest(field=field):
                self.setUp()
                setattr(self.layers["projection"].weight, field, value)
                with self.assertRaises(ValueError):
                    self.configure()
                self.assertEqual(self.registered, {})

    def test_rejects_changed_target_inventory_or_fan_in_fan_out(self):
        for field, value in (
            ("target_modules", "projection"),
            ("target_modules", {"a", "b"}),
            ("fan_in_fan_out", True),
        ):
            with self.subTest(field=field, value=value):
                self.setUp()
                setattr(self.config, field, value)
                with self.assertRaises(ValueError):
                    self.configure()
                self.assertEqual(self.registered, {})


class AdapterStartupTests(unittest.TestCase):
    def test_worker_failure_records_stage_without_private_exception_text(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "startup.jsonl"

            def fail(instance, settings):
                instance._startup_event("load-peft")
                raise ValueError("private input and credential must not be logged")

            output = io.StringIO()
            with (
                patch("cuda_lora_audio.platform.system", return_value="Linux"),
                patch("cuda_lora_audio.Path.is_dir", return_value=True),
                patch.dict("os.environ", {"LIFEMATE_LORA_STARTUP": str(target)}),
                patch.object(LoraCudaAudioSample, "_initialize", fail),
                redirect_stdout(output),
                self.assertRaises(ValueError),
            ):
                LoraCudaAudioSample({})
            records = [json.loads(line) for line in target.read_text().splitlines()]
            self.assertEqual(records[-1]["stage"], "load-peft")
            self.assertEqual(records[-1]["error_type"], "ValueError")
            self.assertEqual(records[-1]["frames"][-1]["function"], "fail")
            for text in [target.read_text(), output.getvalue()]:
                self.assertNotIn("private input", text)
                self.assertNotIn(folder, text)

    def test_startup_guard_still_rejects_model_execution_on_mac(self):
        with (
            patch("cuda_lora_audio.platform.system", return_value="Darwin"),
            patch.object(LoraCudaAudioSample, "_initialize") as initialize,
            self.assertRaisesRegex(RuntimeError, "only on Kaggle"),
        ):
            LoraCudaAudioSample({})
        initialize.assert_not_called()


class AdditionalDatasetPreflightTests(unittest.TestCase):
    def test_extra_private_input_is_available_in_all_four_layouts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset, extra = root / "dataset", root / "adapter"
            dataset.mkdir()
            extra.mkdir()
            (dataset / "input.txt").write_text("control")
            (extra / "adapter-spec.json").write_text('{"synthetic": true}')
            source = """
import json, tarfile
from pathlib import Path
input_root = Path.cwd().parent / "input"
markers = list(input_root.rglob("adapter-spec.json"))
archives = list(input_root.rglob("extra.tar.gz"))
assert len(markers) + len(archives) == 1
if markers:
    spec = json.loads(markers[0].read_text())
else:
    with tarfile.open(archives[0]) as archive:
        spec = json.load(archive.extractfile("payload/adapter-spec.json"))
assert spec == {"synthetic": True}
prepared = {"config": {"synthetic": True}}
"""
            notebook = root / "notebook.ipynb"
            notebook.write_text(
                json.dumps(
                    {
                        "metadata": {
                            "kernelspec": {"name": "python3", "language": "python"}
                        },
                        "cells": [
                            {
                                "cell_type": "code",
                                "metadata": {"tags": ["lifemate-preflight"]},
                                "source": source.splitlines(keepends=True),
                            }
                        ],
                    }
                )
            )
            report = preflight(notebook, dataset, extra_datasets=[extra])
            self.assertEqual(len(report["layouts"]), 4)
            self.assertTrue(all(x["passed"] for x in report["layouts"]))
