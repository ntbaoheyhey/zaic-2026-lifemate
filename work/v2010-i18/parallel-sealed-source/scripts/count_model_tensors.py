"""Audit local affine-quantized safetensors headers without loading model weights."""

import argparse
import hashlib
import json
import math
import struct
from collections import Counter
from pathlib import Path

from lifemate.data import declared_budget
from lifemate.run_io import atomic_json

DTYPE_BYTES = {
    "BOOL": 1,
    "U8": 1,
    "I8": 1,
    "I16": 2,
    "U16": 2,
    "F16": 2,
    "BF16": 2,
    "I32": 4,
    "U32": 4,
    "F32": 4,
    "I64": 8,
    "U64": 8,
    "F64": 8,
}


def read_headers(directory):
    tensors, files = {}, []
    for path in sorted(Path(directory).glob("*.safetensors")):
        with path.open("rb") as f:
            first = f.read(8)
            if len(first) != 8:
                raise ValueError("Truncated safetensors header")
            length = struct.unpack("<Q", first)[0]
            if not 0 < length <= 32 * 1024 * 1024:
                raise ValueError("Implausible safetensors header length")
            raw = f.read(length)
        header = json.loads(raw)
        payload_size = path.stat().st_size - 8 - length
        for name, spec in header.items():
            if name == "__metadata__":
                continue
            if name in tensors:
                raise ValueError("Duplicate tensor across shards")
            shape = spec["shape"]
            if any(type(x) is not int or x < 0 for x in shape):
                raise ValueError("Invalid tensor dimensions")
            start, end = spec["data_offsets"]
            width = DTYPE_BYTES[spec["dtype"]]
            if (
                not 0 <= start <= end <= payload_size
                or end - start != math.prod(shape) * width
            ):
                raise ValueError(
                    "Tensor byte span does not match shape/dtype/file size"
                )
            tensors[name] = spec
        files.append(
            {
                "file": path.name,
                "bytes": path.stat().st_size,
                "header_sha256": hashlib.sha256(first + raw).hexdigest(),
            }
        )
    if not files:
        raise ValueError("No local safetensors weights")
    return tensors, files


def audit(directory):
    directory = Path(directory)
    config = json.loads((directory / "config.json").read_text())
    q = config.get("quantization", config.get("quantization_config", {}))
    bits, group = q.get("bits"), q.get("group_size")
    if (
        q.get("mode", "affine") != "affine"
        or bits not in {2, 4, 8}
        or type(group) is not int
        or group <= 0
    ):
        raise ValueError("Only explicitly declared uniform affine packing is supported")
    tensors, files = read_headers(directory)
    logical = auxiliary = stored = 0
    quantized = 0
    quant_names = {
        name
        for name, spec in tensors.items()
        if spec["dtype"] == "U32"
        and name.endswith(".weight")
        and name.removesuffix(".weight") + ".scales" in tensors
    }
    auxiliary_names = {
        name.removesuffix(".weight") + suffix
        for name in quant_names
        for suffix in (".scales", ".biases")
    }
    for name, spec in tensors.items():
        elements = math.prod(spec["shape"])
        stored += elements
        if name in auxiliary_names:
            auxiliary += elements
        elif name in quant_names:
            quantized += 1
            prefix = name.removesuffix(".weight")
            scales = tensors[prefix + ".scales"]["shape"]
            shape = spec["shape"]
            if (
                len(shape) != 2
                or len(scales) != 2
                or shape[0] != scales[0]
                or shape[1] * (32 // bits) != scales[1] * group
            ):
                raise ValueError("Packed weights and group scale dimensions disagree")
            logical += elements * (32 // bits)
        elif spec["dtype"] == "U32":
            raise ValueError(
                "Unrecognized packed tensor; cannot certify parameter accounting"
            )
        else:
            logical += elements
    manifest = json.loads((directory / "download-manifest.json").read_text())
    return {
        "directory": directory.name,
        "repo_id": manifest.get("repo_id"),
        "revision": manifest.get("revision"),
        "quantization": q,
        "tensors": len(tensors),
        "dtype_counts": dict(Counter(t["dtype"] for t in tensors.values())),
        "quantized_weight_tensors": quantized,
        "stored_tensor_elements": stored,
        "unpacked_weight_and_other_elements": logical,
        "quantization_auxiliary_elements": auxiliary,
        "conservative_elements_including_auxiliary": logical + auxiliary,
        "declared_base_parameters": manifest.get("base_parameter_count"),
        "files": files,
        "interpretation": "Counts every stored float/integer element conservatively and reconstructs U32 affine packed weight dimensions; buffers/tied duplicates are not subtracted. Header hash is not a full weight-file checksum.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--llm", required=True)
    p.add_argument("--asr", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    output = Path(args.output)
    if output.exists():
        raise ValueError("Audit output exists; choose a fresh filename")
    budget = declared_budget(args.llm, args.asr)
    lm, speech = audit(args.llm), audit(args.asr)
    total = (
        lm["conservative_elements_including_auxiliary"]
        + speech["conservative_elements_including_auxiliary"]
    )
    result = {
        "kind": "local MLX artifact tensor-declaration audit, not final CUDA submission certification",
        "llm": lm,
        "asr": speech,
        "declared_total": budget["declared_parameters"],
        "conservative_total_including_quantization_auxiliary": total,
        "under_strict_limits": lm["conservative_elements_including_auxiliary"]
        < 5_000_000_000
        and total < 6_000_000_000,
        "adapters_or_other_models": [],
    }
    atomic_json(output, result)
    print(
        json.dumps(
            {
                "llm_unpacked": lm["unpacked_weight_and_other_elements"],
                "asr_unpacked": speech["unpacked_weight_and_other_elements"],
                "conservative_total_including_auxiliary": total,
                "under_limits": result["under_strict_limits"],
                "output": str(output),
            }
        )
    )


if __name__ == "__main__":
    main()
