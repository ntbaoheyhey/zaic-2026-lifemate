"""Export a heldout-selected LLM from an immutable private kernel output."""

import argparse
import importlib.metadata
import json
import platform
from pathlib import Path
from types import SimpleNamespace

from export_selected_llm_lora import export, selected_checkpoint, verify_base
from prepare_p2_llm_continuation import digest

from lifemate.run_io import atomic_json


def locate_result(root, expected_hash, extra_root=None):
    roots = [Path(root)]
    if extra_root is not None:
        roots.append(Path(extra_root))
    candidates = {
        path.parent.resolve()
        for directory in roots
        for path in directory.rglob("run.json")
        if path.parent.name == "lora-epoch" and digest(path) == expected_hash
    }
    if len(candidates) != 1:
        raise ValueError("Expected exactly one immutable training kernel output")
    return candidates.pop()


def verify_source(root, bundle, spec, extra_root=None):
    result = locate_result(root, spec["training_run_sha256"], extra_root)
    record, checkpoint, hashes = selected_checkpoint(result, bundle)
    if record.get("status") != "complete" or not record["progress"]["finished"]:
        raise ValueError("Training epoch must be complete before final export")
    if checkpoint.name != spec["checkpoint"] or hashes != spec["checkpoint_sha256"]:
        raise ValueError("Remote selected checkpoint differs from verified source")
    return result, record, checkpoint


def record_export_runtime(output, runtime):
    """Keep the conversion receipt identical to the finalized export record."""
    run = json.loads((output / "run.json").read_text())
    manifest = json.loads((output / "download-manifest.json").read_text())
    if run.get("status") != "export-complete" or manifest.get("conversion") != run:
        raise ValueError("Export record and conversion receipt differ")
    finalized = {**run, **runtime}
    atomic_json(output / "run.json", finalized)
    atomic_json(
        output / "download-manifest.json", {**manifest, "conversion": finalized}
    )


def main(args):
    spec = json.loads(args.spec.read_text())
    result, record, checkpoint = verify_source(
        args.input_root, args.bundle, spec, getattr(args, "extra_input_root", None)
    )
    registry = args.bundle / "models.json"
    verify_base(args.base, record, json.loads(registry.read_text())["qwen3.5-4b"])
    if platform.system() != "Linux" or not Path("/kaggle").is_dir():
        raise ValueError("Model export is authorized only inside Kaggle")
    import torch

    runtime = {
        "platform": "kaggle",
        "gpu": [
            torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())
        ],
        "dtype": "torch.float16",
        "merge_device": "cpu",
        "versions": {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "peft", "safetensors")
        },
        "training_run_sha256": spec["training_run_sha256"],
        "checkpoint": checkpoint.name,
        "quality_measured": False,
    }
    if args.smoke:
        import tempfile

        from export_selected_llm_lora import merge_verified
        from peft import LoraConfig, get_peft_model

        model = get_peft_model(
            torch.nn.Sequential(torch.nn.Linear(4, 3, bias=False)).half(),
            LoraConfig(r=2, lora_alpha=4, target_modules=["0"]),
        )
        with torch.no_grad():
            layer = model.base_model.model[0]
            layer.lora_A["default"].weight.fill_(0.25)
            layer.lora_B["default"].weight.fill_(0.5)
            expected = layer.weight.detach().clone() + 0.5
        with tempfile.TemporaryDirectory() as folder:
            model.save_pretrained(folder)
            merged, checks = merge_verified(model, Path(folder), 1)
        if not torch.equal(merged[0].weight, expected) or len(checks) != 1:
            raise ValueError("Synthetic exact merge smoke failed")
        if args.output.exists():
            raise ValueError("Use a fresh smoke output")
        atomic_json(args.output / "run.json", {**runtime, "status": "smoke-complete"})
    else:
        export(
            SimpleNamespace(
                result=result,
                bundle=args.bundle,
                base=args.base,
                output=args.output,
                registry=registry,
            )
        )
        record_export_runtime(args.output, runtime)
    print(
        json.dumps(
            {"status": "smoke-complete" if args.smoke else "export-complete", **runtime}
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("spec", "input-root", "bundle", "base", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--extra-input-root", type=Path)
    parser.add_argument("--smoke", action="store_true")
    main(parser.parse_args())
