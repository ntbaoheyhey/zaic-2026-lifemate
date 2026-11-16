"""Finite artificial configured objects, without Torch or a model import."""

import functools
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_fullmodel_selectors as selectors
import v13_provenance_probe as p


class SelectorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.modules = {}
        self.runtime = {"modules": [], "mappings": []}
        self.local = {}
        self.classes = {}
        self.counter = 0
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        declarations = selectors.declarations()
        simple = {"recurrent", "conv_update", "attention", "mask"}
        for key, (module, name, owner) in declarations.items():
            namespace = self.module(module, owner)
            if key in simple:
                self.define(module, f"def {name}(*args, **kwargs):\n    return None\n")
            else:
                self.define(module, f"class {name}:\n    pass\n")
                self.classes[key] = vars(namespace)[name]

        self.module("fla.backends", "fla-core")
        self.define(
            "fla.backends",
            """class BackendRegistry:
    operation_name = 'gated_delta_rule'
    def dispatch(self, default_function):
        @functools.wraps(default_function)
        def wrapper(*args, **kwargs):
            assert self.operation_name == 'gated_delta_rule'
            return default_function(*args, **kwargs)
        return wrapper
_DISPATCH_DISABLED = False
_operation_registries = {}
""",
        )
        self.module("torch._dynamo.eval_frame", "torch")
        self.define(
            "torch._dynamo.eval_frame",
            """class DisableContext:
    callback = None
    wrapping = True
    msg = None
    def __call__(self, fn):
        @functools.wraps(fn)
        def _fn(*args, **kwargs):
            assert self.wrapping
            return fn(*args, **kwargs)
        _fn._torchdynamo_orig_callable = fn
        _fn._torchdynamo_wrapper_id = id(_fn)
        _fn._torchdynamo_disable = True
        _fn._torchdynamo_disable_recursive = True
        return _fn
""",
        )
        self.module(selectors.CHUNK, "fla-core")
        self.define(
            selectors.CHUNK,
            "def chunk_gated_delta_rule(*args, **kwargs):\n    return None\n",
        )
        chunk_module = self.modules[selectors.CHUNK]
        registry = self.modules["fla.backends"].BackendRegistry()
        self.modules["fla.backends"]._operation_registries["gated_delta_rule"] = (
            registry
        )
        chunk = registry.dispatch(chunk_module.chunk_gated_delta_rule)
        chunk = self.modules["torch._dynamo.eval_frame"].DisableContext()(chunk)
        chunk_module.chunk_gated_delta_rule = chunk
        qwen = self.modules[selectors.QWEN]
        qwen.chunk_gated_delta_rule = chunk
        qwen.fused_recurrent_gated_delta_rule = self.modules[
            selectors.RECURRENT
        ].fused_recurrent_gated_delta_rule

        self.module("torch.optim.optimizer", "torch")
        self.define(
            "torch.optim.optimizer",
            "def _use_grad_for_differentiable(fn):\n    @functools.wraps(fn)\n    def _use_grad(*args, **kwargs):\n        return fn(*args, **kwargs)\n    return _use_grad\n",
        )
        self.module("torch.optim.adam", "torch")
        self.define(
            "torch.optim.adam",
            "class Adam:\n    def step(self):\n        return None\n",
        )
        adam = self.modules["torch.optim.adam"].Adam
        adam.step = self.modules["torch.optim.optimizer"]._use_grad_for_differentiable(
            adam.step
        )
        self.classes["adamw"].step = adam.step

        self.module("torch._compile", "torch")
        self.define(
            "torch._compile",
            "def _disable_dynamo(fn):\n    @functools.wraps(fn)\n    def inner(*args, **kwargs):\n        return fn(*args, **kwargs)\n    return inner\n",
        )
        self.module("torch.utils.checkpoint", "torch")
        self.define(
            "torch.utils.checkpoint",
            "def checkpoint(*args, **kwargs):\n    return None\n",
        )
        checkpoint_module = self.modules["torch.utils.checkpoint"]
        checkpoint_module.checkpoint = self.modules["torch._compile"]._disable_dynamo(
            checkpoint_module.checkpoint
        )
        self.checkpoint = checkpoint_module.checkpoint
        torch = self.module("torch", "torch")
        torch.optim = types.SimpleNamespace(AdamW=self.classes["adamw"])
        torch.amp = types.SimpleNamespace(GradScaler=self.classes["scaler"])
        torch.autocast = self.classes["autocast"]

        self.model = self.classes["peft"]()
        self.model.base_model = self.classes["tuner"]()
        self.base = self.classes["model"]()
        self.model.base_model.model = self.base
        self.base.config = types.SimpleNamespace(
            text_config=types.SimpleNamespace(
                layer_types=[
                    "full_attention" if index % 4 == 3 else "linear_attention"
                    for index in range(32)
                ]
            )
        )
        self.tokenizer = self.classes["tokenizer"]()
        self.config = {"selected_modules": [f"adapter.{index}" for index in range(124)]}
        self.named = {}
        for name in self.config["selected_modules"]:
            layer = self.classes["adapter"]()
            layer.base_layer = self.classes["quantized"]()
            self.named[name] = layer
        for index in range(32):
            path = f"model.language_model.layers.{index}"
            self.named[path] = types.SimpleNamespace(
                _gradient_checkpointing_func=functools.partial(
                    self.checkpoint, use_reentrant=False
                )
            )
            if index % 4 == 3:
                continue
            block = self.classes["block"]()
            block.conv1d = self.classes["convolution"]()
            block.norm = self.classes["norm"]()
            block.causal_conv1d_fn = None
            block.causal_conv1d_update = qwen.torch_causal_conv1d_update
            block.chunk_gated_delta_rule = chunk
            block.recurrent_gated_delta_rule = qwen.fused_recurrent_gated_delta_rule
            self.named[path + ".linear_attn"] = block
        self.base.named_modules = lambda: self.named.items()
        masks = self.modules["transformers.masking_utils"]
        masks.ALL_MASK_ATTENTION_FUNCTIONS = {
            "sdpa": masks.sdpa_mask,
            selectors.ATTENTION_KEY: masks.sdpa_mask,
        }
        attention = self.module("transformers.modeling_utils", "transformers")
        attention.ALL_ATTENTION_FUNCTIONS = {
            selectors.ATTENTION_KEY: self.modules[
                "p2_training_runtime"
            ].efficient_attention
        }

        native = self.classes["native_wrapper"]()
        native_path = self.root / "libbitsandbytes_cuda130.so"
        native_path.write_bytes(b"artificial native bytes")
        native._lib = types.SimpleNamespace(_name=str(native_path))
        native.compiled_with_cuda = True
        self.modules["bitsandbytes.cextension"].lib = native
        self.runtime["mappings"] = [
            {
                "resolved_path": str(native_path),
                "accepted": True,
                "binding": self.binding("bitsandbytes"),
            }
        ]
        for name, functions in (
            ("multi_epoch_cuda", ("_publish", "_restore")),
            ("v13_continuation_diagnostic", ("run_diagnostic",)),
            ("v13_cuda_readiness", ("load_foundation",)),
        ):
            self.module(name, "inner")
            for function in functions:
                self.define(
                    name, f"def {function}(*args, **kwargs):\n    return None\n"
                )
        for name, value in self.local.items():
            value["sha256"] = p.fingerprint(value["path"])["sha256"]

    @staticmethod
    def binding(owner):
        return {"valid": True, "owners": [{"distribution": owner, "valid": True}]}

    def module(self, name, owner):
        if name in self.modules:
            return self.modules[name]
        path = self.root / (name.replace(".", "/") + ".py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# artificial source fixture\n")
        module = types.ModuleType(name)
        module.__file__ = str(path)
        module.functools = functools
        self.modules[name] = module
        if owner == "inner":
            self.local[name] = {"path": str(path), "sha256": "pending"}
        else:
            self.runtime["modules"].append(
                {
                    "name": name,
                    "path": str(path),
                    "accepted": True,
                    "binding": self.binding(owner),
                }
            )
        return module

    def define(self, module, source):
        namespace = self.modules[module]
        path = Path(namespace.__file__)
        with path.open("a") as stream:
            stream.write(source)
        exec(compile(source, str(path), "exec"), vars(namespace))  # noqa: S102 - fixed artificial definitions

    def observe(self):
        self.counter += 1
        path = self.root / f"selectors-{self.counter}.json"
        result = selectors.observe(
            self.model,
            self.tokenizer,
            self.config,
            self.runtime,
            self.local,
            path,
            modules=self.modules,
        )
        self.assertEqual(json.loads(path.read_text()), result)
        return result

    def test_all_finite_artificial_selectors_bind(self):
        result = self.observe()
        self.assertTrue(
            result["accepted"],
            [row for row in result["selectors"] if not row["accepted"]]
            + result["errors"],
        )
        self.assertEqual(len(result["linear_block_paths"]), 24)
        self.assertEqual(len(result["checkpoint_paths"]), 32)
        self.assertEqual(len(result["selectors"]), 467)
        chunk = next(row for row in result["selectors"] if row["name"] == "qwen.chunk")
        self.assertEqual(len(chunk["raw_chain"]), 3)
        self.assertEqual(
            [row["owner"] for row in chunk["code_bindings"]],
            ["torch", "fla-core", "fla-core"],
        )

    def test_wrong_class_owner_refuses_with_raw_chain(self):
        self.runtime["modules"][0]["binding"] = self.binding("wrong-owner")
        result = self.observe()
        self.assertFalse(result["accepted"])
        row = result["selectors"][0]
        self.assertFalse(row["accepted"])
        self.assertTrue(row["raw_chain"])

    def test_full_checkpoint_inventory_includes_vision_and_parents(self):
        extra_paths = {"model.language_model", "model.visual"}
        extra_paths.update(f"model.visual.blocks.{index}" for index in range(24))
        for path in extra_paths:
            self.named[path] = types.SimpleNamespace(
                _gradient_checkpointing_func=functools.partial(
                    self.checkpoint, use_reentrant=False
                )
            )
        result = self.observe()
        self.assertTrue(result["accepted"], result["errors"])
        expected = extra_paths | {
            f"model.language_model.layers.{index}" for index in range(32)
        }
        self.assertEqual(set(result["checkpoint_paths"]), expected)
        self.assertEqual(len(result["checkpoint_paths"]), 58)
        self.assertEqual(len(result["selectors"]), 493)

    def test_replaced_selected_layer_refuses(self):
        self.named["adapter.0"] = types.SimpleNamespace(
            base_layer=self.classes["quantized"]()
        )
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertFalse(
            next(
                row
                for row in result["selectors"]
                if row["name"] == "adapter.0.adapter_class"
            )["accepted"]
        )

    def test_missing_selected_layer_retains_later_observations(self):
        del self.named["adapter.0"]
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["selectors"]), 467)

    def test_optional_function_retains_non_none_raw_failure(self):
        self.named[
            "model.language_model.layers.0.linear_attn"
        ].causal_conv1d_fn = self.checkpoint
        result = self.observe()
        row = next(
            row
            for row in result["selectors"]
            if row["name"].endswith("layers.0.linear_attn.causal_conv1d_fn")
        )
        self.assertFalse(row["accepted"])
        self.assertTrue(row["value"])

    def test_wrapper_code_owner_refuses(self):
        row = next(
            row
            for row in self.runtime["modules"]
            if row["name"] == "torch._dynamo.eval_frame"
        )
        row["binding"] = self.binding("fla-core")
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertFalse(
            next(row for row in result["selectors"] if row["name"] == "qwen.chunk")[
                "accepted"
            ]
        )

    def test_wrong_partial_options_refuse(self):
        self.named[
            "model.language_model.layers.0"
        ]._gradient_checkpointing_func = functools.partial(
            self.checkpoint, use_reentrant=True
        )
        self.assertFalse(self.observe()["accepted"])

    def test_unknown_partial_arguments_keep_json_evidence(self):
        self.named[
            "model.language_model.layers.0"
        ]._gradient_checkpointing_func = functools.partial(
            self.checkpoint, object(), extra=object()
        )
        self.assertFalse(self.observe()["accepted"])

    def test_native_handle_requires_actual_accepted_mapping(self):
        self.runtime["mappings"][0]["accepted"] = False
        result = self.observe()
        self.assertFalse(result["accepted"])
        row = next(
            row
            for row in result["selectors"]
            if row["name"] == "bitsandbytes.native_mapping"
        )
        self.assertTrue(row["mappings"])

    def test_inner_source_mutation_refuses(self):
        path = Path(self.local["p2_training_runtime"]["path"])
        path.write_text(path.read_text() + "# changed\n")
        self.assertFalse(self.observe()["accepted"])

    def test_wrapper_cycle_retains_raw_failure(self):
        chunk = self.modules[selectors.CHUNK].chunk_gated_delta_rule
        chunk.__wrapped__ = chunk
        result = self.observe()
        row = next(row for row in result["selectors"] if row["name"] == "qwen.chunk")
        self.assertFalse(row["accepted"])
        self.assertTrue(row["raw_chain"][-1]["cycle"])

    def test_other_backend_mode_requires_its_source_chain(self):
        self.modules["fla.backends"]._DISPATCH_DISABLED = True
        os.environ["FLA_DISABLE_BACKEND_DISPATCH"] = "1"
        result = self.observe()
        self.assertFalse(result["accepted"])
        chunk = self.modules[selectors.CHUNK].chunk_gated_delta_rule
        original = chunk.__wrapped__.__wrapped__
        replacement = self.modules["torch._dynamo.eval_frame"].DisableContext()(
            original
        )
        self.modules[selectors.CHUNK].chunk_gated_delta_rule = replacement
        self.modules[selectors.QWEN].chunk_gated_delta_rule = replacement
        for name, block in self.named.items():
            if name.endswith(".linear_attn"):
                block.chunk_gated_delta_rule = replacement
        self.assertTrue(self.observe()["accepted"])

    def test_environment_policy_mismatch_refuses(self):
        os.environ["FLA_DISABLE_BACKEND_DISPATCH"] = "1"
        self.assertFalse(self.observe()["accepted"])

    def test_changed_dispatch_registry_retains_closure_evidence(self):
        self.modules["fla.backends"]._operation_registries["gated_delta_rule"] = (
            object()
        )
        result = self.observe()
        row = next(row for row in result["selectors"] if row["name"] == "qwen.chunk")
        self.assertFalse(row["accepted"])
        self.assertFalse(row["closure_bindings"][-1]["registered_context_matches"])

    def test_changed_wrapped_target_retains_closure_evidence(self):
        chunk = self.modules[selectors.CHUNK].chunk_gated_delta_rule
        chunk.__wrapped__ = chunk.__wrapped__.__wrapped__
        self.assertFalse(self.observe()["accepted"])


if __name__ == "__main__":
    unittest.main()
