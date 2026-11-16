import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fla_conv_runtime import conv_adapters, pinned_runtime


class ConvAdapterTests(unittest.TestCase):
    def test_prefill_layout_and_explicit_backend(self):
        x, y = Mock(), Mock()
        prefill = Mock(return_value=(y, None))
        forward, _ = conv_adapters(prefill, Mock())
        result = forward(x, "weight", "bias", "silu")
        x.transpose.assert_called_once_with(1, 2)
        prefill.assert_called_once_with(
            x=x.transpose.return_value,
            weight="weight",
            bias="bias",
            activation="silu",
            backend="triton",
            output_final_state=False,
        )
        y.transpose.assert_called_once_with(1, 2)
        self.assertIs(result, y.transpose.return_value)
        with self.assertRaisesRegex(ValueError, "Packed"):
            forward(x, "weight", seq_idx=object())

    def test_decode_preserves_shared_state_and_rejects_multiple_tokens(self):
        x, y, state = Mock(ndim=3, shape=(1, 64, 1)), Mock(), Mock()
        state.contiguous.return_value = state
        kernel = Mock(return_value=(y, state))
        _, update = conv_adapters(Mock(), kernel)
        self.assertIs(update(x, state, "weight"), y.transpose.return_value)
        self.assertIs(kernel.call_args.kwargs["cache"], state)
        kernel.return_value = (y, object())
        with self.assertRaisesRegex(ValueError, "in-place"):
            update(x, state, "weight")
        x.shape = (1, 64, 2)
        with self.assertRaisesRegex(ValueError, "one decode token"):
            update(x, state, "weight")

    def test_decode_copies_updated_contiguous_cache_back_to_qwen_view(self):
        x, y, state, cache = Mock(ndim=3, shape=(1, 64, 1)), Mock(), Mock(), Mock()
        state.contiguous.return_value = cache
        kernel = Mock(return_value=(y, cache))
        _, update = conv_adapters(Mock(), kernel)
        update(x, state, "weight")
        self.assertIs(kernel.call_args.kwargs["cache"], cache)
        state.copy_.assert_called_once_with(cache)

    def test_runtime_drift_rejected_before_import_or_patch(self):
        with (
            patch("fla_conv_runtime.importlib.metadata.version", return_value="wrong"),
            patch("fla_conv_runtime.importlib.import_module") as imports,
            self.assertRaisesRegex(ValueError, "pinned runtime"),
        ):
            pinned_runtime()
        imports.assert_not_called()


if __name__ == "__main__":
    unittest.main()
