"""Bake the measured FP32 WiSE arithmetic into one bounded-memory FP16 file."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import struct
from contextlib import ExitStack
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_sources(directory, pins):
    directory = Path(directory).resolve()
    if not pins:
        raise ValueError("Require pinned source weights")
    files = []
    for name, expected in sorted(pins.items()):
        path = directory / name
        if Path(name).name != name or not name.endswith(".safetensors"):
            raise ValueError("Source weights must be local safetensors filenames")
        if sha(path) != expected:
            raise ValueError("Source weight checksum mismatch: " + name)
        files.append(path)
    return files


def open_tensors(stack, files):
    from safetensors import safe_open

    tensors = {}
    for path in files:
        opened = stack.enter_context(safe_open(path, framework="pt", device="cpu"))
        for name in opened.keys():  # noqa: SIM118 -- safetensors API
            if name in tensors:
                raise ValueError("Duplicate tensor across source shards")
            tensors[name] = opened
    return tensors


def bake(
    base,
    main,
    output,
    specification,
    *,
    chunk_elements=1024 * 1024,
    minimum_free_gib=60,
):
    import torch
    from safetensors import safe_open
    from wiseft_audio import interpolate

    output = Path(output)
    partial = output.with_name(output.name + ".partial")
    receipt = output.with_suffix(".bake.json")
    if any(p.exists() for p in (output, partial, receipt)):
        raise ValueError("Never overwrite an export or an unfinished export")
    alpha = specification["alpha"]
    if not 0 <= alpha <= 1 or chunk_elements < 1 or minimum_free_gib < 0:
        raise ValueError("Invalid interpolation or chunk/disk budget")
    base_files = verify_sources(base, specification["base_sha256"])
    main_files = verify_sources(main, specification["main_sha256"])
    output.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        bases = open_tensors(stack, base_files)
        mains = open_tensors(stack, main_files)
        if not mains or not set(mains) <= set(bases):
            raise ValueError("Base lacks a main200 tensor")
        header = {"__metadata__": {"format": "pt"}}
        offset = 0
        for name in sorted(mains):
            source = mains[name].get_slice(name)
            original = bases[name].get_slice(name)
            shape = source.get_shape()
            if source.get_dtype() != "F16":
                raise ValueError("The measured main200 weights must be FP16")
            if shape != original.get_shape() or original.get_dtype() not in {
                "F16",
                "BF16",
                "F32",
            }:
                raise ValueError("Base and main200 tensor layouts disagree")
            end = offset + math.prod(shape) * 2
            header[name] = {
                "dtype": "F16",
                "shape": shape,
                "data_offsets": [offset, end],
            }
            offset = end
        parameters = offset // 2
        if parameters >= 5_000_000_000:
            raise ValueError("LLM exceeds the strict parameter budget")
        encoded = json.dumps(header, separators=(",", ":")).encode()
        encoded += b" " * (-len(encoded) % 8)
        required = len(encoded) + 8 + offset
        if shutil.disk_usage(output.parent).free - required < minimum_free_gib * 2**30:
            raise ValueError("Export would cross the disk floor")
        tensor_hashes = {}
        with partial.open("xb") as stream, torch.no_grad():
            stream.write(struct.pack("<Q", len(encoded)))
            stream.write(encoded)
            for name in sorted(mains):
                original = bases[name].get_tensor(name).reshape(-1)
                fitted = mains[name].get_tensor(name).reshape(-1)
                digest = hashlib.sha256()
                for start in range(0, fitted.numel(), chunk_elements):
                    part = slice(start, start + chunk_elements)
                    # TensorMixer casts the base to FP16 before its FP32 arithmetic.
                    value = interpolate(
                        original[part].to(torch.float16), fitted[part], None, (alpha, 0)
                    )
                    if not torch.isfinite(value).all():
                        raise ValueError("Nonfinite baked weight")
                    raw = value.contiguous().numpy().tobytes()
                    stream.write(raw)
                    digest.update(raw)
                tensor_hashes[name] = digest.hexdigest()
                del original, fitted
            stream.flush()
            os.fsync(stream.fileno())
        if partial.stat().st_size != required:
            raise ValueError("Incomplete baked weight file")
        # Parse with the independent safetensors reader and verify every stored byte.
        with safe_open(partial, framework="pt", device="cpu") as baked:
            if set(baked.keys()) != set(mains):
                raise ValueError("Baked tensor inventory changed")
            for name in sorted(mains):
                tensor = baked.get_tensor(name).reshape(-1)
                digest = hashlib.sha256()
                for start in range(0, tensor.numel(), chunk_elements):
                    digest.update(
                        tensor[start : start + chunk_elements].numpy().tobytes()
                    )
                if digest.hexdigest() != tensor_hashes[name]:
                    raise ValueError("Baked tensor failed readback")
        report = {
            "status": "baked-not-runtime-qualified",
            "alpha": alpha,
            "base_revision": specification.get("base_revision"),
            "base_sha256": specification["base_sha256"],
            "main_sha256": specification["main_sha256"],
            "arithmetic": "FP16 base cast, FP32 weighted sum, FP16 output; wiseft_audio.interpolate",
            "parameters": parameters,
            "tensors": len(mains),
            "bytes": required,
            "chunk_elements": chunk_elements,
            "sha256": sha(partial),
            "tensor_sha256": tensor_hashes,
            "torch_version": torch.__version__,
            "promotion": False,
            "gpu_smoke_passed": False,
        }
    # Hard-link publication refuses a racing writer instead of replacing its file.
    os.link(partial, output)
    partial.unlink()
    with receipt.open("x") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--main", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--chunk-elements", type=int, default=1024 * 1024)
    args = parser.parse_args()
    report = bake(
        args.base,
        args.main,
        args.output,
        json.loads(args.spec.read_text()),
        chunk_elements=args.chunk_elements,
    )
    print(json.dumps({k: v for k, v in report.items() if k != "tensor_sha256"}))


if __name__ == "__main__":
    main()
