"""Hand off a verified ASR pair only after the authorized CPU quality gate."""

import argparse
import json
import math
from pathlib import Path

from autopilot_state import now
from convert_finetuned_asr_mlx import verify_merged
from count_model_tensors import audit
from export_completed_asr_lora import completed_checkpoint
from prepare_p2_llm_continuation import digest
from register_training_model import read, register, verify_files


def quality_gate(summary, meta, control, control_meta):
    identity, reference = meta["identity"], control_meta["identity"]
    if (
        meta["status"] != "completed"
        or control_meta["status"] != "completed"
        or summary["samples"] != 152
        or control["samples"] != 152
        or meta["completed_samples"] != 152
        or control_meta["completed_samples"] != 152
        or len(identity["ids"]) != 152
        or len(set(identity["ids"])) != 152
        or any(
            identity[key] != reference[key]
            for key in (
                "ids",
                "selection_sha256",
                "dataset_sha256",
                "manifest_sha256",
                "catalog_sha256",
                "audio_sha256",
            )
        )
        or summary["selection_sha256"] != identity["selection_sha256"]
        or control["selection_sha256"] != reference["selection_sha256"]
        or identity["device"] != "cpu"
        or not 1 <= identity["threads"] <= 4
        or summary["platform"] != "mac-cpu"
    ):
        raise ValueError("Require paired, completed 152-sample CPU quality evidence")
    current, previous = summary["asr"], control["asr"]
    cer = current["surface"]["unique_audio"]["cer"]
    old_cer = previous["surface"]["unique_audio"]["cer"]
    names = current["slots"]["name-or-other-text"]
    old_names = previous["slots"]["name-or-other-text"]
    if (
        not math.isfinite(cer)
        or not math.isfinite(old_cer)
        or not 0 <= cer < old_cer
        or names["gold_present"] != old_names["gold_present"]
        or names["gold_present"] <= 0
        or not 0 <= names["asr_lost"] <= old_names["asr_lost"]
    ):
        raise ValueError("ASR CER must improve and name retention must not regress")
    return {
        "samples": 152,
        "cer": cer,
        "control_cer": old_cer,
        "names_retained": names["gold_present"] - names["asr_lost"],
        "names_gold_present": names["gold_present"],
        "control_names_retained": old_names["gold_present"] - old_names["asr_lost"],
        "device": "cpu",
        "latency_measured": False,
        "agent_quality_measured": False,
    }


def asr_candidate(ident, train_run, fp16, mlx, evaluation, control_summary):
    for path in (fp16, mlx, evaluation, control_summary):
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Use repository-relative artifact paths")
    if Path(train_run).name != train_run or train_run in {"", ".", ".."}:
        raise ValueError("Use a direct training run ID")
    registry = read("configs/models.json")
    training = Path("outputs/kaggle") / train_run / "results/asr-lora-result"
    trained, state, checkpoint = completed_checkpoint(training)
    _, merged, count = verify_merged(
        fp16, Path("models/hf-qwen3-asr-original"), registry["qwen3-asr"]
    )
    hashes = merged["selected_checkpoint_sha256"]
    required = {
        "adapter_model.safetensors",
        "adapter_config.json",
        "trainer_state.json",
        "lifemate-provenance.json",
    }
    if (
        set(hashes) != required
        or any(digest(checkpoint / name) != value for name, value in hashes.items())
        or merged["selected_checkpoint"] != checkpoint.name
        or merged["best_loss"] != state["best_metric"]
        or count != trained["base_parameters"]
    ):
        raise ValueError("Merged ASR differs from the heldout-selected checkpoint")
    converted = read(mlx / "download-manifest.json")["conversion"]
    if (
        converted["status"] != "completed"
        or converted["source_run_sha256"] != digest(fp16 / "run.json")
        or converted["source_sha256"] != merged["files_sha256"]
        or converted["adapter_sha256"] != merged["adapter_sha256"]
        or converted["output_tensor_elements"] != count
    ):
        raise ValueError("MLX ASR conversion differs from the verified FP16 export")
    verify_files(mlx, converted["output_sha256"])
    actual = audit(mlx)
    control_quant = audit(Path("models/qwen3-asr-0.6b-8bit"))["quantization"]
    llm = audit(Path("models/qwen3.5-4b-4bit"))
    total = (
        actual["conservative_elements_including_auxiliary"]
        + llm["conservative_elements_including_auxiliary"]
    )
    if (
        actual["quantization"] != control_quant
        or control_quant["bits"] != 8
        or actual["unpacked_weight_and_other_elements"] != count
        or llm["conservative_elements_including_auxiliary"] >= 5_000_000_000
        or total >= 6_000_000_000
    ):
        raise ValueError("ASR control quantization or total tensor budget mismatch")
    summary, meta = read(evaluation / "summary.json"), read(evaluation / "run.json")
    control = read(control_summary)
    reference = read(control["run_json"])
    quality = quality_gate(summary, meta, control, reference)
    identity = meta["identity"]
    canonical = read("outputs/dev-ab.json")["partitions"]["dev-A"]
    if (
        set(identity["ids"]) != set(canonical)
        or identity["model"] != str(fp16)
        or identity["export_sha256"] != digest(fp16 / "run.json")
        or identity["files_sha256"] != merged["files_sha256"]
        or identity["parameters"] != count
        or summary["run_json"] != str(evaluation / "run.json")
    ):
        raise ValueError("CPU evaluation does not bind this model and dev-A selection")
    return {
        "id": ident,
        "kind": "asr",
        "base": "qwen3-asr",
        "base_model": merged["base_model"],
        "base_revision": merged["base_revision"],
        "train_run": train_run,
        "training_run_sha256": digest(training / "run.json"),
        "selected_checkpoint": checkpoint.name,
        "heldout_loss": state["best_metric"],
        "mlx_8bit": str(mlx),
        "fp16_merged": str(fp16),
        "sha256": {
            "mlx_8bit": converted["output_sha256"],
            "fp16_merged": merged["files_sha256"],
            "mlx_manifest": digest(mlx / "download-manifest.json"),
            "fp16_run": digest(fp16 / "run.json"),
            "cpu_summary": digest(evaluation / "summary.json"),
            "cpu_run": digest(evaluation / "run.json"),
            "control_summary": digest(control_summary),
        },
        "asr_parameters": count,
        "combined_parameters_including_quantization_auxiliary": total,
        "quality_filter": quality,
        "evaluation": str(evaluation),
        "control_summary": str(control_summary),
        "ready_at": now(),
        "evaluated_by_A": None,
        "quality_claim": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--train-run", required=True)
    for field in ("fp16", "mlx", "evaluation"):
        parser.add_argument("--" + field, type=Path, required=True)
    parser.add_argument(
        "--control-summary",
        type=Path,
        default=Path("outputs/v6-asr-ft-8bit-dev-a-01/summary.json"),
    )
    args = parser.parse_args()
    candidate = asr_candidate(
        args.id,
        args.train_run,
        args.fp16,
        args.mlx,
        args.evaluation,
        args.control_summary,
    )
    added = register(Path("outputs/handoff/models.json"), candidate)
    print(json.dumps({"id": args.id, "added": added, "quality_claim": False}))
