"""Reject numerical failures without repairing or changing model scores."""


def cuda_dtype(torch, device=0, precision="auto"):
    """Turing can emulate BF16; only Ampere or newer has native BF16 CUDA."""
    if precision not in {"auto", "float16", "bfloat16"}:
        raise ValueError("Unsupported CUDA precision")
    if precision == "float16":
        return torch.float16
    native_bf16 = torch.cuda.get_device_capability(device)[0] >= 8
    if precision == "bfloat16" and not native_bf16:
        raise ValueError("Explicit bfloat16 requires native CUDA BF16 support")
    return torch.bfloat16 if native_bf16 else torch.float16


class FiniteLogits:
    def __call__(self, input_ids, scores):
        if scores.isnan().any().item() or scores.isposinf().any().item():
            raise FloatingPointError("Nonfinite CUDA generation logits")
        if not scores.isfinite().any(dim=-1).all().item():
            raise FloatingPointError("CUDA generation has no finite candidate")
        return scores
