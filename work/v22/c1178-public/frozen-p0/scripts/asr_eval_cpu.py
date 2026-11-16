"""Evaluate the completed ASR merge on the explicitly authorized CPU-only lane."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import time
from pathlib import Path

from asr_eval import digest, prepare_run, transcribe_sample
from asr_slot_audit import check_selection
from audio_gap import asr_measurements
from autopilot_state import locked, now, update_state
from convert_finetuned_asr_mlx import verify_merged
from launch_job import active, process_identity

from lifemate.asr import TransformersASR, audio_path, audio_references
from lifemate.data import select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


class CPUASR(TransformersASR):
    def __init__(self, model_path, expected_parameters, threads=2):
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        if threads not in {1, 2}:
            raise ValueError("CPU ASR is limited to one or two threads")
        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        torch.manual_seed(2026)
        self.processor = AutoProcessor.from_pretrained(
            model_path, local_files_only=True, trust_remote_code=False
        )
        self.model = AutoModelForMultimodalLM.from_pretrained(
            model_path,
            device_map="cpu",
            dtype=torch.float32,
            attn_implementation="sdpa",
            local_files_only=True,
            trust_remote_code=False,
        ).eval()
        parameters = list(self.model.parameters())
        if any(p.device.type != "cpu" for p in parameters):
            raise ValueError("CPU lane must never use MPS or CUDA")
        if sum(p.numel() for p in parameters) != expected_parameters:
            raise ValueError("Loaded ASR parameter count differs from export")
        self.language, self.max_tokens = "Vietnamese", 256

    def transcribe(self, path, context=""):
        if context:
            raise ValueError("Fine-tuned ASR CPU evaluation uses no context")
        return super().transcribe(path)


def register(state, run_id, command, output):
    if any(active(job) for job in state.get("cpu_jobs", [])):
        raise ValueError("A CPU ASR job is already active")
    job = {
        "id": run_id,
        "pid": os.getpid(),
        "identity": process_identity(os.getpid()),
        "command": command,
        "output": str(output),
        "started": now(),
        "device": "cpu",
        "purpose": "user-authorized fine-tuned ASR evaluation",
    }
    state["cpu_jobs"] = [job]
    return state


def evaluate(args):
    registry = json.loads(Path("configs/models.json").read_text())
    _, exported, count = verify_merged(
        args.model, Path("models/hf-qwen3-asr-original"), registry["qwen3-asr"]
    )
    manifest = json.loads(Path("outputs/dev-ab.json").read_text())
    original = json.loads(Path("outputs/splits.json").read_text())
    check_selection(manifest, original, "dev-A")
    rows = select_rows(args.root, "train", "outputs/dev-ab.json", "dev-A", args.limit)
    catalog = tools_from_catalog(args.root, "train")
    ids = [r["id"] for r in rows]
    import transformers

    package = Path(transformers.__file__).parent
    identity = {
        "ids": ids,
        "selection_sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
        "manifest_sha256": digest("outputs/dev-ab.json"),
        "dataset_sha256": manifest["dataset_sha256"],
        "catalog_sha256": digest(Path(args.root) / "train/train_tools_catalog.json"),
        "audio_sha256": {
            ref: digest(audio_path(args.root, "train", ref))
            for ref in sorted({ref for row in rows for ref in audio_references(row)})
        },
        "model": str(args.model),
        "export_sha256": digest(args.model / "run.json"),
        "files_sha256": exported["files_sha256"],
        "parameters": count,
        "device": "cpu",
        "dtype": "float32",
        "threads": args.threads,
        "language": "Vietnamese",
        "max_tokens": 256,
        "context": "none",
        "decoding": "greedy",
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["torch", "transformers", "numpy", "safetensors"]
        },
        "source_sha256": {
            name: digest(name)
            for name in [
                "scripts/asr_eval_cpu.py",
                "scripts/asr_eval.py",
                "scripts/audio_gap.py",
                "scripts/asr_slot_audit.py",
                "src/lifemate/asr.py",
                "src/lifemate/data.py",
            ]
        },
        "backend_sha256": {
            p.name: digest(p) for p in (package / "models/qwen3_asr").glob("*.py")
        },
    }
    output = args.output_dir
    with locked(output / "writer"):
        meta, records = prepare_run(output, identity, args.resume)
        if meta["status"] == "completed":
            print(json.dumps({"status": "already-completed", "samples": len(records)}))
            return
        tick = time.monotonic()
        backend = CPUASR(str(args.model), count, args.threads)
        meta.setdefault("load_events", []).append(
            {"at": now(), "seconds": time.monotonic() - tick}
        )
        atomic_json(output / "run.json", meta)
        for row in rows[len(records) :]:
            records.append(transcribe_sample(row, args.root, backend, catalog, "none"))
            atomic_json(output / "transcripts.json", records)
            if len(records) % 20 == 0 or len(records) == len(rows):
                print(
                    json.dumps({"completed": len(records), "samples": len(rows)}),
                    flush=True,
                )
        measurement, _, _ = asr_measurements(rows, records, catalog)
        summary = {
            "kind": "fine-tuned-ASR-CPU",
            "samples": len(rows),
            "selection_sha256": identity["selection_sha256"],
            "asr": measurement,
            "model": str(args.model),
            "parameters": count,
            "platform": "mac-cpu",
            "device": "cpu",
            "dtype": "float32",
            "run_json": str(output / "run.json"),
            "latency_gate_passed": False,
            "note": "CPU quality diagnostic; MLX precision and latency gates remain unmeasured.",
        }
        atomic_json(output / "summary.json", summary)
        meta.update(
            status="completed", completed_at=now(), completed_samples=len(records)
        )
        atomic_json(output / "run.json", meta)
        print(
            json.dumps(
                {
                    "status": "completed",
                    "samples": len(records),
                    "cer": measurement["surface"]["unique_audio"]["cer"],
                }
            ),
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--id", required=True)
    p.add_argument("--state", default="outputs/autopilot-state.json")
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument(
        "--model", type=Path, default=Path("models/p2-asr-ft-396-fp16-v5-02")
    )
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--limit", choices=[2], type=int)
    p.add_argument("--threads", choices=[1, 2], type=int, default=2)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    if (
        args.model.is_absolute()
        or args.output_dir.is_absolute()
        or not args.output_dir.resolve().is_relative_to(Path("outputs").resolve())
    ):
        p.error("Use repository-relative model and outputs paths")
    import sys

    with locked(Path(args.state).with_name("cpu-asr-job")):
        update_state(
            args.state, lambda s: register(s, args.id, sys.argv, args.output_dir)
        )
        code = 1
        try:
            evaluate(args)
            code = 0
        finally:

            def finish(s):
                s["cpu_jobs"] = [j for j in s.get("cpu_jobs", []) if j["id"] != args.id]
                s["last_cpu_job"] = {
                    "id": args.id,
                    "returncode": code,
                    "ended": now(),
                    "output": str(args.output_dir),
                }
                return s

            update_state(args.state, finish)


if __name__ == "__main__":
    main()
