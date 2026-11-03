"""Publish a verified LLM pair atomically for the Mac and CUDA sessions."""

import argparse
import fcntl
import json
import math
from pathlib import Path

from autopilot_state import now
from convert_finetuned_llm_mlx import verify_merged, verify_text_conversion
from count_model_tensors import audit
from prepare_p2_llm_continuation import digest

from lifemate.run_io import atomic_json


def read(path):
    return json.loads(Path(path).read_text())


def verify_files(directory, hashes):
    actual = {p.name for p in directory.iterdir() if p.is_file()} - {
        "run.json",
        "download-manifest.json",
    }
    if actual != set(hashes) or any(
        Path(name).name != name or digest(directory / name) != expected
        for name, expected in hashes.items()
    ):
        raise ValueError("Model inventory or bytes differ from recorded hashes")


def llm_candidate(ident, train_run, fp16, mlx, asr):
    for path in (fp16, mlx, asr):
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Model paths must be repository-relative")
    if Path(train_run).name != train_run:
        raise ValueError("Use a direct Kaggle run ID")
    registry = read("configs/models.json")
    _, merged = verify_merged(fp16, registry["qwen3.5-4b"])
    converted = read(mlx / "run.json")
    pin = read(mlx / "download-manifest.json")
    training = Path("outputs/kaggle") / train_run / "results/lora-epoch/run.json"
    if (
        converted.get("status") != "completed"
        or converted.get("source_run_sha256") != digest(fp16 / "run.json")
        or converted.get("checkpoint_sha256") != merged["checkpoint_sha256"]
        or pin.get("conversion") != converted
        or merged["training_run_sha256"] != digest(training)
        or not math.isfinite(merged["best_loss"])
    ):
        raise ValueError("MLX, FP16 and training provenance do not agree")
    verify_files(mlx, converted["output_sha256"])
    llm_count, asr_count = audit(mlx), audit(asr)
    control = audit(Path("models/qwen3.5-4b-4bit"))
    inventory = verify_text_conversion(fp16, mlx, Path("models/qwen3.5-4b-4bit"))
    logical = llm_count["unpacked_weight_and_other_elements"]
    conservative = llm_count["conservative_elements_including_auxiliary"]
    total = conservative + asr_count["conservative_elements_including_auxiliary"]
    if (
        llm_count["quantization"] != control["quantization"]
        or llm_count["quantization"]["bits"] != 4
        or inventory != converted.get("text_inventory")
        or logical != inventory["text_parameters"]
        or inventory["source_parameters"] != merged["saved_tensor_elements"]
        or merged["saved_tensor_elements"] != converted.get("source_tensor_elements")
        or logical != converted["output_tensor_elements"]
        or conservative >= 5_000_000_000
        or total >= 6_000_000_000
        or merged["saved_tensor_elements"] >= 5_000_000_000
        or merged["saved_tensor_elements"]
        + asr_count["conservative_elements_including_auxiliary"]
        >= 6_000_000_000
    ):
        raise ValueError("Control quantization or strict tensor budget mismatch")
    return {
        "id": ident,
        "kind": "llm",
        "base": "qwen3.5-4b",
        "base_model": merged["base_model"],
        "base_revision": merged["base_revision"],
        "train_run": train_run,
        "training_run_sha256": merged["training_run_sha256"],
        "heldout_loss": merged["best_loss"],
        "selected_checkpoint": merged["checkpoint"],
        "mlx_4bit": str(mlx),
        "fp16_merged": str(fp16),
        "sha256": {
            "mlx_4bit": converted["output_sha256"],
            "fp16_merged": merged["files_sha256"],
            "mlx_run": digest(mlx / "run.json"),
            "fp16_run": digest(fp16 / "run.json"),
        },
        "llm_parameters": logical,
        "fp16_llm_parameters": merged["saved_tensor_elements"],
        "text_inventory": inventory,
        "llm_parameters_including_quantization_auxiliary": conservative,
        "combined_parameters_including_quantization_auxiliary": total,
        "paired_asr": str(asr),
        "ready_at": now(),
        "evaluated_by_A": None,
        "quality_claim": False,
    }


def register(path, candidate):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read(path) if path.exists() else {"schema_version": 1, "models": []}
        models = state["models"]
        if len({model["id"] for model in models}) != len(models):
            raise ValueError("Existing model registry has duplicate IDs")
        for model in models:
            if model["id"] == candidate["id"]:
                immutable = set(candidate) - {"ready_at", "evaluated_by_A"}
                if any(model.get(key) != candidate[key] for key in immutable):
                    raise ValueError("Model ID already binds different artifacts")
                return False  # Keep A's evaluation and every existing field.
        models.append(candidate)
        state["updated_at"] = now()
        atomic_json(path, state)
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--train-run", required=True)
    parser.add_argument("--fp16", type=Path, required=True)
    parser.add_argument("--mlx", type=Path, required=True)
    parser.add_argument("--asr", type=Path, default=Path("models/v6-asr-ft-8bit-01"))
    args = parser.parse_args()
    candidate = llm_candidate(args.id, args.train_run, args.fp16, args.mlx, args.asr)
    added = register(Path("outputs/handoff/models.json"), candidate)
    print(json.dumps({"id": args.id, "added": added, "quality_claim": False}))


if __name__ == "__main__":
    main()
