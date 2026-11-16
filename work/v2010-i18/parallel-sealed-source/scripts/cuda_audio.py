"""Private dev-A live audio evaluation with pinned local models and hard watchdog."""

import argparse
import hashlib
import json
import math
import os
import re
import statistics
from pathlib import Path

from count_model_tensors import read_headers
from cuda_latency import digest, verify_bundle, write_new
from submission_runtime import (
    CudaSubmissionSample,
    HardWatchdog,
    run_guarded_samples,
)


def verify_merged_checkpoint(path, expected, *, asr):
    """Accept only a pinned CPU export whose merged bytes and counts still match."""
    record = json.loads((path / "run.json").read_text())
    epoch_export = "epoch_checkpoint_sha256" in record
    if (
        record.get("status") != "export-complete"
        or record.get("base_model") != expected["repo_id"]
        or record.get("base_revision") != expected["revision"]
        or record.get("merged_layers_verified", 0) <= 0
    ):
        raise ValueError("Merged checkpoint lacks pinned layer-verified provenance")
    if epoch_export:
        # v15/v16 selects complete epochs on frozen panels, never by best loss.
        # The package manifest binds this unchanged record to the scored export.
        layers = record.get("merged_layer_sha256", {})
        if not isinstance(layers, dict):
            raise ValueError("Epoch export requires a layer hash mapping")
        hashes = [record.get(k) for k in ("bundle_sha256", "epoch_checkpoint_sha256")]
        hashes.extend(layers.values())
        count = record.get("saved_tensor_elements")
        total = record.get("combined_with_declared_asr")
        if (
            asr
            or type(record.get("epoch")) is not int
            or record["epoch"] not in (1, 2)
            or not isinstance(record.get("train_id"), str)
            or not record["train_id"]
            or record.get("retrieval") not in {"mmr_quota", "none"}
            or record["merged_layers_verified"] != 248
            or len(layers) != 248
            or any(
                not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h)
                for h in hashes
            )
            or type(count) is not int
            or not 0 < count < 5_000_000_000
            or type(total) is not int
            or not count < total < 6_000_000_000
        ):
            raise ValueError("Epoch export lacks complete checkpoint/layer provenance")
    elif not isinstance(record.get("best_loss"), (int, float)) or not math.isfinite(
        record["best_loss"]
    ):
        raise ValueError("Merged checkpoint lacks pinned layer-verified provenance")
    if asr:
        if not record.get("training_completed") or not record.get("adapter_sha256"):
            raise ValueError("Merged ASR requires its completed training audit")
    elif not epoch_export and (
        not record.get("checkpoint_sha256") or not record.get("merged_layer_sha256")
    ):
        raise ValueError("Merged LLM requires its selected adapter and layer audit")
    expected_files = record["files_sha256"]
    actual = {
        p.name
        for p in path.iterdir()
        if p.is_file() and p.name not in {"run.json", "download-manifest.json"}
    }
    if actual != set(expected_files) or any(
        Path(name).name != name or digest(path / name) != value
        for name, value in expected_files.items()
    ):
        raise ValueError("Merged checkpoint bytes differ from its export")
    manifest = path / "download-manifest.json"
    if epoch_export and not manifest.is_file():
        raise ValueError("Epoch export requires its original download record")
    if manifest.exists():
        info = json.loads(manifest.read_text())
        if (
            info.get("conversion") != record
            or info.get("repo_id") != expected["repo_id"]
            or info.get("revision") != expected["revision"]
        ):
            raise ValueError("Merged checkpoint download/export records differ")
    headers, _ = read_headers(path)
    count = sum(math.prod(v["shape"]) for v in headers.values())
    if (
        not headers
        or any(v["dtype"] != "F16" for v in headers.values())
        or count
        != record["saved_tensor_elements" if epoch_export else "base_parameters"]
        or count > expected["base_parameter_count"]
        or (not asr and count != record["saved_tensor_elements"])
    ):
        raise ValueError("Merged FP16 tensor count differs from the audited export")
    return {
        "manifest": {
            "repo_id": record["base_model"],
            "revision": record["base_revision"],
            "conversion": record,
        },
        "tensor_elements_conservative": count,
        "files_sha256": {
            str(p.relative_to(path)): digest(p)
            for p in sorted(path.rglob("*"))
            if p.is_file() and ".cache" not in p.parts
        },
    }


