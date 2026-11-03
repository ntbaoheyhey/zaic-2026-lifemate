"""Isolated, pinned Whisper research on the canonical dev-A ASR evaluator."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import time
from pathlib import Path

from asr_eval import asr_gate, digest, prepare_run, transcribe_sample
from asr_slot_audit import check_selection
from audio_gap import asr_measurements
from autopilot_state import locked, now
from count_model_tensors import read_headers
from launch_job import active

from lifemate.asr import audio_path, audio_references
from lifemate.data import select_rows, tools_from_catalog
from lifemate.run_io import atomic_json

PINS = {
    "openai/whisper-large-v3-turbo": "41f01f3fe87f28c78e2fbf8b568835947dd65ed9",
    "vinai/PhoWhisper-medium": "55a7e3eb6c906de891f8f06a107754427dd3be79",
}


def require_model_slot(state, supervisor_state, worker_pid):
    """Require the shared reservation and a live detached supervisor."""
    reservations = state.get("reservations", [])
    if not any(
        r.get("id") == "model-research-asr" and r.get("status") == "active"
        for r in reservations
    ):
        raise ValueError("Research reservation must be active before inference")
    if any(
        r.get("status") == "active" and r.get("id") != "model-research-asr"
        for r in reservations
    ):
        raise ValueError("Another reservation owns the Mac model slot")
    if state.get("user_paused") or state.get("p2_v5", {}).get("user_paused"):
        raise ValueError("User paused model work")
    if any(active(job) for job in state.get("running_jobs", [])):
        raise ValueError("Another recorded model job is alive")
    if not any(
        job.get("worker_pid") == worker_pid and active(job)
        for job in supervisor_state.get("running_jobs", [])
    ):
        raise ValueError("Use launch_job with outputs/model-research-state.json")


def require_v6_model_slot(state, worker_pid):
    """B2 runs under the shared supervisor without claiming another chat's slot."""
    if state.get("user_paused") or state.get("p2_v5", {}).get("user_paused"):
        raise ValueError("User paused model work")
    if any(r.get("status") == "active" for r in state.get("reservations", [])):
        raise ValueError("An active reservation owns the Mac model slot")
    jobs = [job for job in state.get("running_jobs", []) if active(job)]
    if len(jobs) != 1 or jobs[0].get("worker_pid") != worker_pid:
        raise ValueError("Use the shared launch_job supervisor for B2")


def b2_comparison(control, finetuned, candidate):
    """Recommend further approval only; these metrics never promote a model."""
    filters = {
        "control": asr_gate(control, candidate),
        "finetuned": asr_gate(finetuned, candidate),
    }
    old, new = finetuned["asr"], candidate["asr"]
    cer_gain = (
        old["surface"]["unique_audio"]["cer"] - new["surface"]["unique_audio"]["cer"]
    ) * 100
    key = "name-or-other-text"
    old_recall = old["slots"][key]["recall_gold_present"]
    new_recall = new["slots"][key]["recall_gold_present"]
    checks = {
        "cer_gain_at_least_2pp": cer_gain >= 2
        or math.isclose(cer_gain, 2, rel_tol=0, abs_tol=1e-12),
        "name_recall_higher": old_recall is not None
        and new_recall is not None
        and new_recall > old_recall,
        "all_turns_observed": all(
            value["checks"]["all_turns_observed"] for value in filters.values()
        ),
    }
    return {
        "filters": filters,
        "cer_gain_vs_finetuned_pp": cer_gain,
        "checks": checks,
        "recommend_user_approval": all(checks.values()),
        "note": "B2 research only; config, fine-tune and agent audio need user approval.",
    }


def load_finetuned_summary(path, control):
    """Require a completed, comparable B run before any B2 model load."""
    path = Path(path)
    if path.is_absolute() or not path.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        raise ValueError("B summary must be a repository-relative output")
    summary = json.loads(path.read_text())
    asr_gate(control, summary)
    run_path = Path(summary["run_json"])
    if run_path.is_absolute() or not run_path.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        raise ValueError("B provenance must be a repository-relative output")
    run = json.loads(run_path.read_text())
    if run.get("status") != "completed" or run.get("completed_samples") != 152:
        raise ValueError("Task B ASR measurement must be completed first")
    return summary


