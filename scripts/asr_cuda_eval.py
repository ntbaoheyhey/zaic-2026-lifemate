"""CUDA ASR-only inference on audio requests; score labels separately on the host."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import time
from pathlib import Path

from audio_gap import asr_measurements
from cuda_audio import verify_checkpoint
from kaggle_inputs import verify_files

from lifemate.asr import TransformersASR, audio_references
from lifemate.data import select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def audio_requests(rows):
    """Explicitly project only IDs and audio paths, including history audio."""
    requests = [{"id": row["id"], "audio": audio_references(row)} for row in rows]
    if not requests or len({r["id"] for r in requests}) != len(requests):
        raise ValueError("ASR requests require unique source IDs")
    return requests


def verified_requests(bundle, limit=None):
    bundle = Path(bundle)
    manifest = verify_files(bundle, "manifest.json")
    if manifest["kind"] != "cuda-asr-eval-v1" or manifest["partition"] not in {
        "train-heldout",
        "dev-A",
    }:
        raise ValueError("Only original-train heldout and dev-A ASR are allowed")
    requests = json.loads((bundle / "requests.json").read_text())
    if (
        not requests
        or any(set(r) != {"id", "audio"} for r in requests)
        or [r["id"] for r in requests] != manifest["ids"]
        or len(set(manifest["ids"])) != len(requests)
    ):
        raise ValueError("Requests must contain only ordered IDs and audio paths")
    files = {"requests.json"}
    for row in requests:
        if not row["audio"] or len(set(row["audio"])) != len(row["audio"]):
            raise ValueError("Audio references must be nonempty and unique per source")
        for ref in row["audio"]:
            path = (bundle / ref).resolve()
            if (
                not path.is_relative_to((bundle / "audio").resolve())
                or path.suffix != ".wav"
            ):
                raise ValueError("Audio path must remain inside the bundle")
            files.add(ref)
    if files != set(manifest["files_sha256"]):
        raise ValueError("Unexpected files in audio-only evaluation input")
    if limit not in {None, 2}:
        raise ValueError("Only a separate two-source smoke or the full set is allowed")
    return manifest, requests[:limit]


def verified_adapter(training_result, model_manifest, data_manifest):
    root = Path(training_result)
    summary = json.loads((root / "summary.json").read_text())
    record = json.loads((root / "run.json").read_text())
    if summary["status"] != "complete" or record["status"] != "complete":
        raise ValueError("ASR quality evaluation requires completed training")
    provenance = record["provenance"]
    if (
        provenance["model_manifest_sha256"] != model_manifest
        or provenance["data_manifest_sha256"] != data_manifest
    ):
        raise ValueError("Adapter base or original-train data provenance differs")
    adapter = root / "adapter"
    files = {p.name: digest(p) for p in adapter.iterdir() if p.is_file()}
    if not {"adapter_config.json", "adapter_model.safetensors"} <= files.keys():
        raise ValueError("Completed ASR adapter is missing weights or configuration")
    config = json.loads((adapter / "adapter_config.json").read_text())
    if (
        config["r"] != provenance["config"]["rank"]
        or config["lora_alpha"] != provenance["config"]["alpha"]
        or not adapter_targets_match(config["target_modules"], record["modules"])
        or config.get("bias") != "none"
    ):
        raise ValueError("Adapter configuration differs from completed training")
    return {
        "summary_sha256": digest(root / "summary.json"),
        "run_sha256": digest(root / "run.json"),
        "files_sha256": files,
        "base_parameters": summary["base_parameters"],
        "adapter_parameters": summary["adapter_parameters"],
    }


def equivalent_base_manifest(model, evidence):
    """Bridge a historical manifest only through an audited byte-identical base.

    JSON ordering and download metadata may differ. Model files, converter,
    revision and tensor payload must equal the base used by the saved export.
    The caller's input manifest must pin both evidence files.
    """
    reference_path = evidence / "download-manifest.json"
    reference = json.loads(reference_path.read_text())
    exported = json.loads((evidence / "export.json").read_text())
    actual = json.loads((model / "download-manifest.json").read_text())
    if (
        exported.get("status") != "export-complete"
        or exported.get("training_completed") is not True
        or exported["local_equivalent_base_manifest_sha256"] != digest(reference_path)
        or exported["base_model"] != reference["repo_id"]
        or exported["base_revision"] != reference["revision"]
        or exported["native_converter_sha256"] != reference["converter_sha256"]
        or exported["source_tensor_sha256"]
        != reference["source_sha256"]["model.safetensors"]
    ):
        raise ValueError("Historical base equivalence evidence changed")
    for key in (
        "repo_id",
        "revision",
        "conversion",
        "converter_sha256",
        "files_sha256",
        "tensor_elements_conservative",
        "byte_preservation",
    ):
        if actual.get(key) != reference[key]:
            raise ValueError(
                "Regenerated base differs from the audited equivalent base"
            )
    if actual["source_sha256"]["model.safetensors"] != exported["source_tensor_sha256"]:
        raise ValueError("Original source tensor identity changed")
    for name, expected in reference["files_sha256"].items():
        path = (model / name).resolve()
        if not path.is_relative_to(model.resolve()) or digest(path) != expected:
            raise ValueError("Equivalent base file bytes changed")
    return exported["training_model_manifest_sha256"]


def adapter_targets_match(targets, modules):
    """PEFT saves compact suffixes; require exact coverage of the audited modules."""
    if not isinstance(targets, list) or not targets or not modules:
        return False
    matched = {
        target: {
            name for name in modules if name == target or name.endswith("." + target)
        }
        for target in targets
    }
    return all(matched.values()) and set.union(*matched.values()) == set(modules)


def transcribe_request(request, bundle, backend):
    segments = []
    started = time.monotonic()
    for ref in request["audio"]:
        tick = time.monotonic()
        text = backend.transcribe(Path(bundle) / ref)
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty ASR output; no gold fallback")
        segments.append(
            {"audio": ref, "text": text, "elapsed_seconds": time.monotonic() - tick}
        )
    return {
        "id": request["id"],
        "asr_segments": segments,
        "asr_seconds": time.monotonic() - started,
    }


def paired_filter(control, candidate, control_run, candidate_run):
    old, new = control_run["identity"], candidate_run["identity"]
    comparable = (
        "input_manifest_sha256",
        "ids",
        "partition",
        "base",
        "gpu",
        "dtype",
        "torch",
        "packages",
        "source_sha256",
        "backend_sha256",
        "settings",
        "smoke",
    )
    if (
        any(old[k] != new[k] for k in comparable)
        or old["adapter"] is not None
        or new["adapter"] is None
        or old["smoke"]
        or control_run["status"] != "complete"
        or candidate_run["status"] != "complete"
        or control["selection_sha256"] != candidate["selection_sha256"]
        or control["samples"] != candidate["samples"]
    ):
        raise ValueError(
            "ASR comparison must change only the adapter on matching complete CUDA runs"
        )
    old, new = control["asr"], candidate["asr"]
    names = "name-or-other-text"
    old_recall = old["slots"].get(names, {}).get("recall_gold_present")
    new_recall = new["slots"].get(names, {}).get("recall_gold_present")
    checks = {
        "cer_reduced": new["surface"]["unique_audio"]["cer"]
        < old["surface"]["unique_audio"]["cer"],
        "name_recall_increased": old_recall is not None
        and new_recall is not None
        and new_recall > old_recall,
        "p95_guard": new["timing"]["per_sample_p95_seconds"]
        <= old["timing"]["per_sample_p95_seconds"] + 1,
        "all_turns_observed": not old["missing_turns"] and not new["missing_turns"],
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "agent_audio_still_required": True,
    }


def infer(args):
    manifest, requests = verified_requests(args.bundle, 2 if args.smoke else None)
    if args.output.exists():
        raise ValueError("Use a fresh evaluation output; never replay failed samples")
    registry = json.loads(args.registry.read_text())
    pin = registry["qwen3-asr"]
    expected = {
        "repo_id": pin["base_model"],
        "revision": pin["base_revision"],
        "base_parameter_count": pin["base_parameter_count"],
    }
    base = verify_checkpoint(args.model, expected, converted=True)
    model_manifest = digest(args.model / "download-manifest.json")
    equivalence = getattr(args, "base_equivalence", None)
    if equivalence:
        model_manifest = equivalent_base_manifest(args.model, equivalence)
    adapter = (
        verified_adapter(
            args.training_result,
            model_manifest,
            manifest["training_manifest_sha256"],
        )
        if args.training_result
        else None
    )
    if equivalence and adapter:
        adapter["base_equivalence_sha256"] = {
            name: digest(equivalence / name)
            for name in ("download-manifest.json", "export.json")
        }
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    import torch

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("ASR inference requires exactly one visible CUDA GPU")
    backend = TransformersASR(args.model, language="Vietnamese", max_tokens=256)
    base_count = sum(p.numel() for p in backend.model.parameters())
    if adapter:
        from peft import PeftModel

        backend.model = PeftModel.from_pretrained(
            backend.model, args.training_result / "adapter", is_trainable=False
        ).eval()
    count = sum(p.numel() for p in backend.model.parameters())
    if adapter and (
        base_count != adapter["base_parameters"]
        or count - base_count != adapter["adapter_parameters"]
    ):
        raise ValueError("Actual adapter/base tensor counts differ from training")
    if count + registry["qwen3.5-4b"]["base_parameter_count"] >= 6_000_000_000:
        raise ValueError("Combined inference tensor budget exceeded")
    if any(p.device.type != "cuda" for p in backend.model.parameters()):
        raise ValueError("CPU offload invalidates the CUDA comparison")
    backend.model.config.use_cache = True
    identity = {
        "input_manifest_sha256": digest(args.bundle / "manifest.json"),
        "ids": [r["id"] for r in requests],
        "partition": manifest["partition"],
        "base": base,
        "adapter": adapter,
        "gpu": torch.cuda.get_device_name(0),
        "dtype": str(backend.model.dtype),
        "actual_parameters": count,
        "torch": torch.__version__,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("transformers", "peft", "accelerate", "tokenizers")
        },
        "source_sha256": digest(__file__),
        "backend_sha256": digest(Path(__file__).parents[1] / "src/lifemate/asr.py"),
        "settings": {"language": "Vietnamese", "max_tokens": 256, "context": "none"},
        "smoke": args.smoke,
    }
    args.output.mkdir(parents=True)
    record = {"identity": identity, "status": "running", "completed": 0}
    atomic_json(args.output / "run.json", record)
    torch.cuda.reset_peak_memory_stats()
    with (args.output / "transcripts.jsonl").open("x") as handle:
        for request in requests:
            result = transcribe_request(request, args.bundle, backend)
            torch.cuda.synchronize()
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
            handle.flush()
            record["completed"] += 1
            atomic_json(args.output / "run.json", record)
    peak = torch.cuda.max_memory_allocated() / 2**30
    if not math.isfinite(peak):
        raise ValueError("Invalid CUDA peak memory")
    record.update(status="complete", peak_gib=peak)
    atomic_json(args.output / "run.json", record)
    print(
        json.dumps(
            {"completed": len(requests), "peak_gib": peak, "quality_gate": False}
        )
    )


def score(args):
    manifest, requests = verified_requests(args.bundle)
    record = json.loads((args.output / "run.json").read_text())
    identity = record["identity"]
    if (
        record["status"] != "complete"
        or identity["smoke"]
        or identity["input_manifest_sha256"] != digest(args.bundle / "manifest.json")
        or identity["ids"] != manifest["ids"]
    ):
        raise ValueError("Quality scoring requires the complete matching evaluation")
    original = Path("outputs/splits.json")
    if digest(original) != manifest["original_manifest_sha256"]:
        raise ValueError("Original split provenance changed")
    if digest(Path(args.root) / "train/train.jsonl") != manifest["dataset_sha256"]:
        raise ValueError("Host dataset changed after input preparation")
    if (
        digest(args.training_data / "manifest.json")
        != manifest["training_manifest_sha256"]
    ):
        raise ValueError("Frozen training data provenance changed")
    if manifest["partition"] == "train-heldout":
        source_ids = json.loads(
            (args.training_data / "source-partitions.json").read_text()
        )["train-heldout"]
        if source_ids != manifest["ids"]:
            raise ValueError("Scoring must use exactly the frozen heldout source IDs")
    partition = "train" if manifest["partition"] == "train-heldout" else "dev-A"
    selection = original if partition == "train" else Path("outputs/dev-ab.json")
    rows = {r["id"]: r for r in select_rows(args.root, "train", selection, partition)}
    selected = [rows[r["id"]] for r in requests]
    if audio_requests(selected) != requests:
        raise ValueError("Host source IDs/audio differ from inference requests")
    transcripts = [
        json.loads(line)
        for line in (args.output / "transcripts.jsonl").read_text().splitlines()
    ]
    measurement, _, _ = asr_measurements(
        selected, transcripts, tools_from_catalog(args.root, "train")
    )
    summary = {
        "platform": "kaggle",
        "kind": "asr-only",
        "partition": manifest["partition"],
        "samples": len(selected),
        "selection_sha256": hashlib.sha256(
            json.dumps(manifest["ids"]).encode()
        ).hexdigest(),
        "asr": measurement,
        "run_json": str(args.output / "run.json"),
        "quality_gate_passed": False,
    }
    if args.control:
        summary["asr_filter"] = paired_filter(
            json.loads((args.control / "summary.json").read_text()),
            summary,
            json.loads((args.control / "run.json").read_text()),
            record,
        )
    if (args.output / "summary.json").exists():
        raise ValueError("Preserve the previous summary")
    atomic_json(args.output / "summary.json", summary)
    print(
        json.dumps({"samples": len(selected), **measurement["surface"]["unique_audio"]})
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("infer", "score"))
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--training-result", type=Path)
    parser.add_argument("--base-equivalence", type=Path)
    parser.add_argument("--training-data", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    parser.add_argument("--root", default=os.getenv("LIFEMATE_DATA_ROOT"))
    parser.add_argument("--smoke", action="store_true")
    arguments = parser.parse_args()
    if arguments.action == "infer" and arguments.model is None:
        parser.error("Inference requires --model")
    if arguments.action == "score" and (
        not arguments.root or not arguments.training_data
    ):
        parser.error("Host scoring requires a data root and --training-data")
    (infer if arguments.action == "infer" else score)(arguments)