def verify_checkpoint(path, expected, *, converted=False):
    path = Path(path)
    if (path / "run.json").exists():
        return verify_merged_checkpoint(path, expected, asr=converted)
    info = json.loads((path / "download-manifest.json").read_text())
    if any(info.get(k) != expected[k] for k in ("repo_id", "revision")):
        raise ValueError("Model checkpoint does not match the bundle pin")
    if converted:
        if info.get(
            "conversion"
        ) != "original-ASR-to-native-Transformers-v1" or not info.get(
            "byte_preservation", {}
        ).get("tied_values_equal"):
            raise ValueError(
                "ASR requires the verified lossless original-checkpoint port"
            )
        for name, value in info["files_sha256"].items():
            target = (path / name).resolve()
            if not target.is_relative_to(path.resolve()) or digest(target) != value:
                raise ValueError("Converted ASR file changed")
    headers, _ = read_headers(path)
    count = sum(math.prod(v["shape"]) for v in headers.values())
    if count != expected["base_parameter_count"]:
        raise ValueError(
            "Actual checkpoint tensor count differs from the audited bound"
        )
    return {
        "manifest": info,
        "tensor_elements_conservative": count,
        "files_sha256": {
            str(p.relative_to(path)): digest(p)
            for p in sorted(path.rglob("*"))
            if p.is_file() and ".cache" not in p.parts
        },
    }


