"""Stream fixed WiSE-FT tensors into the one local S1 model."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from contextlib import ExitStack
from pathlib import Path

COEFFICIENTS = {
    "base": (0.0, 0.0),
    "a050": (0.5, 0.0),
    "a070": (0.7, 0.0),
    "a085": (0.85, 0.0),
    "soup": (0.5, 0.5),
    "identity": (1.0, 0.0),
}
NORM_SUFFIXES = (
    ".input_layernorm.weight",
    ".post_attention_layernorm.weight",
    "model.norm.weight",
    ".q_norm.weight",
    ".k_norm.weight",
)


class TensorFile:
    """Safetensors MLX currently needs an explicit BF16 reading path."""

    def __init__(self, path, stack):
        from safetensors import safe_open

        self.path = path
        self.opened = stack.enter_context(safe_open(path, framework="mlx"))
        with path.open("rb") as handle:
            length = struct.unpack("<Q", handle.read(8))[0]
            self.header = json.loads(handle.read(length))
        self.start = 8 + length

    def keys(self):
        return self.opened.keys()

    def shape(self, name):
        return self.opened.get_slice(name).get_shape()

    def tensor(self, name):
        if self.header[name]["dtype"] != "BF16":
            return self.opened.get_tensor(name)
        import mlx.core as mx
        import numpy as np

        spec = self.header[name]
        with self.path.open("rb") as handle:
            handle.seek(self.start + spec["data_offsets"][0])
            raw = np.fromfile(handle, dtype="<u2", count=math.prod(spec["shape"]))
        values = (raw.astype(np.uint32) << 16).view(np.float32)
        return mx.array(values.reshape(spec["shape"]), dtype=mx.bfloat16)


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def mlx_tensor(name, value, *, unsanitized):
    """Match the official Qwen3.5 HF naming, convolution and norm transforms."""
    if name.startswith(("vision_tower", "model.visual")) or "mtp." in name:
        raise ValueError("S1 accepts only the frozen text-model tensor inventory")
    if name.startswith("model.language_model"):
        name = name.replace("model.language_model", "language_model.model", 1)
    elif not name.startswith("language_model."):
        name = "language_model." + name
    if "conv1d.weight" in name and value.shape[-1] != 1:
        value = value.moveaxis(2, 1)
    if unsanitized and name.endswith(NORM_SUFFIXES) and value.ndim == 1:
        value = value + 1.0
    return name, value


def interpolate(base, main, second, variant):
    import mlx.core as mx

    a, b = COEFFICIENTS[variant]
    if base.shape != main.shape or (b and second.shape != main.shape):
        raise ValueError("S1 weight shapes differ")
    if main.dtype != mx.float16:
        raise ValueError("S1 requires the selected FP16 main export")
    if variant == "identity":
        return main
    # CUDA W1 first casts the original base to FP16, then mixes in FP32.
    value = base.astype(mx.float16).astype(mx.float32) * (1 - a - b)
    value = value + main.astype(mx.float32) * a
    if b:
        value = value + second.astype(mx.float32) * b
    return value.astype(mx.float16)


def apply_weights(model, main_path, plan_path):
    """No extra model or merged weight file is created; each tensor is streamed."""
    import mlx.core as mx
    from mlx.utils import tree_flatten

    plan = json.loads(plan_path.read_text())
    variant = plan["variant"]
    if variant not in COEFFICIENTS or plan.get("local_only") is not True:
        raise ValueError("Require a fixed, local-only S1 weight plan")
    main = json.loads((main_path / "run.json").read_text())
    if (
        digest(main_path / "run.json") != plan["main_export_sha256"]
        or plan["base_revision"] != main["base_revision"]
        or plan["base_model"] != main["base_model"]
    ):
        raise ValueError("S1 weight plan changed the selected base or main export")
    sources = {
        "main": {
            "path": str(main_path),
            "files_sha256": {
                k: v
                for k, v in main["files_sha256"].items()
                if k.endswith(".safetensors")
            },
        },
        **{k: plan[k] for k in ("base", "second") if k in plan},
    }
    if variant == "identity":
        sources = {"main": sources["main"]}
    elif "base" not in sources or (variant == "soup" and "second" not in sources):
        raise ValueError("S1 weights are not available for this variant")
    parameters = dict(tree_flatten(model.parameters()))
    with ExitStack() as stack:
        maps = {}
        for role, spec in sources.items():
            folder = Path(spec["path"])
            if not spec["files_sha256"]:
                raise ValueError("Empty S1 weight inventory")
            mapping = {}
            for name, expected in spec["files_sha256"].items():
                file = folder / name
                if (
                    Path(name).name != name
                    or not name.endswith(".safetensors")
                    or digest(file) != expected
                ):
                    raise ValueError("S1 weight file provenance changed")
                opened = TensorFile(file, stack)
                for key in opened.keys():  # noqa: SIM118 -- safetensors API
                    if key in mapping:
                        raise ValueError("Duplicate S1 tensor")
                    mapping[key] = opened
            maps[role] = mapping
        names = set(maps["main"])
        if any(not names <= set(m) for m in maps.values()):
            raise ValueError("A source lacks selected main tensor names")
        if "second" in maps and names != set(maps["second"]):
            raise ValueError("Soup export architecture differs")
        unsanitized = any(
            "conv1d.weight" in name and maps["main"][name].shape(name)[-1] != 1
            for name in names
        )
        seen, elements = set(), 0
        for name in sorted(names):
            raw_main = maps["main"][name].tensor(name)
            key, reference = mlx_tensor(name, raw_main, unsanitized=unsanitized)
            if (
                key not in parameters
                or key in seen
                or parameters[key].shape != reference.shape
                or not mx.array_equal(parameters[key], reference).item()
            ):
                raise ValueError("Loaded S1 model differs from selected main tensors")
            raw_base = maps["base"][name].tensor(name) if "base" in maps else raw_main
            raw_second = maps["second"][name].tensor(name) if "second" in maps else None
            mixed = interpolate(raw_base, raw_main, raw_second, variant)
            key, value = mlx_tensor(name, mixed, unsanitized=unsanitized)
            mx.eval(value)
            model.load_weights([(key, value)], strict=False)
            elements += value.size
            seen.add(key)
            # Do not retain the old baseline tensor through the parameters table.
            del parameters[key]
            del raw_main, raw_base, raw_second, reference, mixed, value
            mx.clear_cache()
        if parameters or not 0 < elements < 5_000_000_000:
            raise ValueError("S1 weight inventory or model budget differs")
    return {
        "variant": variant,
        "coefficients": COEFFICIENTS[variant],
        "parameters": elements,
        "weight_plan_sha256": digest(plan_path),
        "weight_loader_sha256": digest(__file__),
        "identity_tensors_verified": len(seen),
        "backend": "MLX FP16; CUDA quality gates still required",
    }
