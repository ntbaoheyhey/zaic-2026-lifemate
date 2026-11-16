"""Evaluate a pinned native external tool adapter without new training."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from v20_g0_cuda import FittedGoldSample
from v208_merge_probe import tensor_hash

from lifemate.cuda_cache import CudaPrefixCache
from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json

ADAPTER = "prabhu-nithin/qwen3-4b-xlam-function-calling-60k-lora"
REVISION = "2775d1071c2ce584d9907c5e89cdca619c7ba0ff"
WEIGHTS_SHA256 = "8b0fab1845c13c51a1f7ff39ecfa30f32fc025154246c70576981956a5a1fb6c"
PROJECTIONS = {
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
}
CONTROLLER = {
    "controller": "native",
    "timeout": 30,
    "max_tokens": 256,
    "context_limit": 16384,
    "fewshot_token_budget": 0,
}


def validate_source(plan):
    if (
        plan.get("initiative") != "I20"
        or plan.get("authorization") != "USER PRE-APPROVED v20.6"
        or plan.get("training") is not False
        or plan.get("hard_wall_seconds") != 3600
        or plan.get("adapter_source")
        != {"base_model": ADAPTER, "base_revision": REVISION}
        or plan.get("adapter_sha256", {}).get("adapter_model.safetensors")
        != WEIGHTS_SHA256
        or plan.get("model", {}).get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
    ):
        raise ValueError("I20 requires the exact registered external adapter")


def validate_inputs(config, evaluation, rows):
    ids = evaluation["panels"]["h50"]
    if (
        config.get("initiative") != "I20"
        or config.get("training") is not False
        or len(ids) != len(set(ids))
        or len(ids) != 50
        or ids != config["sample_ids"]
        or [r["id"] for r in rows] != ids
        or set(evaluation["initial_state_hashes"]) != set(ids)
        or any(set(r) - {"id", "context", "history", "audio_text"} for r in rows)
        or any(config["controller"].get(k) != v for k, v in CONTROLLER.items())
    ):
        raise ValueError("I20 requires the fixed visible H50 and native runtime")
    return ids


def merge_projections(model):
    """No embedding/head adapter exists here; preserve their original tying."""
    configs = list(model.peft_config.values())
    if len(configs) != 1:
        raise ValueError("Require exactly one external projection adapter")
    cfg = configs[0]
    if (
        set(cfg.target_modules) != PROJECTIONS
        or cfg.r != 16
        or cfg.lora_alpha != 32
        or cfg.modules_to_save
        or cfg.bias != "none"
        or hasattr(model.get_input_embeddings(), "lora_A")
        or hasattr(model.get_output_embeddings(), "lora_A")
    ):
        raise ValueError("External adapter must leave embeddings and head untouched")
    before = [
        tensor_hash(layer.weight)
        for layer in (model.get_input_embeddings(), model.get_output_embeddings())
    ]
    tied = (
        model.get_input_embeddings().weight.data_ptr()
        == model.get_output_embeddings().weight.data_ptr()
    )
    merged = model.merge_and_unload(safe_merge=True)
    after = [
        tensor_hash(layer.weight)
        for layer in (merged.get_input_embeddings(), merged.get_output_embeddings())
    ]
    now_tied = (
        merged.get_input_embeddings().weight.data_ptr()
        == merged.get_output_embeddings().weight.data_ptr()
    )
    if before != after or tied != now_tied:
        raise ValueError("Projection merge changed embeddings, head or tying")
    return merged, {"embedding_head_sha256": after, "tied": tied}


class ExternalToolSample(FittedGoldSample):
    def __init__(self, settings):
        super().__init__(settings)
        model, receipt = merge_projections(self.backend.model)
        self.backend.model = model.eval()
        model.config.use_cache = True
        self.tensor_count = sum(p.numel() for p in model.parameters())
        if self.tensor_count >= 5_000_000_000:
            raise ValueError("Merged external model exceeds the LLM parameter cap")
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        with Path(settings["startup_receipt"]).open("a") as stream:
            stream.write(
                json.dumps({**receipt, "parameter_count": self.tensor_count}) + "\n"
            )


def evaluate(bundle, base, adapter, output):
    from submission_runtime import HardWatchdog, run_guarded_samples

    load = lambda p: json.loads(Path(p).read_text())
    config = load(bundle / "config.json")
    evaluation = load(bundle / "evaluation/config.json")
    rows = read_jsonl(bundle / "evaluation/data/train/train.jsonl")
    ids = validate_inputs(config, evaluation, rows)
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(bundle / "evaluation/data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": config["controller"],
        "initial_state_hashes": evaluation["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "startup_receipt": str(output / "startup.jsonl"),
    }
    watchdog = HardWatchdog(ExternalToolSample, settings, startup=600)
    try:
        with RunStore(
            output / "h50.jsonl",
            {"panel": "h50", "initiative": "I20", "status": "running"},
            ids,
            resume=False,
        ) as store:
            run_guarded_samples(rows, store, watchdog, output / "h50-attempts")
            store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()
    atomic_json(
        output / "report.json", {"status": "AWAIT_LOCAL_H50_SCORE", "training": False}
    )


def verdict(candidate, control, hours, seconds):
    from v2010_demo_probe import verdict as paired_verdict

    report = paired_verdict(candidate, control, hours, seconds)
    report["status"] = report["status"].replace("I19", "I20")
    return report


def score(repo, plan_path, collected, root, output):
    from v20_score_g0 import collect_panel, encoded_json, rollout_metric, sha
    from v2010_g3 import checked_collection

    from lifemate.data import load_runtime, tools_from_catalog

    repo, plan_path, collected, root, output = map(
        Path, (repo, plan_path, collected, root, output)
    )
    if output.exists():
        raise ValueError("Never repeat or overwrite the I20 verdict")
    load = lambda p: json.loads(Path(p).read_text())
    plan, provenance = load(plan_path), load(collected / "input-provenance.json")
    validate_source(plan)
    config = encoded_json(plan, "bundle/config.json")
    for name, pin in config["control_file_pins"].items():
        if sha(repo / name) != pin:
            raise ValueError("Retained I13 control evidence changed")
    if (
        provenance["plan_sha256"] != sha(plan_path)
        or provenance["job"] != plan["job"]
        or provenance["file_pins"] != plan["pins"]
        or provenance["base_pins"] != plan["base_pins"]
        or provenance["adapter_sha256"] != plan["adapter_sha256"]
        or provenance["adapter_source"] != plan["adapter_source"]
        or provenance["optimizer_updates"] != 0
    ):
        raise ValueError("I20 output differs from the registered source")
    collection = checked_collection(collected)
    wall = load(collected / "wall-result.json")
    hours, seconds = collection["gpu_hours_actual"], wall["elapsed_seconds"]
    if (
        collection["job"] != plan["job"]
        or wall["hard_budget_seconds"] != 3600
        or any(not math.isfinite(v) or v < 0 for v in (hours, seconds))
    ):
        raise ValueError("I20 collection or budget identity changed")
    ids = encoded_json(plan, "bundle/evaluation/config.json")["panels"]["h50"]
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    quality = rollout_metric(
        collect_panel([collected / "probe/h50.jsonl"], ids),
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    control = load(repo / "outputs/handoff/v20/i13-lr-b-01-verdict/report.json")
    report = verdict(quality, control["h50"], hours, seconds)
    report.update(job=plan["job"], plan_sha256=sha(plan_path), control_reused=True)
    output.mkdir(parents=True)
    atomic_json(output / "h50.json", quality)
    atomic_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    evaluate(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
