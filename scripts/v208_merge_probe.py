"""Compare B03 unmerged and explicitly untied/merged inference on train-only inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

from submission_runtime import HardWatchdog, run_guarded_samples
from v20_g0_cuda import FittedGoldSample

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


def merge_without_embedding_drift(model):
    """A new Parameter is necessary: assigning .data also changes the tied head."""
    import torch

    embedding = model.get_input_embeddings()
    head = model.get_output_embeddings()
    if not hasattr(head, "get_base_layer") or hasattr(embedding, "lora_A"):
        raise ValueError("Require the original embedding and a trained LoRA head")
    head = head.get_base_layer()
    if head.weight.data_ptr() == embedding.weight.data_ptr():
        head.weight = torch.nn.Parameter(
            head.weight.detach().clone(), requires_grad=False
        )
    model.config.tie_word_embeddings = False
    merged = model.merge_and_unload(safe_merge=True)
    if (
        merged.get_input_embeddings().weight.data_ptr()
        == merged.get_output_embeddings().weight.data_ptr()
    ):
        raise ValueError("Merged head remains tied to the input embedding")
    return merged


def tensor_hash(tensor):
    return hashlib.sha256(
        tensor.detach().cpu().contiguous().numpy().tobytes()
    ).hexdigest()


class MergeProbeSample(FittedGoldSample):
    def __init__(self, settings):
        super().__init__(settings)
        model = self.backend.model
        before = tensor_hash(model.get_input_embeddings().weight)
        if settings["merge"]:
            model = merge_without_embedding_drift(model)
        after = tensor_hash(model.get_input_embeddings().weight)
        if before != after:
            raise ValueError("Inference merge altered input embedding values")
        self.backend.model = model.eval()
        model.config.use_cache = True
        self.tensor_count = sum(p.numel() for p in model.parameters())
        if self.tensor_count >= 5_000_000_000:
            raise ValueError("Untied LLM exceeds the unchanged parameter limit")
        with Path(settings["startup_receipt"]).open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        "merged": settings["merge"],
                        "input_embedding_before": before,
                        "input_embedding_after": after,
                        "parameter_count": self.tensor_count,
                    }
                )
                + "\n"
            )


def paired_verdict(ids, predictions, traces):
    """Require a measured full pair; incomplete or timed-out actions are not parity."""
    if len(ids) != 20 or len(set(ids)) != 20:
        raise ValueError("Require the preregistered twenty unique train sources")
    for arm in ("unmerged", "merged"):
        for records in (predictions[arm], traces[arm]):
            if [row["id"] for row in records] != ids:
                raise ValueError("Paired probe coverage or ordering differs")
    errors, timeouts, medians = {}, {}, {}
    for arm in ("unmerged", "merged"):
        rows = traces[arm]
        durations = [row["elapsed_seconds"] for row in rows]
        if not all(math.isfinite(value) and value >= 0 for value in durations):
            raise ValueError("Invalid runtime measurement")
        errors[arm] = sum(bool(row.get("execution_error")) for row in rows)
        timeouts[arm] = sum(bool(row.get("timed_out")) for row in rows)
        medians[arm] = statistics.median(durations)
    different = [
        sid
        for sid, left, right in zip(
            ids, predictions["unmerged"], predictions["merged"], strict=True
        )
        if any(left.get(key) != right.get(key) for key in ("tool_calls", "state_hash"))
    ]
    passed = (
        not different
        and not any(errors.values())
        and not any(timeouts.values())
        and medians["merged"] < medians["unmerged"]
    )
    return {
        "status": "PASS_PAIRED_PROBE" if passed else "FAIL_PAIRED_PROBE",
        "samples_per_arm": 20,
        "different_actions_or_states": different,
        "execution_errors": errors,
        "timeouts": timeouts,
        "median_seconds": medians,
        "promotion": False,
        "changes_running_gate_stack": False,
    }


def run(bundle, base, adapter, output):
    cfg = json.loads((bundle / "config.json").read_text())
    evaluation = bundle / "evaluation"
    eval_cfg = json.loads((evaluation / "config.json").read_text())
    ids = cfg["probe_ids"]
    if not set(ids) <= set(eval_cfg["panels"]["train100"]):
        raise ValueError("The merge probe must contain only original train sources")
    controller = cfg["controller"]
    if not (
        controller["timeout"] == 30
        and controller["max_tokens"] == 256
        and controller["context_limit"] == 16384
        and controller["controller"] == "native"
        and controller["fewshot_token_budget"] == 0
    ):
        raise ValueError("The probe changed the fixed runtime")
    indexed = {
        row["id"]: row for row in read_jsonl(evaluation / "data/train/train.jsonl")
    }
    rows = [indexed[sid] for sid in ids]
    if any(set(row) - {"id", "context", "history", "audio_text"} for row in rows):
        raise ValueError("Probe inference received nonvisible fields")
    output.mkdir(parents=True, exist_ok=False)
    predictions, traces = {}, {}
    for arm in ("unmerged", "merged"):
        settings = {
            "root": str(evaluation / "data"),
            "split": "train",
            "model": str(base),
            "adapter": str(adapter),
            "config": controller,
            "initial_state_hashes": eval_cfg["initial_state_hashes"],
            "cuda_attention": "memory-efficient",
            "cuda_dtype": "float16",
            "merge": arm == "merged",
            "startup_receipt": str(output / (arm + "-startup.jsonl")),
        }
        watchdog = HardWatchdog(MergeProbeSample, settings, startup=600)
        path = output / (arm + ".jsonl")
        with RunStore(
            path,
            {"panel": "train20", "arm": arm, "status": "running"},
            ids,
            resume=False,
        ) as store:
            run_guarded_samples(rows, store, watchdog, output / (arm + "-attempts"))
            store.update_metadata(
                {"status": "complete", "model_load_seconds": watchdog.load_seconds}
            )
        predictions[arm] = read_jsonl(path)
        traces[arm] = read_jsonl(path.with_suffix(".traces.jsonl"))
    result = paired_verdict(ids, predictions, traces)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.bundle, args.base, args.adapter, args.output)))


if __name__ == "__main__":
    main()
