"""Reject numerical failures without repairing or changing model scores."""


class FiniteLogits:
    def __call__(self, input_ids, scores):
        if scores.isnan().any().item() or scores.isposinf().any().item():
            raise FloatingPointError("Nonfinite CUDA generation logits")
        if not scores.isfinite().any(dim=-1).all().item():
            raise FloatingPointError("CUDA generation has no finite candidate")
        return scores
