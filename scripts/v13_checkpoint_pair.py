"""T-007 frozen same-runtime checkpoint200/307 merge and gold rollout."""

import argparse
import importlib.metadata
import json
import math
import os
import shutil
import time
from pathlib import Path

from count_model_tensors import read_headers
from export_completed_asr_lora import normalize_generation
from export_selected_llm_lora import merge_verified, verify_base
from kaggle_inputs import verify_files
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples
from v13_dfit import CONFIG, EmptyBackend
from v13_teacher import digest

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import RunStore, atomic_json, timestamp

ARMS = ("200", "307")
VERSIONS = {
    "torch": "2.11.0",
    "transformers": "5.13.0",
    "peft": "0.18.1",
    "safetensors": "0.8.0",
    "accelerate": "1.12.0",
    "flash-linear-attention": "0.6.0",
    "fla-core": "0.6.0",
}


def validate_panels(panels, original, rows):
    if list(panels) != ["train100", "heldout150"]:
        raise ValueError("Require both pre-registered panels")
    ids = panels["train100"] + panels["heldout150"]
    if (
        len(panels["train100"]) != 100
        or len(panels["heldout150"]) != 150
        or len(set(ids)) != 250
        or not set(ids) <= set(original["partitions"]["train"])
        or [r["id"] for r in rows] != ids
    ):
        raise ValueError("Missing, overlapping, reordered or non-train panel source")

    def supervision(value, path=()):
        if isinstance(value, dict):
            observed = path[:5] == (
                "history",
                "[]",
                "tool_calls",
                "[]",
                "arguments",
            ) or path[:4] == ("history", "[]", "tool_results", "[]")
            return (
                "final_state" in value
                or ("label" in value and not observed)
                or any(supervision(v, (*path, k)) for k, v in value.items())
            )
        return isinstance(value, list) and any(
            supervision(v, (*path, "[]")) for v in value
        )

    if any(
        set(r) != {"id", "audio", "audio_text", "context", "history"} or supervision(r)
        for r in rows
    ):
        raise ValueError("Supervision reached inference input")


def verify_input(bundle):
    cfg = json.loads((bundle / "config.json").read_text())
    panels = cfg["panels"]
    original = json.loads((bundle / "original.json").read_text())
    if (
        cfg["runtime"] != {**CONFIG, "context_limit": 16384}
        or cfg["versions"] != VERSIONS
    ):
        raise ValueError("Panel, recipe or runtime drift")
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    validate_panels(panels, original, rows)
    bank = FewShotBank(bundle / "fewshot", bundle / "original.json")
    if set(panels["heldout150"]) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout demo overlap")
    run = json.loads((bundle / "training-run.json").read_text())
    if digest(bundle / "training-run.json") != cfg["training_run_sha256"]:
        raise ValueError("Training source drift")
    if bank.pin != run["provenance"]["config"]["training_renderer"]["bank"]:
        raise ValueError("Historical E5 changed")
    for arm in ARMS:
        cp = bundle / "adapters" / arm
        for name, expected in cfg["adapter_sha256"][arm].items():
            if Path(name).name != name or digest(cp / name) != expected:
                raise ValueError("Adapter source drift")
        saved = json.loads((cp / "progress.json").read_text())
        if saved["provenance"] != run["provenance"] or saved["progress"]["step"] != int(
            arm
        ):
            raise ValueError("Checkpoint lineage mismatch")
    return cfg


def runtime_gate(bundle):
    approval_path = Path(os.environ["LIFEMATE_TICKET_APPROVAL"])
    approval = json.loads(approval_path.read_text())
    if (
        approval["stage"] not in {"approved", "running"}
        or approval["decided_by"] != "ARCH"
    ):
        raise ValueError("Frozen ARCH approval missing")
    if approval["implementation"]["manifest_sha256"] != digest(
        bundle / "research-manifest.json"
    ):
        raise ValueError("Approval does not bind the frozen package")
    if not Path("/kaggle").is_dir():
        raise ValueError("T007 model execution is Kaggle-only")
    import torch

    gpu = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    if gpu != ["Tesla T4", "Tesla T4"]:
        raise ValueError("Require T4x2")
    versions = {name: importlib.metadata.version(name) for name in VERSIONS}
    if any(versions[k].split("+")[0] != value for k, value in VERSIONS.items()):
        raise ValueError("Pinned runtime changed")
    return {
        "gpu": gpu,
        "versions": versions,
        "dtype": "torch.float16",
        "approval_sha256": digest(approval_path),
    }


