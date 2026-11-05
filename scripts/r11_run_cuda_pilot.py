"""Execute the frozen short CUDA pilot, exporting only fixed adapter boundaries."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import time
from pathlib import Path

from r11_cuda_pilot_core import train_steps, validate_config
from r11_cuda_probe import attach_final_adapter, tensor_fingerprint
from r11_pilot_gates import verify_recipe
from r11_rationalize import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def verify_bundle(bundle):
    bundle = Path(bundle)
    manifest = json.loads((bundle / "cuda-pilot.json").read_text())
    actual = {
        str(p.relative_to(bundle))
        for p in bundle.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != "cuda-pilot.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Unlisted or missing CUDA pilot input")
    for name, sha in manifest["files_sha256"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or digest(path) != sha:
            raise ValueError("CUDA pilot input fingerprint differs")
    config = manifest["config"]
    validate_config(config)
    probe = json.loads((bundle / "probe-result.json").read_text())
    probe_manifest = json.loads((bundle / "probe-manifest.json").read_text())
    gate = json.loads((bundle / "probe-gate.json").read_text())
    if (
        probe.get("gate_pass") is not True
        or probe.get("status") != "complete"
        or probe.get("frozen_before") != probe.get("frozen_after")
        or probe.get("bundle_sha256") != digest(bundle / "probe-manifest.json")
        or gate.get("probe_sha256") != digest(bundle / "probe-result.json")
        or gate.get("gate_pass") is not True
        or gate["planned_updates"] != config["updates"]
        or gate["planned_microbatches"] != config["updates"] * config["accumulation"]
        or gate["planned_checkpoint_steps"] != config["checkpoint_steps"]
        or manifest["model"] != probe_manifest["model"]
        or manifest["requirements"] != probe_manifest["requirements"]
        or manifest["worker_seconds"] != config["seconds"]
        or manifest["maximum_notebook_seconds"] > 2700
        or manifest["asr_parameters"] != probe_manifest["asr_parameters"]
        or any(
            manifest["files_sha256"].get(name)
            != probe_manifest["files_sha256"].get(name)
            for name in (
                "scripts/r11_cuda_probe.py",
                "scripts/fla_conv_runtime.py",
                "src/lifemate/backends.py",
                "scripts/completion_dataset.py",
            )
        )
    ):
        raise ValueError("Independent CUDA gate, recipe or runtime differs")
    for stage, length in zip(
        ("tiny32", "tiny128", "whole_min", "whole_max"),
        (32, 128, 2743, 8068),
        strict=True,
    ):
        result = probe["stages"][stage]
        if (
            not result["gate_pass"]
            or result["tokens"] != length
            or not 0 <= result["loss_relative"] <= 1e-3
            or not result["finite_gradients"]
            or not result["frozen_parameters_unchanged"]
            or result["changed_adapter_tensors"] < 1
        ):
            raise ValueError("Incomplete independent CUDA ladder")
    rows = read_jsonl(bundle / "pairs.jsonl")
    report = json.loads((bundle / "recipe.json").read_text())
    verify_recipe(
        rows,
        report,
        set(manifest["allowed_sources"]),
        set(manifest["excluded_sources"]),
    )
    if (
        digest(bundle / "pairs.jsonl") != probe_manifest["recipe_data_sha256"]
        or digest(bundle / "recipe.json") != probe_manifest["recipe_sha256"]
        or len(rows) != 5935
        or any("label" in row or "final_state" in row for row in rows)
    ):
        raise ValueError("Only the unchanged train-only recipe may be used")
    return manifest


def run(bundle, input_root, output):
    import torch
    from completion_dataset import RawCompletionDataset
    from fla_conv_runtime import install_fla_convolution
    from r11_generate_cuda import locate_model
    from safetensors.torch import save_file

    from lifemate.backends import TransformersBackend

    started = time.monotonic()
    manifest = verify_bundle(bundle)
    if output.exists() or not Path("/kaggle").is_dir():
        raise ValueError("Fresh Kaggle pilot output required")
    if torch.cuda.device_count() != 2 or any(
        "T4" not in torch.cuda.get_device_name(i) for i in range(2)
    ):
        raise ValueError("Pilot requires the independently verified T4 x2 runtime")
    runtime = {k: importlib.metadata.version(k) for k in manifest["requirements"]}
    if any(runtime[k].split("+")[0] != v for k, v in manifest["requirements"].items()):
        raise ValueError("Pinned pilot dependencies differ")
    output.mkdir(parents=True)
    record = {
        "time": timestamp(),
        "status": "running",
        "job": manifest["job"],
        "bundle_sha256": digest(bundle / "cuda-pilot.json"),
        "runtime": runtime,
        "quality_claim": False,
        "checkpoint_selected": False,
        "checkpoints": [],
    }
    atomic_json(output / "run.json", record)
    try:
        torch.manual_seed(manifest["config"]["seed"])
        record["convolution"] = install_fla_convolution()
        model_path = locate_model(input_root, manifest["model"])
        backend = TransformersBackend(
            str(model_path), cuda_attention="memory-efficient", precision="float16"
        )
        model, trained = attach_final_adapter(backend.model)
        adapter_count = sum(p.numel() for p in trained.values())
        base_count = sum(p.numel() for p in model.parameters()) - adapter_count
        if (
            adapter_count != 239616
            or base_count + adapter_count >= 5_000_000_000
            or base_count + adapter_count + manifest["asr_parameters"] >= 6_000_000_000
        ):
            raise ValueError("Actual model parameter budget differs")
        rows = read_jsonl(bundle / "pairs.jsonl")
        dataset = RawCompletionDataset(
            rows, backend.tokenizer, manifest["allowed_sources"], 8072
        )
        if len(dataset) != len(rows) or dataset.dropped_long:
            raise ValueError("Pilot must preserve every complete training pair")
        examples = [dataset.process(row) for row in rows]
        frozen = tensor_fingerprint(model.named_parameters())
        record.update(
            frozen_before=frozen,
            adapter_parameters=adapter_count,
            base_parameters=base_count,
        )

        def checkpoint(progress, optimizer):
            if tensor_fingerprint(model.named_parameters()) != frozen:
                raise ValueError("Frozen model bytes changed before checkpoint")
            directory = output / f"step-{progress['optimizer_steps']:03}"
            directory.mkdir()
            weights = {k: v.detach().cpu().contiguous() for k, v in trained.items()}
            save_file(weights, str(directory / "adapters.safetensors"))
            snapshot = {
                "time": timestamp(),
                "progress": progress,
                "config": manifest["config"],
                "bundle_sha256": record["bundle_sha256"],
                "frozen_sha256": frozen,
                "adapter_sha256": digest(directory / "adapters.safetensors"),
                "model": manifest["model"],
                "adapter_parameters": adapter_count,
                "base_parameters": base_count,
                "checkpoint_selected": False,
                "quality_claim": False,
            }
            atomic_json(directory / "checkpoint.json", snapshot)
            record["checkpoints"].append(
                {
                    "step": progress["optimizer_steps"],
                    "checkpoint_sha256": digest(directory / "checkpoint.json"),
                }
            )
            atomic_json(output / "run.json", record)

        config = dict(manifest["config"])
        config["seconds"] -= time.monotonic() - started
        if config["seconds"] <= 0:
            raise TimeoutError("Pilot setup exhausted worker budget")
        record["progress"] = train_steps(
            model,
            trained,
            examples,
            [r["id"] for r in rows],
            config,
            on_checkpoint=checkpoint,
        )
        record["frozen_after"] = tensor_fingerprint(model.named_parameters())
        if record["frozen_after"] != frozen:
            raise ValueError("Frozen model changed")
        record["status"] = "complete"
    except BaseException as error:
        record.update(status="failed", error=repr(error))
        raise
    finally:
        record.update(
            finished_at=timestamp(), elapsed_seconds=time.monotonic() - started
        )
        atomic_json(output / "run.json", record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "input-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.bundle, args.input_root, args.output)