def research_path(value):
    path = Path(value)
    if path.is_absolute() or not path.resolve().is_relative_to(
        Path("outputs/model-research").resolve()
    ):
        raise ValueError("Research artifacts must stay under outputs/model-research")
    return path


def model_identity(directory):
    directory = research_path(directory)
    manifest = json.loads((directory / "download-manifest.json").read_text())
    if PINS.get(manifest.get("repo_id")) != manifest.get("revision"):
        raise ValueError("Unknown research checkpoint or revision")
    required = {"config.json", "preprocessor_config.json", "tokenizer_config.json"}
    if not required <= manifest["files_sha256"].keys():
        raise ValueError("Checkpoint configuration and tokenizer must be hashed")
    if not (
        "tokenizer.json" in manifest["files_sha256"]
        or {"vocab.json", "merges.txt"} <= manifest["files_sha256"].keys()
    ):
        raise ValueError("Local tokenizer vocabulary must be hashed")
    for name, expected in manifest["files_sha256"].items():
        path = directory / name
        if not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError("Manifest path escapes checkpoint")
        if digest(path) != expected:
            raise ValueError("Checkpoint checksum mismatch")
    weights = sorted(directory.glob("*.safetensors"))
    if not weights or any(p.name not in manifest["files_sha256"] for p in weights):
        raise ValueError("Every inference weight file must be hashed")
    tensors, _ = read_headers(directory)
    count = sum(math.prod(v["shape"]) for v in tensors.values())
    if count + 4_659_865_088 >= 6_000_000_000:
        raise ValueError("Conservative combined inference budget exceeded")
    return {
        "path": str(directory),
        "manifest": manifest,
        "tensor_elements_conservative": count,
    }