def merge(bundle, base, output, arm):
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    runtime = runtime_gate(bundle)
    if arm not in ARMS or output.exists():
        raise ValueError("Use one fresh approved checkpoint export")
    run = json.loads((bundle / "training-run.json").read_text())
    registry = json.loads((bundle / "models.json").read_text())
    verify_base(base, run, registry["qwen3.5-4b"])
    import torch
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM

    torch.set_num_threads(4)
    model = AutoModelForMultimodalLM.from_pretrained(
        base,
        dtype=torch.float16,
        device_map="cpu",
        local_files_only=True,
        trust_remote_code=False,
    )
    if sum(p.numel() for p in model.parameters()) != run["base_parameters"]:
        raise ValueError("Base tensor count differs")
    cp = bundle / "adapters" / arm
    model = PeftModel.from_pretrained(model, cp, is_trainable=False)
    model, checks = merge_verified(
        model, cp, run["provenance"]["config"]["expected_modules"]
    )
    historical = json.loads((bundle / "historical-export.json").read_text())
    if arm == "200" and checks != historical["merged_layer_sha256"]:
        raise ValueError("Rebuilt200 differs from historical adapted-layer hashes")
    model.eval()
    model.config.use_cache = True
    normalize_generation(model.generation_config)
    output.mkdir(parents=True)
    model.save_pretrained(output, safe_serialization=True)
    for name in (
        "tokenizer.json",
        "tokenizer_config.json",
        "merges.txt",
        "vocab.json",
        "chat_template.jinja",
        "preprocessor_config.json",
        "video_preprocessor_config.json",
        "LICENSE",
        "README.md",
    ):
        if (base / name).is_file():
            shutil.copy2(base / name, output / name)
    tensors, _ = read_headers(output)
    count = sum(math.prod(t["shape"]) for t in tensors.values())
    total = count + cfg["asr_parameters"]
    if (
        count != run["base_parameters"]
        or count >= 5_000_000_000
        or total >= 6_000_000_000
    ):
        raise ValueError("Inference tensor budget mismatch")
    atomic_json(
        output / "run.json",
        {
            "ticket": "T-007",
            "status": "export-complete",
            "arm": arm,
            "created_at": timestamp(),
            "runtime": runtime,
            "llm_parameters": count,
            "total_parameters": total,
            "adapter_sha256": cfg["adapter_sha256"][arm],
            "merged_layer_sha256": checks,
            "files_sha256": {
                p.name: digest(p) for p in output.iterdir() if p.is_file()
            },
            "historical200_exact": arm == "200",
            "selection": "experimental fixed checkpoint; no BEST promotion",
        },
    )


class CheckpointSample(CudaSubmissionSample):
    def __init__(self, settings):
        if settings.get("cpu2"):
            self.root = Path(settings["root"])
            self.catalog = tools_from_catalog(self.root, "train")
            self.runtime = load_runtime(self.root, "train")
            self.config = dict(settings["config"])
            self.config["fewshot_bank"] = FewShotBank(
                settings["fewshot"]["directory"],
                settings["fewshot"]["original_manifest"],
            )
            self.backend = EmptyBackend(settings["model"])
            self.initial_state_hashes = settings["initial_state_hashes"]
            self.tensor_count = 0
            return
        os.environ["CUDA_VISIBLE_DEVICES"] = "0"
        super().__init__(settings)
        from lifemate.cuda_cache import CudaPrefixCache

        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        for count in (64, 1024, 4096):
            self.backend.complete(
                [{"role": "user", "content": "0 " * count}],
                max_tokens=2,
                deadline=time.monotonic() + 240,
            )
        self.backend.start_sample()

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        if any(
            row["id"] in turn["source_ids"]
            for turn in result["trace"].get("fewshot", {}).get("turns", [])
        ):
            raise ValueError("Self demonstration leak")
        return result


def infer(bundle, model, output, arm, *, cpu2=False):
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    runtime = {"mode": "CPU2-no-model"} if cpu2 else runtime_gate(bundle)
    if not cpu2:
        exported = json.loads((model / "run.json").read_text())
        if (
            exported["arm"] != arm
            or exported["adapter_sha256"] != cfg["adapter_sha256"][arm]
        ):
            raise ValueError("Merged model identity mismatch")
        for name, value in exported["files_sha256"].items():
            if digest(model / name) != value:
                raise ValueError("Merged weight bytes changed")
    if arm not in ARMS or output.exists():
        raise ValueError("Use a fresh arm output")
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    if cpu2:
        rows = [rows[0], rows[100]]
    settings = {
        "root": str(bundle / "data"),
        "model": str(model),
        "config": cfg["runtime"],
        "cuda_dtype": "float16",
        "cuda_attention": "memory-efficient",
        "initial_state_hashes": cfg["initial_state_hashes"],
        "cpu2": cpu2,
        "fewshot": {
            "directory": str(bundle / "fewshot"),
            "original_manifest": str(bundle / "original.json"),
        },
    }
    meta = {
        "ticket": "T-007",
        "arm": arm,
        "samples": len(rows),
        "runtime": runtime,
        "config": cfg["runtime"],
        "input_manifest_sha256": digest(bundle / "research-manifest.json"),
        "status": "running",
    }
    watchdog = HardWatchdog(CheckpointSample, settings)
    with RunStore(output, meta, [r["id"] for r in rows], resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("merge", "infer", "cpu2"))
    for name in ("bundle", "model", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--arm", choices=ARMS, required=True)
    a = p.parse_args()
    if a.action == "merge":
        merge(a.bundle, a.model, a.output, a.arm)
    else:
        infer(a.bundle, a.model, a.output, a.arm, cpu2=a.action == "cpu2")
