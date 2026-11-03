import unittest
from types import SimpleNamespace
from unittest.mock import Mock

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