class WhisperResearchASR:
    def __init__(self, directory):
        import mlx.core as mx
        from mlx_audio.stt.models.whisper.whisper import Model, ModelDimensions

        directory = Path(directory)
        config = json.loads((directory / "config.json").read_text())
        self.model = Model(ModelDimensions.from_dict(config), dtype=mx.float16)
        weights = {}
        for path in sorted(directory.glob("*.safetensors")):
            weights.update(mx.load(str(path)))
        # Keep the checkpoint's fixed encoder positions, rather than recomputing.
        position = weights["model.encoder.embed_positions.weight"]
        self.model.encoder._positional_embedding = position.astype(mx.float16)
        self.model.load_weights(list(self.model.sanitize(weights).items()), strict=True)
        self.model = Model.post_load_hook(self.model, directory)
        if self.model._processor is None:
            raise ValueError("Local Whisper tokenizer failed to load")
        mx.eval(self.model.parameters())

    def transcribe(self, path, context=""):
        if context:
            raise ValueError("Research decoding must not use text context")
        result = self.model.generate(
            str(path),
            language="vi",
            task="transcribe",
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt=None,
            return_timestamps=False,
            word_timestamps=False,
            sample_len=256,
            verbose=None,
        )
        return result.text.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--finetuned-summary",
        help="Completed task B summary; selects v6 shared supervision and B2 comparison",
    )
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if (
        os.environ.get("HF_HUB_OFFLINE") != "1"
        or os.environ.get("TRANSFORMERS_OFFLINE") != "1"
    ):
        raise ValueError("Set HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1")
    root = os.environ["LIFEMATE_DATA_ROOT"]
    output = research_path(args.output_dir)
    manifest_path = Path("outputs/dev-ab.json")
    manifest = json.loads(manifest_path.read_text())
    check_selection(
        manifest, json.loads(Path("outputs/splits.json").read_text()), "dev-A"
    )
    rows = select_rows(root, "train", str(manifest_path), "dev-A", None)
    ids = [r["id"] for r in rows]
    if len(ids) != 152 or ids != manifest["partitions"]["dev-A"]:
        raise ValueError("Research requires exactly the ordered 152 dev-A IDs")
    catalog = tools_from_catalog(root, "train")
    control_path = "outputs/m2-control-asr-v5-01/summary.json"
    control = json.loads(Path(control_path).read_text())
    finetuned = (
        load_finetuned_summary(args.finetuned_summary, control)
        if args.finetuned_summary
        else None
    )
    source_paths = [
        "scripts/model_research_asr.py",
        "scripts/asr_eval.py",
        "scripts/asr_slot_audit.py",
        "scripts/audio_gap.py",
        "src/lifemate/asr.py",
        "src/lifemate/data.py",
    ]
    distribution = importlib.metadata.distribution("mlx-audio")
    backend_paths = distribution.locate_file("mlx_audio/stt/models/whisper")
    identity = {
        "ids": ids,
        "selection_sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
        "model": model_identity(args.model),
        "manifest_sha256": digest(manifest_path),
        "splits_sha256": digest("outputs/splits.json"),
        "dataset_sha256": digest(Path(root) / "train/train.jsonl"),
        "catalog_sha256": digest(Path(root) / "train/train_tools_catalog.json"),
        "audio_sha256": {
            ref: digest(audio_path(root, "train", ref))
            for ref in sorted({ref for row in rows for ref in audio_references(row)})
        },
        "source_sha256": {s: digest(s) for s in source_paths},
        "backend_source_sha256": {
            p.name: digest(p) for p in sorted(backend_paths.glob("*.py"))
        },
        "versions": {
            n: importlib.metadata.version(n)
            for n in ["mlx", "mlx-audio", "transformers", "numpy"]
        },
        "decoding": "MLX fp16, vi, greedy, max256, no prompt/history, no timestamps",
        "control_sha256": digest(control_path),
    }
    if finetuned is not None:
        identity["finetuned_summary_sha256"] = digest(args.finetuned_summary)
        identity["finetuned_run_sha256"] = digest(finetuned["run_json"])
        identity["supervision"] = "shared-v6-B2"
    with locked(output / "writer"):
        meta, records = prepare_run(output, identity, args.resume)
        if meta["status"] == "completed":
            print(json.dumps({"status": "already-completed", "samples": len(records)}))
            return
        if len(records) < len(rows):
            state = json.loads(Path("outputs/autopilot-state.json").read_text())
            if finetuned is not None:
                require_v6_model_slot(state, os.getpid())
            else:
                require_model_slot(
                    state,
                    json.loads(Path("outputs/model-research-state.json").read_text()),
                    os.getpid(),
                )
            started = time.monotonic()
            backend = WhisperResearchASR(args.model)
            meta.setdefault("load_events", []).append(
                {"at": now(), "seconds": time.monotonic() - started}
            )
            atomic_json(output / "run.json", meta)
            for row in rows[len(records) :]:
                records.append(transcribe_sample(row, root, backend, {}, "none"))
                atomic_json(output / "transcripts.json", records)
                if len(records) % 20 == 0 or len(records) == len(rows):
                    print(
                        json.dumps({"completed": len(records), "samples": 152}),
                        flush=True,
                    )
        measurement, _, _ = asr_measurements(rows, records, catalog)
        summary = {
            "kind": "model-research-asr",
            "samples": len(rows),
            "selection_sha256": identity["selection_sha256"],
            "asr": measurement,
            "model": identity["model"],
            "decoding": identity["decoding"],
            "run_json": str(output / "run.json"),
        }
        summary["filter"] = asr_gate(control, summary)
        if finetuned is not None:
            summary["b2"] = b2_comparison(control, finetuned, summary)
            summary["b2"]["finetuned_summary"] = args.finetuned_summary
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
                    "filter": summary["filter"],
                }
            )
        )


if __name__ == "__main__":
    main()
