"""Evaluate a hash-bound PEFT adapter on the unchanged CUDA audio control."""

import importlib.metadata
import json
import math
import os
import platform
import traceback
from pathlib import Path

import submission_entrypoint
from count_model_tensors import read_headers
from cuda_audio import CudaAudioSample
from cuda_latency import digest
from cuda_warmup import synthetic_warmup

from lifemate.cuda_cache import CudaPrefixCache


def contained(root, relative):
    path = (Path(root) / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(Path(root).resolve()):
        raise ValueError("Adapter source escapes its private input")
    return path


def verify_adapter(root, spec):
    """Read hashes and tensor headers only; this never loads a model."""
    run_path = contained(root, spec["training_run_path"])
    if digest(run_path) != spec["training_run_sha256"]:
        raise ValueError("Training run differs from B's verified handoff")
    record = json.loads(run_path.read_text())
    progress = record["progress"]
    pin = record["provenance"]["config"]["model"]
    if (
        record.get("status") != "complete"
        or not progress.get("finished")
        or progress.get("best_checkpoint") != spec["checkpoint"]
        or not math.isfinite(progress.get("best_loss", math.nan))
        or pin["repo_id"] != spec["base_model"]
        or pin["revision"] != spec["base_revision"]
    ):
        raise ValueError("Adapter must be heldout-selected from the pinned base")
    adapter = contained(root, spec["path"])
    if adapter.name != spec["checkpoint"]:
        raise ValueError("Adapter path differs from the selected checkpoint")
    required = {"adapter_model.safetensors", "adapter_config.json", "progress.json"}
    if set(spec["files_sha256"]) != required:
        raise ValueError("Adapter handoff must bind exactly three inference files")
    for name, expected in spec["files_sha256"].items():
        if digest(adapter / name) != expected:
            raise ValueError("Adapter bytes differ from B's verified handoff")
    cfg = json.loads((adapter / "adapter_config.json").read_text())
    if (
        cfg.get("peft_type") != "LORA"
        or cfg.get("task_type") != "CAUSAL_LM"
        or cfg.get("modules_to_save")
        or cfg.get("use_dora")
    ):
        raise ValueError("Only the delivered plain causal LLM LoRA is supported")
    headers, _ = read_headers(adapter)
    pairs = {}
    for name, tensor in headers.items():
        if name.endswith(".lora_A.weight"):
            key, side = name.removesuffix(".lora_A.weight"), "A"
        elif name.endswith(".lora_B.weight"):
            key, side = name.removesuffix(".lora_B.weight"), "B"
        else:
            raise ValueError("Unexpected tensor in adapter")
        if len(tensor["shape"]) != 2 or tensor["dtype"] not in {"F16", "F32", "BF16"}:
            raise ValueError("Invalid LoRA tensor shape or dtype")
        pairs.setdefault(key, {})[side] = tensor["shape"]
    if not pairs or any(
        set(pair) != {"A", "B"} or pair["A"][0] != pair["B"][1]
        for pair in pairs.values()
    ):
        raise ValueError("LoRA tensor pairs are incomplete or have unequal rank")
    elements = sum(math.prod(tensor["shape"]) for tensor in headers.values())
    return adapter, {"adapter_parameters": elements, "adapter_layers": len(pairs)}


class LoraCudaAudioSample(CudaAudioSample):
    def __init__(self, settings):
        if platform.system() != "Linux" or not Path("/kaggle").is_dir():
            raise RuntimeError("Adapter model execution is authorized only on Kaggle")
        self.startup_stage = "verify-adapter"
        try:
            self._initialize(settings)
        except Exception as error:
            # Startup has no sample. Still omit exception text and source lines,
            # which can contain private paths or input values.
            self._startup_event(
                "failed",
                error_type=type(error).__name__,
                frames=[
                    {
                        "file": Path(frame.filename).name,
                        "line": frame.lineno,
                        "function": frame.name,
                    }
                    for frame in traceback.extract_tb(error.__traceback__)[-12:]
                ],
            )
            raise

    def _startup_event(self, stage, **details):
        if stage != "failed":
            self.startup_stage = stage
        record = {"stage": self.startup_stage, "event": stage, **details}
        encoded = json.dumps(record, sort_keys=True)
        print("LIFEMATE_LORA_STARTUP " + encoded, flush=True)
        target = os.environ.get("LIFEMATE_LORA_STARTUP")
        if target:
            with Path(target).open("a") as stream:
                stream.write(encoded + "\n")

    def _initialize(self, settings):
        self._startup_event("verify-adapter")
        spec_path = Path(__file__).resolve().parent.parent / "llm-adapter.json"
        spec = json.loads(spec_path.read_text())
        adapter, audit = verify_adapter(os.environ["LIFEMATE_LORA_INPUT"], spec)
        if importlib.metadata.version("peft") != spec["peft_version"]:
            raise ValueError("PEFT version differs from the frozen control runtime")
        self._startup_event("load-base-and-asr")
        super().__init__(settings)
        from peft import PeftModel

        self._startup_event("load-peft")
        base_count = self.tensor_count
        self.backend.model = PeftModel.from_pretrained(
            self.backend.model,
            str(adapter),
            is_trainable=False,
            autocast_adapter_dtype=False,
            local_files_only=True,
        ).eval()
        self._startup_event("audit-loaded-tensors")
        self.tensor_count = sum(p.numel() for p in self.backend.model.parameters())
        if self.tensor_count != base_count + audit["adapter_parameters"]:
            raise ValueError("Loaded adapter tensor count differs from its headers")
        if (
            self.tensor_count >= 5_000_000_000
            or self.tensor_count + self.asr_count >= 6_000_000_000
            or any(p.device.type != "cuda" for p in self.backend.model.parameters())
        ):
            raise ValueError("Adapter exceeds the CUDA placement or tensor budget")
        self.adapter_audit = {
            **audit,
            "adapter_sha256": spec["files_sha256"]["adapter_model.safetensors"],
            "adapter_config_sha256": spec["files_sha256"]["adapter_config.json"],
            "adapter_training_run_sha256": spec["training_run_sha256"],
            "adapter_checkpoint": spec["checkpoint"],
            "adapter_peft_version": spec["peft_version"],
            "adapter_load_method": "PEFT-direct-no-merge",
            "base_llm_parameters": base_count,
        }
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        self._startup_event("synthetic-warmup")
        self.warmup_seconds = synthetic_warmup(self.backend, self.asr)
        self.reset_memory_peak()
        self._startup_event("ready")

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"].update(
            **self.adapter_audit,
            synthetic_warmup_seconds=self.warmup_seconds,
            cuda_prefix_cache=True,
            cuda_prefill_chunk_size=512,
            cuda_cache_exact_boundary=True,
        )
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = LoraCudaAudioSample
    submission_entrypoint.main()
