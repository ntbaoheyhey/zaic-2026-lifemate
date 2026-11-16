"""Evaluate pinned G1 adapters on H150 gold or A152 audio with the native stack."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from cuda_audio import CudaAudioSample
from submission_entrypoint import runtime_config
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples
from v20_g0_cuda import align_adapter_inputs

from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
from lifemate.run_io import RunStore


def inference_stack(spec):
    transform = spec.get("inference_transform", "unmerged")
    if transform == "unmerged":
        return "FP16 base plus unmerged FP32 LoRA"
    if transform == "untied-merge-i08":
        return "FP16 base with explicitly untied merged LoRA (I08)"
    if transform == "untied-merge-cache-i10":
        return "FP16 untied merged LoRA with sample-local prefix reuse (I10)"
    raise ValueError("Unregistered G1 inference transformation")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_files(directory, pins, *, linked_root=None):
    root = Path(directory).resolve()
    linked_root = Path(linked_root).resolve() if linked_root is not None else None
    if not pins:
        raise ValueError("Empty artifact pins")
    for name, expected in pins.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Pinned evaluation artifact path escapes: " + name)
        path = (root / relative).resolve()
        contained = path.is_relative_to(root) or (
            linked_root is not None and path.is_relative_to(linked_root)
        )
        if not contained or not path.is_file() or sha(path) != expected:
            raise ValueError("Pinned evaluation artifact changed: " + name)


def verify_fit_checkpoint(training, base, spec):
    """Keep complete epochs and saved partial finals scorable, including skips."""
    training = Path(training).resolve()
    provenance = training / "input-provenance.json"
    if sha(provenance) != spec["training_provenance_sha256"]:
        raise ValueError("Training provenance changed")
    if json.loads(provenance.read_text())["base_pins"] != spec["base_sha256"]:
        raise ValueError("Evaluation base differs from training")
    adapter = (training / spec["adapter_directory"]).resolve()
    record_path = (training / spec["checkpoint_record"]).resolve()
    if not adapter.is_relative_to(training) or not record_path.is_relative_to(training):
        raise ValueError("Checkpoint paths escape the training output")
    if sha(record_path) != spec["checkpoint_record_sha256"]:
        raise ValueError("Checkpoint receipt changed")
    record = json.loads(record_path.read_text())
    pins = record["adapter_sha256"]
    if pins != spec["adapter_sha256"] or not {
        "adapter_config.json",
        "adapter_model.safetensors",
    } <= set(pins):
        raise ValueError("Adapter identity differs from its saved checkpoint")
    verify_files(adapter, pins)
    verify_files(base, spec["base_sha256"])
    return adapter, record


def evaluation_rows(bundle, mode, spec):
    bundle = Path(bundle)
    if sha(bundle / "manifest.json") != spec["evaluation_manifest_sha256"]:
        raise ValueError("Frozen evaluation manifest changed")
    manifest = json.loads((bundle / "manifest.json").read_text())
    verify_files(bundle, manifest["files_sha256"])
    panel = "H150" if mode == "gold" else "A152"
    ids = manifest["panels"][panel]
    if len(ids) != (150 if panel == "H150" else 152) or len(set(ids)) != len(ids):
        raise ValueError("Require the full fixed held-out panel")
    indexed = {r["id"]: r for r in read_jsonl(bundle / f"{mode}.jsonl")}
    if set(indexed) != set(ids):
        raise ValueError("Evaluation rows differ from the fixed panel")
    allowed = {"id", "context", "history", "audio_text" if mode == "gold" else "audio"}
    rows = [indexed[sid] for sid in ids]
    if any(set(row) - allowed for row in rows):
        raise ValueError("Evaluation inputs contain a nonvisible field")
    if mode == "audio":
        for reference in {ref for row in rows for ref in audio_references(row)}:
            audio_path(bundle / "data", "train", reference)
            if "data/train/" + reference not in manifest["files_sha256"]:
                raise ValueError(
                    "Current and history audio must be pinned in the bundle"
                )
    return rows, manifest


def attach_adapter(sample, settings):
    from peft import PeftModel
    from peft.tuners.lora.layer import LoraLayer

    spec = settings["fit_spec"]
    inference_stack(spec)
    alpha = spec["alpha"]
    if alpha not in (0.35, 0.5, 0.7, 0.75, 1.0):
        raise ValueError("Use the registered G1 interpolation values")
    if settings.get("fewshot"):
        raise ValueError("G1 preserves the no-demo pilot stack")
    adapter, _ = verify_fit_checkpoint(settings["training"], settings["model"], spec)
    soup_adapter = None
    if "soup" in spec:
        from v23_soup import second_spec

        if not settings.get("soup_training"):
            raise ValueError("Soup requires its pinned second training output")
        soup_adapter, _ = verify_fit_checkpoint(
            settings["soup_training"], settings["model"], second_spec(spec)
        )
    model = PeftModel.from_pretrained(sample.backend.model, adapter, is_trainable=False)
    align_adapter_inputs(model)
    layers = [layer for layer in model.modules() if isinstance(layer, LoraLayer)]
    if not layers:
        raise ValueError("No trained LoRA layers loaded")
    for layer in layers:
        layer.set_scale("default", alpha)
    sample.merge_receipt = None
    transform = spec.get("inference_transform", "unmerged")
    if transform in ("untied-merge-i08", "untied-merge-cache-i10"):
        from v208_merge_probe import merge_without_embedding_drift, tensor_hash

        before = tensor_hash(model.get_input_embeddings().weight)
        if soup_adapter is None:
            model = merge_without_embedding_drift(model)
        else:
            from v23_soup import merge_soup

            from v23_soup import parent_specs
            from v208_g1_eval_worker import locate_training
            import os
            adapters = [soup_adapter]
            for index, extra in enumerate(parent_specs(spec)[2:]):
                extra_training = locate_training(
                    "/kaggle/input", extra,
                    flat_destination=Path(settings["soup_training"]).parent / ("v281-extra-"+str(os.getpid())+"-"+str(index)))
                extra_adapter, _ = verify_fit_checkpoint(extra_training, settings["model"], extra)
                adapters.append(extra_adapter)
            model = merge_soup(model, adapters)
        after = tensor_hash(model.get_input_embeddings().weight)
        if before != after:
            raise ValueError("I08 merge changed the learned input function")
        sample.merge_receipt = {"input_embedding_sha256": after, "unchanged": True}
        if soup_adapter is not None:
            sample.merge_receipt["soup"] = {
                "method": spec["soup"]["method"],
                "coefficients": spec["soup"]["coefficients"],
            }
    sample.backend.model = model.eval()
    if transform == "untied-merge-cache-i10":
        from lifemate.cuda_cache import CudaPrefixCache

        sample.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
    model.config.use_cache = True
    model.gradient_checkpointing_disable()
    sample.tensor_count = sum(p.numel() for p in model.parameters())
    if (
        sample.tensor_count >= 5_000_000_000
        or sample.tensor_count + getattr(sample, "asr_count", 0) >= 6_000_000_000
    ):
        raise ValueError("Fitted LLM or total parameters exceed the competition limit")
    sample.fit_receipt = hashlib.sha256(
        json.dumps(spec, sort_keys=True).encode()
    ).hexdigest()
    sample.fit_alpha = alpha


class G1GoldSample(CudaSubmissionSample):
    def __init__(self, settings):
        super().__init__(settings)
        attach_adapter(self, settings)

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"].update(fit_receipt=self.fit_receipt, fit_alpha=self.fit_alpha)
        if self.merge_receipt is not None:
            result["trace"]["merge_receipt"] = self.merge_receipt
        return result


class G1AudioSample(CudaAudioSample):
    def prepare_language_model(self, settings):
        attach_adapter(self, settings)

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"].update(fit_receipt=self.fit_receipt, fit_alpha=self.fit_alpha)
        if self.merge_receipt is not None:
            result["trace"]["merge_receipt"] = self.merge_receipt
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "base", "spec", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--asr-model", type=Path)
    parser.add_argument("--watchdog-seconds", type=int, choices=(30, 50), default=30)
    parser.add_argument("--mode", choices=("gold", "audio"), required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Never repeat an existing checkpoint evaluation")
    spec = json.loads(args.spec.read_text())
    stack = inference_stack(spec)
    verify_fit_checkpoint(args.training, args.base, spec)
    rows, bundle = evaluation_rows(args.bundle, args.mode, spec)
    panel = "H150" if args.mode == "gold" else "A152"
    ids = bundle["panels"][panel]
    if spec.get("diagnostic") in ("I15-I13", "I22-I18") and args.mode == "gold":
        from v2010_i15 import selected_gold_ids

        ids = selected_gold_ids(spec, ids)
        rows = [row for row in rows if row["id"] in set(ids)]
    if "epoch_guard_reuse" in spec and args.mode == "gold":
        from v2010_epoch_reuse import selected_gold_ids

        ids = selected_gold_ids(spec, ids)
        rows = [row for row in rows if row["id"] in set(ids)]
    config = runtime_config(
        {**spec["controller"], "timeout": args.watchdog_seconds},
        measurement_budget=args.watchdog_seconds == 50,
    )
    settings = {
        "root": str(args.bundle / "data"),
        "split": "train",
        "model": str(args.base),
        "config": config,
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": bundle["initial_state_hashes"],
        "training": str(args.training),
        "fit_spec": spec,
    }
    if spec["alpha"] not in (0.35, 0.5, 0.7, 0.75, 1.0):
        raise ValueError("Use the registered G1 interpolation values")
    if args.mode == "audio":
        if args.asr_model is None:
            raise ValueError("A152 requires the pinned ASR2 checkpoint")
        verify_files(args.asr_model, spec["asr_sha256"], linked_root="/kaggle/input")
        settings["asr_model"] = str(args.asr_model)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "panel": panel,
        "mode": args.mode,
        "samples": len(ids),
        "spec_sha256": sha(args.spec),
        "bundle_sha256": sha(args.bundle / "manifest.json"),
        "alpha": spec["alpha"],
        "fit_receipt": hashlib.sha256(
            json.dumps(spec, sort_keys=True).encode()
        ).hexdigest(),
        "stack": stack,
        "status": "running",
        "watchdog_seconds": args.watchdog_seconds,
    }
    watchdog = HardWatchdog(
        G1GoldSample if args.mode == "gold" else G1AudioSample,
        settings,
        startup=1200,
        seconds=args.watchdog_seconds,
        measurement_budget=args.watchdog_seconds == 50,
    )
    with RunStore(args.output, metadata, ids, resume=False) as store:
        run_guarded_samples(rows, store, watchdog, args.output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    main()
