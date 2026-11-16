"""Check a frozen CUDA release before dispatching its measured entrypoint."""

import importlib.metadata
import json
import os
import runpy
import sys
from pathlib import Path


def verify_runtime(expected, *, structural=False):
    import torch

    actual = {
        "python_version": sys.version.split()[0],
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "packages": {
            name: importlib.metadata.version(name) for name in expected["packages"]
        },
    }
    for key, value in actual.items():
        if value != expected[key]:
            raise ValueError(f"Release runtime differs from the CUDA gate: {key}")
    if not structural and (
        not torch.cuda.is_available() or torch.cuda.device_count() != 1
    ):
        raise ValueError("Expose exactly one CUDA GPU")
    return actual


def structural_smoke(package, directory, split=None):
    """Validate two input records and audio paths; never run inference or ToolEnv."""
    import tempfile

    from submission_entrypoint import input_layout, runtime_root, verify_package

    from lifemate.asr import audio_path, audio_references
    from lifemate.data import read_jsonl

    meta = verify_package(package)
    if meta.get("requires_model_download"):
        raise ValueError("An offline release must contain sealed model weights")
    layout = input_layout(directory, split)
    rows = read_jsonl(layout["input"])[:2]
    if len(rows) != 2 or len({r["id"] for r in rows}) != 2:
        raise ValueError("Structural smoke requires two distinct input records")
    with tempfile.TemporaryDirectory(prefix="lifemate-structure-") as temporary:
        root = runtime_root(layout, temporary)
        audio_count = 0
        for row in rows:
            if {"label", "final_state", "audio_text"} & row.keys():
                raise ValueError("Structural input contains supervision")
            for turn in row.get("history", []):
                if {"label", "final_state"} & turn.keys() or (
                    turn.get("role") == "user" and {"text", "audio_text"} & turn.keys()
                ):
                    raise ValueError("Structural history contains supervision")
            for relative in audio_references(row):
                audio_path(root, layout["split"], relative)
                audio_count += 1
    return {
        "structural_smoke": "PASS",
        "samples": 2,
        "audio_references": audio_count,
        "model_loaded": False,
        "predictions_written": False,
    }


def retrieval_arguments(backend, package):
    """Forward only the selected, frozen retrieval policy; no free-form flags."""
    if backend["entrypoint"] != "scripts/retrieval_submission_entrypoint.py":
        if "retrieval_arm" in backend:
            raise ValueError("Retrieval policy requires its measured entrypoint")
        return []
    from paired_retrieval_audio import POLICIES

    arm = backend.get("retrieval_arm")
    meta = json.loads((Path(package) / "package.json").read_text())
    if arm not in POLICIES or arm not in meta.get("retrieval_arms", []):
        raise ValueError("Release retrieval policy is absent from the package")
    return ["--retrieval-arm", arm]


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=Path("release.json"))
    parser.add_argument("--structural-smoke", action="store_true")
    parser.add_argument("--input", default=os.environ.get("LIFEMATE_DATA_ROOT"))
    parser.add_argument("--split", choices=("train", "public_test", "private_test"))
    parser.add_argument("--output", default="/result/submission.jsonl")
    args, extra = parser.parse_known_args()
    release = json.loads(args.release.read_text())
    package = args.release.resolve().parent / "package"
    sys.path[:0] = [str(package / "scripts"), str(package / "src")]
    from cuda_latency import digest

    if digest(package / "package.json") != release["package_sha256"]:
        raise ValueError("Release package differs from the measured CUDA package")
    runtime = verify_runtime(release["runtime"], structural=args.structural_smoke)
    if args.input is None:
        parser.error("Set LIFEMATE_DATA_ROOT or --input")
    if args.structural_smoke:
        if extra:
            parser.error("Structural smoke does not accept inference arguments")
        print(json.dumps(structural_smoke(package, args.input, args.split)))
        return
    entrypoint = (package / release["backend"]["entrypoint"]).resolve()
    if not entrypoint.is_relative_to((package / "scripts").resolve()):
        raise ValueError("Release entrypoint escapes the frozen scripts")
    if extra:
        # Only audited dev-A selection and the output location may vary.
        allowed = {"--dev-a-bundle", "--dev-a-limit"}
        if len(extra) % 2 or any(
            extra[i] not in allowed for i in range(0, len(extra), 2)
        ):
            parser.error("Inference settings are fixed by the CUDA gate")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    precision = release["backend"].get("cuda_dtype", "float16")
    if precision not in {None, "auto", "float16", "bfloat16"}:
        raise ValueError("Unsupported frozen CUDA dtype")
    import torch

    from lifemate.numerics import cuda_dtype

    print(
        json.dumps(
            {
                "release_start": release.get("id"),
                "package_sha256": release["package_sha256"],
                "gpu": torch.cuda.get_device_name(0),
                "dtype_policy": precision or "auto",
                "dtype": str(cuda_dtype(torch, precision=precision or "auto")),
                "runtime": runtime,
            }
        ),
        flush=True,
    )
    sys.argv = [
        str(entrypoint),
        "--package",
        str(package),
        "--input",
        args.input,
        "--cuda-attention",
        release["backend"]["cuda_attention"],
        *(["--cuda-dtype", precision] if precision is not None else []),
        "--output",
        args.output,
        *(["--split", args.split] if args.split else []),
        *retrieval_arguments(release["backend"], package),
        *extra,
    ]
    runpy.run_path(str(entrypoint), run_name="__main__")


if __name__ == "__main__":
    main()
