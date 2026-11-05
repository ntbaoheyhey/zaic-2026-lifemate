"""Materialize Qwen3.5's frozen prefix before tracing the final-block gradient.

The model's parameter tree is unchanged, so stock adapter export/loading still
applies. This method is restricted to the independently evaluated one-block
capacity; it does not establish equivalence to whole-model FP16 autodiff.
"""

from __future__ import annotations

from completion_loss import exclusive_end_loss
from r11_mlx_backward_probe import has_parameter_leaves


class MaterializedPrefixLoss:
    def __init__(self, model):
        self.model = model
        self.batch_tokens = None
        self.hidden = None
        self.attention_mask = None
        self.verify_prefix()

    def verify_prefix(self):
        from mlx.utils import tree_flatten

        layers = self.model.layers
        trainable = tree_flatten(self.model.trainable_parameters())
        if (
            len(layers) != 32
            or layers[-1].is_linear
            or self.model.language_model.model.pipeline_size != 1
            or any(
                has_parameter_leaves(layer.trainable_parameters())
                for layer in layers[:-1]
            )
            or not has_parameter_leaves(layers[-1].trainable_parameters())
            or any(
                not name.startswith("language_model.model.layers.31.")
                or not name.endswith((".lora_a", ".lora_b"))
                for name, _ in trainable
            )
        ):
            raise ValueError(
                "Materialized prefix requires only final full-attention block trainable"
            )

    def prepare(self, batch):
        """Call outside value_and_grad for every microbatch, before any update."""
        import mlx.core as mx
        from mlx_lm.models.base import create_attention_mask, create_ssm_mask

        self.verify_prefix()
        if batch.ndim != 2 or batch.shape[0] != 1 or batch.shape[1] < 2:
            raise ValueError("Expected one complete unpadded training sequence")
        if any(layer.training for layer in self.model.layers[:-1]):
            raise ValueError("Frozen prefix must remain in eval mode")
        self.batch_tokens = None
        core = self.model.language_model.model
        hidden = core.embed_tokens(batch[:, :-1])
        fa_mask = create_attention_mask(hidden, None)
        ssm_mask = create_ssm_mask(hidden, None)
        for layer in self.model.layers[:-1]:
            hidden = layer(
                hidden, mask=ssm_mask if layer.is_linear else fa_mask, cache=None
            )
        hidden = mx.stop_gradient(hidden)
        mx.eval(hidden)
        self.hidden = hidden
        self.attention_mask = fa_mask
        self.batch_tokens = batch.tolist()

    def loss(self, model, batch, lengths):
        if model is not self.model or self.batch_tokens != batch.tolist():
            raise ValueError(
                "Prepare this exact batch outside autodiff before suffix loss"
            )
        text = model.language_model
        hidden = model.layers[-1](self.hidden, mask=self.attention_mask, cache=None)
        hidden = text.model.norm(hidden)
        logits = (
            text.model.embed_tokens.as_linear(hidden)
            if text.args.tie_word_embeddings
            else text.lm_head(hidden)
        )
        return exclusive_end_loss(lambda inputs: logits, batch, lengths)
