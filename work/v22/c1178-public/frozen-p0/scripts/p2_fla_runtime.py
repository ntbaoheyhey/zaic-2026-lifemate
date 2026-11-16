"""Require the pinned Qwen FLA kernels before loading a training model."""

import importlib
import importlib.metadata

from p2_training_runtime import (
    advance_progress,
    evaluation_due,
    validated_initial_scale,
)
from p2_training_runtime import configure_training_attention as base_attention

__all__ = [
    "advance_progress",
    "configure_training_attention",
    "evaluation_due",
    "validated_initial_scale",
]


def require_fla():
    versions = {
        name: importlib.metadata.version(name)
        for name in ("flash-linear-attention", "fla-core")
    }
    if any(version != "0.6.0" for version in versions.values()):
        raise ValueError("FLA packages differ from the pinned training runtime")
    module = importlib.import_module("transformers.models.qwen3_5.modeling_qwen3_5")
    implementations = {}
    for name in ("chunk_gated_delta_rule", "fused_recurrent_gated_delta_rule"):
        function = getattr(module, name, None)
        origin = getattr(function, "__module__", "")
        if not origin.startswith("fla."):
            raise ValueError("Qwen is not using the requested FLA implementation")
        implementations[name] = origin
    return {"versions": versions, "implementations": implementations}


def configure_training_attention(name):
    require_fla()
    return base_attention(name)
