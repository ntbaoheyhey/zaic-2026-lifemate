import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from lifemate.numerics import cuda_dtype


class CudaDtypeTests(unittest.TestCase):
    def test_t4_emulation_does_not_select_bfloat16(self):
        torch = SimpleNamespace(
            bfloat16="bf16",
            float16="fp16",
            cuda=SimpleNamespace(
                get_device_capability=Mock(return_value=(7, 5)),
                is_bf16_supported=Mock(return_value=True),
            ),
        )
        self.assertEqual(cuda_dtype(torch), "fp16")
        torch.cuda.is_bf16_supported.assert_not_called()
        torch.cuda.get_device_capability.return_value = (8, 0)
        self.assertEqual(cuda_dtype(torch), "bf16")

    def test_explicit_fp16_stays_fixed_on_ampere_and_unsupported_bf16_fails(self):
        torch = SimpleNamespace(
            bfloat16="bf16",
            float16="fp16",
            cuda=SimpleNamespace(get_device_capability=Mock(return_value=(8, 0))),
        )
        self.assertEqual(cuda_dtype(torch, precision="float16"), "fp16")
        self.assertEqual(cuda_dtype(torch, precision="bfloat16"), "bf16")
        torch.cuda.get_device_capability.return_value = (7, 5)
        with self.assertRaisesRegex(ValueError, "native CUDA"):
            cuda_dtype(torch, precision="bfloat16")
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            cuda_dtype(torch, precision="float32")

    def test_llm_and_asr_load_with_requested_fp16_on_ampere(self):
        from lifemate.asr import TransformersASR
        from lifemate.backends import TransformersBackend

        torch = SimpleNamespace(
            manual_seed=Mock(),
            bfloat16="bf16",
            float16="fp16",
            cuda=SimpleNamespace(
                get_device_capability=Mock(return_value=(8, 0)),
                is_available=Mock(return_value=True),
            ),
        )
        model = Mock()
        transformers = SimpleNamespace(
            AutoConfig=Mock(),
            AutoModelForCausalLM=Mock(),
            AutoModelForMultimodalLM=model,
            AutoTokenizer=Mock(),
            AutoProcessor=Mock(),
        )
        transformers.AutoConfig.from_pretrained.return_value.model_type = "qwen3_5"
        with (
            patch.dict("sys.modules", torch=torch, transformers=transformers),
            patch("lifemate.cuda_attention.configure_attention", return_value={}),
        ):
            TransformersBackend("synthetic-llm", precision="float16")
            TransformersASR("synthetic-asr", precision="float16")
        llm, asr = model.from_pretrained.call_args_list
        self.assertEqual(llm.kwargs["torch_dtype"], "fp16")
        self.assertEqual(asr.kwargs["dtype"], "fp16")
        self.assertTrue(llm.kwargs["local_files_only"])
        self.assertTrue(asr.kwargs["local_files_only"])
