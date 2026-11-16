"""Opt-in Qwen convolution adapters for the already-pinned FLA Triton wheel."""

import importlib
import importlib.metadata


def conv_adapters(prefill, update):
    """Bridge Qwen's B,D,T layout to FLA's B,T,D without altering cache ownership."""

    def causal_conv1d_fn(x, weight, bias=None, activation=None, seq_idx=None):
        if seq_idx is not None:
            raise ValueError("Packed sequences are outside the measured audio runtime")
        result, _ = prefill(
            x=x.transpose(1, 2),
            weight=weight,
            bias=bias,
            activation=activation,
            backend="triton",
            output_final_state=False,
        )
        return result.transpose(1, 2)

    def causal_conv1d_update(x, state, weight, bias=None, activation=None):
        if x.ndim != 3 or x.shape[-1] != 1:
            raise ValueError("Cached convolution requires exactly one decode token")
        # FLA's input_guard makes strided caches contiguous. Qwen can retain
        # a strided view after prefill, so copy the updated cache back to its
        # owner rather than silently leaving that original view unchanged.
        cache = state.contiguous()
        result, returned_state = update(
            x=x.transpose(1, 2),
            cache=cache,
            weight=weight,
            bias=bias,
            activation=activation,
        )
        if returned_state is not cache:
            raise ValueError("FLA changed the in-place convolution state contract")
        if cache is not state:
            state.copy_(cache)
        return result.transpose(1, 2)

    return causal_conv1d_fn, causal_conv1d_update


def pinned_runtime():
    expected = {
        "transformers": "5.13.0",
        "flash-linear-attention": "0.6.0",
        "fla-core": "0.6.0",
    }
    versions = {name: importlib.metadata.version(name) for name in expected}
    if versions != expected:
        raise ValueError("Convolution adapter requires the audited pinned runtime")
    qwen = importlib.import_module("transformers.models.qwen3_5.modeling_qwen3_5")
    conv = importlib.import_module("fla.modules.causal_conv1d")
    for name in ("chunk_gated_delta_rule", "fused_recurrent_gated_delta_rule"):
        if not getattr(getattr(qwen, name, None), "__module__", "").startswith("fla."):
            raise ValueError("Existing FLA attention kernels must remain enabled")
    return qwen, conv, versions


def install_fla_convolution():
    qwen, conv, versions = pinned_runtime()
    qwen.causal_conv1d_fn, qwen.causal_conv1d_update = conv_adapters(
        conv.causal_conv1d, conv.causal_conv1d_update
    )
    qwen.is_fast_path_available = True
    return {"implementation": "fla-triton-convolution", "versions": versions}


def validate_cuda():
    """Synthetic CUDA checks only; numerical agreement is not a quality gate."""
    import statistics
    import time

    import torch
    from torch.nn import functional as F

    if not torch.cuda.is_available():
        raise RuntimeError("Convolution validation must run on Kaggle CUDA")
    qwen, conv, versions = pinned_runtime()
    forward, update = conv_adapters(conv.causal_conv1d, conv.causal_conv1d_update)
    torch.manual_seed(2026)
    errors = []
    with torch.inference_mode():
        for channels in (64, 8192):
            weight = torch.randn(channels, 4, device="cuda", dtype=torch.float16) / 4
            for length in (1, 17, 512):
                x = torch.randn(1, channels, length, device="cuda", dtype=torch.float16)
                reference = F.silu(
                    F.conv1d(x, weight[:, None], padding=3, groups=channels)[
                        ..., :length
                    ]
                )
                actual = forward(x, weight, activation="silu")
                torch.testing.assert_close(actual, reference, atol=0.005, rtol=0.005)
                errors.append(float((actual - reference).abs().max()))
            for strided in (False, True):
                storage = torch.randn(
                    1, channels, 8, device="cuda", dtype=torch.float16
                )
                state = storage[..., ::2] if strided else storage[..., :4].contiguous()
                other = state.clone()
                for _ in range(5):
                    x = torch.randn(1, channels, 1, device="cuda", dtype=torch.float16)
                    reference = qwen.torch_causal_conv1d_update(
                        x, other, weight, activation="silu"
                    )
                    actual = update(x, state, weight, activation="silu")
                    torch.testing.assert_close(state, other, atol=0, rtol=0)
                    torch.testing.assert_close(
                        actual, reference, atol=0.005, rtol=0.005
                    )
                    errors.append(float((actual - reference).abs().max()))

        def elapsed(function):
            for _ in range(5):
                function()
            torch.cuda.synchronize()
            measurements = []
            for _ in range(20):
                start = time.perf_counter()
                function()
                torch.cuda.synchronize()
                measurements.append(time.perf_counter() - start)
            return statistics.median(measurements)

        timings = {
            "decode_torch_seconds": elapsed(
                lambda: qwen.torch_causal_conv1d_update(
                    x, other, weight, activation="silu"
                )
            ),
            "decode_triton_seconds": elapsed(
                lambda: update(x, state, weight, activation="silu")
            ),
        }
    return {
        "synthetic_only": True,
        "numerical_checks_passed": True,
        "max_absolute_error": max(errors),
        "atol": 0.005,
        "rtol": 0.005,
        "cache_updates_exact": True,
        "gpu": torch.cuda.get_device_name(),
        "dtype": "float16",
        "versions": versions,
        "timings": timings,
        "quality_gate_passed": False,
    }
