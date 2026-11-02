"""Completion-only MLX loss with an exclusive sequence end (no library patch)."""


def exclusive_end_loss(model, batch, lengths):
    """MLX tuner loss callback; lengths is [prompt_offset, sequence_length].

    The loader validates nonempty completion spans and drops overlength examples.
    Target position sequence_length is padding and must never contribute.
    """
    import mlx.core as mx
    from mlx import nn

    inputs, targets = batch[:, :-1], batch[:, 1:]
    logits = model(inputs)
    steps = mx.arange(1, targets.shape[1] + 1)
    mask = mx.logical_and(steps >= lengths[:, 0:1], steps < lengths[:, 1:])
    count = mask.sum()
    losses = nn.losses.cross_entropy(logits, targets)
    return (losses * mask).astype(mx.float32).sum() / count, count


def train_completions(*args, **kwargs):
    """Force the same completion loss for training and trainer validation."""
    from mlx_lm.tuner.trainer import train

    if "loss" in kwargs:
        raise ValueError("Completion training must use exclusive_end_loss")
    return train(*args, loss=exclusive_end_loss, **kwargs)