class CudaAudioSample(CudaSubmissionSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.prepare_language_model(settings)
        from lifemate.asr import TransformersASR

        self.asr = TransformersASR(
            settings["asr_model"],
            language="Vietnamese",
            precision=settings.get("cuda_dtype", "auto"),
        )
        if any(p.device.type != "cuda" for p in self.asr.model.parameters()):
            raise RuntimeError("ASR CPU/disk offload is not a CUDA measurement")
        self.asr_count = sum(p.numel() for p in self.asr.model.parameters())
        if self.tensor_count + self.asr_count >= 6_000_000_000:
            raise ValueError("Combined real inference parameters must be below 6B")
        self.reset_memory_peak = self.backend.start_sample
        # The controller starts after ASR. Preserve its memory peak as well.
        self.backend.start_sample = lambda: None

    def prepare_language_model(self, settings):
        """Finish any LLM transformation before ASR consumes CUDA memory."""

    def __call__(self, row, publish):
        from lifemate.pipeline import run_sample

        self.reset_memory_peak()
        env = self.sample_environment(row["id"], publish)
        config = {k: v for k, v in self.config.items() if k != "context_limit"}
        prediction, trace, _ = run_sample(
            row,
            getattr(self, "split", "train"),
            self.root,
            self.catalog,
            env,
            self.backend,
            asr=self.asr,
            **config,
        )
        trace.update(
            actual_llm_parameters=self.tensor_count,
            actual_asr_parameters=self.asr_count,
        )
        return {"prediction": prediction, "trace": trace}


def summarize_audio(predictions, traces, ids):
    if (
        not ids
        or [p["id"] for p in predictions] != ids
        or [t["id"] for t in traces] != ids
    ):
        raise ValueError("Complete matching predictions and traces are required")
    times = sorted(t["elapsed_seconds"] for t in traces)
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError("Invalid sample latency")
    timeouts = sum(bool(t.get("timed_out")) for t in traces)
    p95 = times[math.ceil(0.95 * len(times)) - 1]
    watchdog = all(
        t.get("watchdog_seconds") == 30
        and t.get("watchdog_kind") == "spawn-process-sigkill"
        for t in traces
    )
    counts = sorted(
        {
            (t["actual_llm_parameters"], t["actual_asr_parameters"])
            for t in traces
            if "actual_llm_parameters" in t and "actual_asr_parameters" in t
        }
    )
    peaks = [(t.get("memory") or {}).get("cuda_peak_allocated_gib") for t in traces]
    observed_peaks = [v for v in peaks if v is not None]
    return {
        "samples": len(ids),
        "input_mode": "live-audio",
        "platform": "kaggle",
        "p50_seconds": statistics.median(times),
        "p95_seconds": p95,
        "max_seconds": max(times),
        "timeouts": timeouts,
        "execution_errors": sum(bool(t.get("execution_error")) for t in traces),
        "watchdog_seconds": 30 if watchdog else None,
        "watchdog_firings": sum(bool(t.get("watchdog_fired")) for t in traces),
        "uncertain_tool_calls": sum(
            t.get("pending_tool_call") is not None for t in traces
        ),
        "observed_parameter_pairs": counts,
        "cuda_peak_allocated_gib": max(peaks)
        if all(v is not None for v in peaks)
        else None,
        "cuda_peak_observed_gib": max(observed_peaks) if observed_peaks else None,
        "cuda_peak_observed_samples": len(observed_peaks),
        "latency_thresholds_met": watchdog
        and p95 <= 25
        and timeouts / len(ids) <= 0.02,
        "g5_passed": False,
        "limitations": [
            "ASR and all history audio included inside watchdog; load/reload measured separately",
            "No quality score or validation decision; import predictions locally for scoring",
            "No parity claim across gold and live audio; CUDA type must be reported",
            "Unit tests do not establish CUDA execution or quality",
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--asr-model", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    bundle_dir = args.bundle.resolve()
    bundle, ids = verify_bundle(bundle_dir, audio=True)
    model = verify_checkpoint(args.model, bundle["model"])
    asr = verify_checkpoint(args.asr_model, bundle["asr"], converted=True)
    llm_count, asr_count = (x["tensor_elements_conservative"] for x in (model, asr))
    if llm_count >= 5_000_000_000 or llm_count + asr_count >= 6_000_000_000:
        raise ValueError("Conservative real tensor budget exceeded")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    import torch

    from lifemate.data import read_jsonl
    from lifemate.run_io import RunStore, timestamp

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Expose exactly one CUDA GPU")
    device = {
        "gpu_name": torch.cuda.get_device_name(0),
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "dtype": "bfloat16" if torch.cuda.is_bf16_supported() else "float16",
    }
    config = bundle["config"]
    if config["timeout"] != 30 or bundle["watchdog"] != {
        "seconds": 30,
        "kind": "spawn-process-sigkill",
    }:
        raise ValueError("Audio requires the fixed 30-second process watchdog")
    provenance = {
        "bundle_sha256": digest(bundle_dir / "bundle.json"),
        "runner_sha256": digest(__file__),
        "device": device,
        "model": model,
        "asr": asr,
        "config": config,
    }
    output = args.output.resolve()
    summary = output.with_suffix(".cuda-summary.json")
    if summary.exists():
        raise ValueError("Completed run exists; do not rerun")
    metadata = {
        "mode": "live-audio-train-diagnostic",
        "config": provenance,
        "source_sha256": bundle["files_sha256"],
        "models": {"llm": model, "asr": asr},
        "dataset_sha256": digest(bundle_dir / "data/train/train.jsonl"),
        "manifest_sha256": digest(bundle_dir / "dev-a.json"),
        "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "transcripts_sha256": None,
        "samples": len(ids),
    }
    rows = read_jsonl(bundle_dir / "data/train/train.jsonl")
    worker = HardWatchdog(
        CudaAudioSample,
        {
            "root": str(bundle_dir / "data"),
            "model": str(args.model.resolve()),
            "asr_model": str(args.asr_model.resolve()),
            "config": config,
            "initial_state_hashes": bundle.get("initial_state_hashes"),
        },
    )
    with RunStore(output, metadata, ids, resume=args.resume) as store:
        run_guarded_samples(rows, store, worker, output.with_suffix(".watchdog"))
        store.update_metadata(
            {
                "status": "complete",
                "completed_at": timestamp(),
                "model_load_seconds": store.meta.get("model_load_seconds", [])
                + worker.load_seconds,
            }
        )
    predictions = read_jsonl(output)
    traces = read_jsonl(output.with_suffix(".traces.jsonl"))
    report = summarize_audio(predictions, traces, ids)
    report.update(device)
    report.update(
        provenance=provenance, conservative_tensor_total=llm_count + asr_count
    )
    write_new(summary, report)
    print(
        json.dumps(
            {
                "summary": str(summary),
                "p95_seconds": report["p95_seconds"],
                "timeouts": report["timeouts"],
                "g5_passed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
