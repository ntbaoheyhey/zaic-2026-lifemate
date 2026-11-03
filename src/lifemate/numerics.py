"""Reject numerical failures without repairing or changing model scores."""


def cuda_dtype(torch, device=0):
    """Turing can emulate BF16; only Ampere or newer has native BF16 CUDA."""
    return (
        torch.bfloat16
        if torch.cuda.get_device_capability(device)[0] >= 8
        else torch.float16
    )


class FiniteLogits:
    def __call__(self, input_ids, scores):
        if scores.isnan().any().item() or scores.isposinf().any().item():
            raise FloatingPointError("Nonfinite CUDA generation logits")
        if not scores.isfinite().any(dim=-1).all().item():
            raise FloatingPointError("CUDA generation has no finite candidate")
        return scores
