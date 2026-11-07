"""Check native imports/CUDA in the effective worker interpreter, without weights."""

import argparse
import importlib
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

PINS = {
    "torch": "2.8.0+cu128",
    "torchaudio": "2.8.0+cu128",
    "k2": "1.24.4.dev20250807+cuda12.8.torch2.8.0",
    "kaldifeat": "1.25.5.dev20250807+cuda12.8.torch2.8.0",
}


def probe(expected_python, icefall, record):
    expected = Path(expected_python).absolute()
    record.update(
        expected_python=str(expected),
        executable=sys.executable,
        prefix=sys.prefix,
        base_prefix=sys.base_prefix,
        python_version=platform.python_version(),
        packages={},
    )
    if (
        Path(sys.executable).absolute() != expected
        or Path(sys.prefix).resolve() != expected.parent.parent.resolve()
        or sys.prefix == sys.base_prefix
        or not (expected.parent.parent / "pyvenv.cfg").is_file()
        or record["python_version"] != "3.11.14"
    ):
        raise RuntimeError("Native worker must use the pinned Python virtualenv")
    for name, version in PINS.items():
        importlib.import_module(name)  # Loads extension libraries; no model weights.
        record["packages"][name] = importlib.metadata.version(name)
        if record["packages"][name] != version:
            raise RuntimeError("Native ABI package differs from pin: " + name)
    import torch

    if (
        torch.__version__ != PINS["torch"]
        or torch.version.cuda != "12.8"
        or not torch.cuda.is_available()
        or torch.cuda.device_count() != 1
    ):
        raise RuntimeError("Native ABI requires torch2.8/cu128 and one visible GPU")
    record.update(
        cuda_version=torch.version.cuda, gpu_name=torch.cuda.get_device_name(0)
    )
    # Exercise a tiny CUDA operation, then exit to release this separate context.
    if (torch.ones(1, device="cuda") + 1).item() != 2:
        raise RuntimeError("Native CUDA operation failed")
    torch.cuda.synchronize()
    recipe = Path(icefall) / "egs/librispeech/ASR/zipformer"
    sys.path[:0] = [str(recipe), str(recipe.parent), str(icefall)]
    for name in ("sentencepiece", "beam_search", "train"):
        importlib.import_module(name)
    record["recipe_imports_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("expected-python", "icefall", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    record = {"passed": False, "model_weights_loaded": False}
    try:
        probe(args.expected_python, args.icefall, record)
        record["passed"] = True
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        Path(args.output).write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
