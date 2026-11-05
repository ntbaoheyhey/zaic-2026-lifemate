"""Export a predetermined R5 checkpoint for later agent evaluation, not selection.

No model is loaded or trained. The caller still owns R3/R7/data/runtime gates
and the independent parameter audit recorded in checkpoint provenance.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from pathlib import Path

from autopilot_state import locked
from r11_rationalize import digest, verify_model
from training_checkpoint import load_checkpoint

from lifemate.run_io import timestamp


def export_checkpoint(checkpoint, output, provenance):
    import mlx.core as mx
    from mlx.utils import tree_flatten

    checkpoint, output = Path(checkpoint), Path(output)
    if checkpoint.is_absolute() or output.is_absolute() or output.exists():
        raise ValueError("Use relative checkpoint and fresh output paths")
    caller, trainer = provenance["caller"], provenance["trainer"]
    base = Path(caller["model_path"])
    if base.is_absolute() or verify_model(base) != caller["model_identity"]:
        raise ValueError("Pinned base model identity differs")
    config = caller["lora_config"]
    parameters = config["lora_parameters"]
    rank = parameters["rank"]
    if (
        config.get("fine_tune_type") != "lora"
        or type(config.get("num_layers")) is not int
        or config["num_layers"] < 1
        or type(rank) is not int
        or rank < 1
        or not math.isfinite(parameters["scale"])
        or parameters["scale"] <= 0
        or not 0 <= parameters["dropout"] < 1
        or trainer.get("selection") != "external train-heldout agent score only"
    ):
        raise ValueError("Expected fixed-budget LoRA provenance")
    progress, trees = load_checkpoint(checkpoint, provenance=provenance)
    if progress["optimizer_steps"] not in trainer["checkpoint_steps"]:
        raise ValueError("Checkpoint is not a predetermined evaluation boundary")
    weights = dict(tree_flatten(trees["adapter"]))
    if not weights:
        raise ValueError("Empty adapter checkpoint")
    for name, value in weights.items():
        if not name.endswith((".lora_a", ".lora_b")) or value.ndim != 2:
            raise ValueError("Expected paired two-dimensional LoRA tensors only")
        if value.dtype not in (mx.float16, mx.bfloat16, mx.float32):
            raise ValueError("Unexpected adapter dtype")
        is_a = name.endswith(".lora_a")
        partner = name[:-1] + ("b" if is_a else "a")
        if partner not in weights or value.shape[1 if is_a else 0] != rank:
            raise ValueError("Adapter pair/rank differs from pinned configuration")
        if not bool(mx.all(mx.isfinite(value)).item()):
            raise ValueError("Nonfinite adapter checkpoint")
    adapter_count = sum(value.size for value in weights.values())
    base_count, asr_count = (
        caller["base_parameter_count"],
        caller["asr_parameter_count"],
    )
    if (
        any(type(n) is not int or n < 0 for n in (base_count, asr_count))
        or base_count + adapter_count >= 5_000_000_000
        or base_count + asr_count + adapter_count >= 6_000_000_000
    ):
        raise ValueError("Recorded model plus adapter exceeds strict parameter budget")
    output.parent.mkdir(parents=True, exist_ok=True)
    with locked(output):
        if output.exists():
            raise FileExistsError(output)
        temporary = Path(tempfile.mkdtemp(prefix="." + output.name, dir=output.parent))
        try:
            mx.save_safetensors(str(temporary / "adapters.safetensors"), weights)
            (temporary / "adapter_config.json").write_text(
                json.dumps(config, indent=2, allow_nan=False) + "\n"
            )
            report = {
                "time": timestamp(),
                "status": "exported-for-agent-evaluation",
                "checkpoint": str(checkpoint),
                "optimizer_steps": progress["optimizer_steps"],
                "model_path": str(base),
                "model_identity": caller["model_identity"],
                "adapter_parameters": adapter_count,
                "recorded_base_parameter_count": base_count,
                "recorded_asr_parameter_count": asr_count,
                "quality_claim": False,
                "checkpoint_selected": False,
                "input_sha256": {
                    str(p): digest(p)
                    for p in (
                        checkpoint / "checkpoint.json",
                        checkpoint / "state.safetensors",
                        Path("scripts/r11_pilot_export.py"),
                    )
                },
                "files_sha256": {
                    str(output / name): digest(temporary / name)
                    for name in ("adapter_config.json", "adapters.safetensors")
                },
            }
            (temporary / "report.json").write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n"
            )
            for file in temporary.iterdir():
                with file.open("rb") as handle:
                    os.fsync(handle.fileno())
            os.rename(temporary, output)
            return report
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
