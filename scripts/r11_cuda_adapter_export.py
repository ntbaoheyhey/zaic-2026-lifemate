"""Map a verified fixed CUDA adapter boundary to the stock MLX loader format."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from autopilot_state import locked
from r11_cuda_probe import KEYS
from r11_rationalize import digest, verify_model
from render_fewshot_training import verify_paths

from lifemate.run_io import timestamp


def map_tensors(weights, modules):
    import numpy as np

    expected, result = set(), {}
    if {m["key"] for m in modules} != set(KEYS) or len(modules) != 7:
        raise ValueError("Expected all seven final-block projections")
    for module in modules:
        if module["module"] != "language_model.model.layers.31." + module["key"]:
            raise ValueError("Only final-block MLX module names are supported")
        for source, target in (("A", "a"), ("B", "b")):
            name = (
                "base_model.model.model.language_model.layers.31."
                + module["key"]
                + f".lora_{source}.default.weight"
            )
            expected.add(name)
            value = weights.get(name)
            shape = module[f"lora_{target}_shape"]
            if (
                value is None
                or value.dtype != np.float32
                or value.ndim != 2
                or list(value.T.shape) != shape
                or not np.isfinite(value).all()
                or shape[1 if target == "a" else 0] != 4
            ):
                raise ValueError(
                    "CUDA adapter dtype, rank, shape or finiteness differs"
                )
            result[module["module"] + f".lora_{target}"] = value.T.copy()
    if set(weights) != expected:
        raise ValueError("Unexpected CUDA adapter tensors")
    return result


def export(checkpoint, run_path, manifest_path, audit_path, output):
    from safetensors.numpy import load_file, save_file

    paths = [Path(p) for p in (checkpoint, run_path, manifest_path, audit_path, output)]
    checkpoint, run_path, manifest_path, audit_path, output = paths
    if any(p.is_absolute() for p in paths) or output.exists():
        raise ValueError("Use relative inputs and a fresh adapter output")

    def read(path):
        return json.loads(path.read_text())

    run, manifest, audit = [read(p) for p in (run_path, manifest_path, audit_path)]
    snap = read(checkpoint / "checkpoint.json")
    step = snap["progress"]["optimizer_steps"]
    if (
        run.get("status") != "complete"
        or run.get("quality_claim") is not False
        or run.get("checkpoint_selected") is not False
        or run["frozen_before"] != run["frozen_after"]
        or snap["frozen_sha256"] != run["frozen_after"]
        or snap["bundle_sha256"] != digest(manifest_path)
        or run["bundle_sha256"] != digest(manifest_path)
        or snap["model"] != manifest["model"]
        or snap["config"] != manifest["config"]
        or step not in manifest["config"]["checkpoint_steps"]
        or snap["adapter_sha256"] != digest(checkpoint / "adapters.safetensors")
        or {"step": step, "checkpoint_sha256": digest(checkpoint / "checkpoint.json")}
        not in run["checkpoints"]
    ):
        raise ValueError(
            "Require a completed, unchanged, predetermined CUDA checkpoint"
        )
    verify_paths(audit["input_sha256"])
    base = Path(audit["model_path"])
    identity = verify_model(base)
    conversion = read(base / "download-manifest.json")["conversion"]
    if conversion["source_run_sha256"] != manifest["model"]["run_sha256"]:
        raise ValueError("CUDA and quantized Mac main source identities differ")
    weights = map_tensors(
        load_file(checkpoint / "adapters.safetensors"), audit["lora_plan"]["modules"]
    )
    count = sum(p.size for p in weights.values())
    asr = max(audit["asr_parameter_count"], manifest["asr_parameters"])
    if (
        count != 239616
        or count != snap["adapter_parameters"]
        or audit["base_parameter_count"] + count >= 5_000_000_000
        or audit["base_parameter_count"] + count + asr >= 6_000_000_000
    ):
        raise ValueError("Strict model budget differs")
    config = {
        "fine_tune_type": "lora",
        "num_layers": 1,
        "lora_parameters": {
            "rank": 4,
            "scale": 1.0,
            "dropout": 0.0,
            "keys": list(KEYS),
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with locked(output):
        if output.exists():
            raise FileExistsError(output)
        temporary = Path(tempfile.mkdtemp(prefix="." + output.name, dir=output.parent))
        try:
            save_file(weights, temporary / "adapters.safetensors")
            (temporary / "adapter_config.json").write_text(
                json.dumps(config, indent=2) + "\n"
            )
            report = {
                "time": timestamp(),
                "status": "exported-for-agent-evaluation",
                "optimizer_steps": step,
                "model_path": str(base),
                "model_identity": identity,
                "adapter_parameters": count,
                "recorded_base_parameter_count": audit["base_parameter_count"],
                "recorded_asr_parameter_count": asr,
                "quality_claim": False,
                "checkpoint_selected": False,
                "mapping": "PEFT A.T/B.T FP32, alpha/rank=1; identical source, quantized Mac screen only",
                "input_sha256": {
                    str(p): digest(p)
                    for p in [
                        run_path,
                        manifest_path,
                        audit_path,
                        checkpoint / "checkpoint.json",
                        checkpoint / "adapters.safetensors",
                        Path(__file__).relative_to(Path.cwd())
                        if Path(__file__).is_absolute()
                        else Path(__file__),
                    ]
                },
                "files_sha256": {
                    str(output / name): digest(temporary / name)
                    for name in ("adapters.safetensors", "adapter_config.json")
                },
            }
            (temporary / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            os.rename(temporary, output)
            return report
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkpoint", "run", "manifest", "audit", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            export(args.checkpoint, args.run, args.manifest, args.audit, args.output)
        )
    )
