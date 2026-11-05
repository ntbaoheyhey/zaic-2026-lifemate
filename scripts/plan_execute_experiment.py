"""Independent, label-free gold-text architecture experiment with review gates."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import statistics
import time
from pathlib import Path

from count_model_tensors import read_headers
from cuda_latency import digest
from kaggle_inputs import verify_files
from p11_mmr_quota import MMRQuotaBank
from prepare_cuda_latency import sanitize
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import RunStore, atomic_json

ARMS = ("native-mmr", "native-zero", "plan-execute")
SELECTION_SHA = "0ae3196e44b5b933ec24f8228ecdcd0f227947bda2d9ea615906a308c97a387c"
DATA_SHA = "24c42c79fbe8db932fe9817d041c0d0ca422ac8177b413cc1be0cda1fd8941a8"
LLM_SHA = "904b82477d29fac91c9f8314ad4196b3e855f353f276238a21e075ba8f0dfddc"
ASR_SHA = "301ea95a2011dbf68e61e7cb5d41502c22294a279cd2eb3577a60ee94ca555bf"
PARAMETERS = {"llm": 4539265536, "asr": 782426112}
PREFLIGHT_INDICES = (0, 3, 16, 125)
VERSIONS = {
    "torch": "2.11.0",
    "transformers": "5.13.0",
    "tokenizers": "0.22.2",
    "accelerate": "1.12.0",
    "numpy": "2.1.3",
    "safetensors": "0.8.0",
    "flash-linear-attention": "0.6.0",
    "fla-core": "0.6.0",
}


def arm_config(arm):
    if arm not in ARMS:
        raise ValueError("Unregistered architecture arm")
    candidate = arm == "plan-execute"
    return {
        "controller": "plan-execute" if candidate else "native",
        "timeout": 30,
        "max_steps": 4 if candidate else 10,
        "max_tokens": 512 if candidate else 256,
        "context_limit": 16384,
        "block_repeated_calls": not candidate,
        "min_generation_seconds": 0 if candidate else 3,
        "fewshot_token_budget": 2048 if arm == "native-mmr" else 0,
    }


def validate_rows(rows, ids):
    if len(ids) != 152 or len(set(ids)) != 152:
        raise ValueError("Require the complete fixed dev-A152")
    if hashlib.sha256("\n".join(ids).encode()).hexdigest() != SELECTION_SHA:
        raise ValueError("Selection membership/order changed")
    if [r["id"] for r in rows] != ids:
        raise ValueError("Rows are missing, duplicated or reordered")
    if any(sanitize(row) != row for row in rows):
        raise ValueError("Inference rows must contain only whitelisted gold input")

    def forbidden(value, path=()):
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
                or any(forbidden(v, (*path, k)) for k, v in value.items())
            )
        return isinstance(value, list) and any(
            forbidden(v, (*path, "[]")) for v in value
        )

    if any(forbidden(row) for row in rows):
        raise ValueError("Target supervision is not allowed in inference inputs")


def verify_input(bundle):
    cfg = json.loads((bundle / "config.json").read_text())
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    validate_rows(rows, cfg["ids"])
    if (
        cfg["kind"] != "plan-execute-gold-p1"
        or cfg["dataset_sha256"] != DATA_SHA
        or cfg["arms"] != {arm: arm_config(arm) for arm in ARMS}
        or cfg["versions"] != VERSIONS
        or cfg["parameters"] != PARAMETERS
        or cfg["model_sha256"] != {"llm": LLM_SHA, "asr": ASR_SHA}
        or cfg["preflight_indices"] != list(PREFLIGHT_INDICES)
    ):
        raise ValueError("Frozen architecture protocol changed")
    membership = json.loads((bundle / "train-membership.json").read_text())
    if (
        set(membership["partitions"]) != {"train"}
        or membership["dataset_sha256"] != DATA_SHA
    ):
        raise ValueError("Require original train-only membership")
    if set(cfg["ids"]) & set(membership["partitions"]["train"]):
        raise ValueError("Evaluation and train overlap")
    bank = MMRQuotaBank(bundle / "fewshot", bundle / "train-membership.json")
    if bank.pin != cfg["bank_pin"] or set(cfg["initial_state_hashes"]) != set(
        cfg["ids"]
    ):
        raise ValueError("Demonstration bank or environment identity changed")
    return cfg


def runtime_gate():
    if not Path("/kaggle").is_dir():
        raise ValueError("All model execution is Kaggle-only")
    import torch

    gpu = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    versions = {k: importlib.metadata.version(k) for k in VERSIONS}
    if gpu != ["Tesla T4", "Tesla T4"] or any(
        versions[k].split("+")[0] != v for k, v in VERSIONS.items()
    ):
        raise ValueError("Require pinned T4x2 runtime")
    return {
        "gpu": gpu,
        "versions": versions,
        "dtype": "float16",
        "cuda": torch.version.cuda,
        "python": platform.python_version(),
        "attention": "memory-efficient",
    }


def verify_models(model, asr):
    counts, hashes = {}, {}
    for key, directory, expected in (("llm", model, LLM_SHA), ("asr", asr, ASR_SHA)):
        if sorted(p.name for p in directory.glob("*.safetensors")) != [
            "model.safetensors"
        ]:
            raise ValueError("Require exact single-file selected export")
        hashes[key] = digest(directory / "model.safetensors")
        tensors, _ = read_headers(directory)
        counts[key] = sum(math.prod(spec["shape"]) for spec in tensors.values())
        if hashes[key] != expected or counts[key] != PARAMETERS[key]:
            raise ValueError("Model tensor count/weight hash changed")
    if counts["llm"] >= 5_000_000_000 or sum(counts.values()) >= 6_000_000_000:
        raise ValueError("Competition model budget exceeded")
    return {"parameters": counts, "sha256": hashes, "asr_loaded": False}


class ContractBackend:
    """Tokenization/transport test only, never model quality evidence."""

    context_limit = 16384

    def __init__(self, directory):
        from transformers import AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)

    def start_sample(self):
        pass

    def complete(self, messages, tools=None, **kwargs):
        return '{"steps":[],"complete":true}' if tools is None else ""


class ArchitectureSample(CudaSubmissionSample):
    def __init__(self, settings):
        if settings.get("cpu2"):
            self.root = Path(settings["root"])
            self.catalog = tools_from_catalog(self.root, "train")
            self.runtime = load_runtime(self.root, "train")
            self.config = dict(settings["config"])
            self.initial_state_hashes = settings["initial_state_hashes"]
            self.backend, self.tensor_count = ContractBackend(settings["model"]), 0
        else:
            os.environ["CUDA_VISIBLE_DEVICES"] = "0"
            super().__init__(settings)
            if self.tensor_count != PARAMETERS["llm"]:
                raise ValueError("Loaded model parameter mismatch")
            from lifemate.cuda_cache import CudaPrefixCache

            self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
            for count in (64, 1024, 4096):
                self.backend.complete(
                    [{"role": "user", "content": "0 " * count}],
                    max_tokens=2,
                    deadline=time.monotonic() + 240,
                )
            self.backend.start_sample()
        self.bank = MMRQuotaBank(settings["bank"], settings["membership"])
        if self.bank.pin != settings["bank_pin"]:
            raise ValueError("Worker bank differs from frozen inputs")

    def __call__(self, row, publish):
        row = dict(row)
        arm = row.pop("_architecture_arm")
        self.config = arm_config(arm)
        if arm == "native-mmr":
            self.config["fewshot_bank"] = self.bank
        result = super().__call__(row, publish)
        result["trace"].update(
            architecture_arm=arm,
            input_mode="gold-text",
            actual_asr_parameters=PARAMETERS["asr"],
            asr_loaded=False,
        )
        return result


class ArmWatchdog:
    def __init__(self, shared, arm):
        self.shared, self.arm = shared, arm

    def run(self, row, directory):
        return self.shared.run({**row, "_architecture_arm": self.arm}, directory)

    def close(self):
        pass  # The parent owns it; hard timeouts still kill/reload the real worker.


def stage_summary(predictions, traces, ids):
    if [r["id"] for r in predictions] != ids or [r["id"] for r in traces] != ids:
        raise ValueError("Require every ordered prediction and trace")
    times = sorted(t["elapsed_seconds"] for t in traces)
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError("Invalid timing")
    # Native multi-call proposals repeat generation telemetry; count each turn once.
    events = []
    for trace in traces:
        seen = set()
        for event in trace.get("trace", []):
            turn = event.get("turn", event.get("step"))
            if "model_output" in event and turn not in seen:
                events.append(event)
                seen.add(turn)
    known_tokens = [
        e["generated_tokens"]
        for e in events
        if isinstance(e.get("generated_tokens"), int)
    ]
    plans = [t for t in traces if t.get("controller") == "plan-execute"]
    return {
        "samples": len(ids),
        "input_mode": "gold-text",
        "score": None,
        "timeouts": sum(bool(t.get("timed_out")) for t in traces),
        "execution_errors": sum(bool(t.get("execution_error")) for t in traces),
        "p50_seconds": statistics.median(times),
        "p95_seconds": times[math.ceil(len(times) * 0.95) - 1],
        "watchdog_verified": all(
            t.get("watchdog_seconds") == 30
            and t.get("watchdog_kind") == "spawn-process-sigkill"
            for t in traces
        ),
        "recorded_generations": len(events),
        "recorded_generated_tokens": sum(known_tokens),
        "token_counts_missing": len(events) - len(known_tokens),
        "failed_samples_may_have_unrecorded_generation": sum(
            bool(t.get("timed_out") or t.get("execution_error")) for t in traces
        ),
        "program_validation_errors": sum(
            "validation_error" in e for t in plans for e in t.get("trace", [])
        ),
        "sources_with_valid_program": sum(
            any(e.get("program_valid") is True for e in t.get("trace", []))
            for t in plans
        ),
        "binding_or_argument_errors": sum(
            bool(s.get("not_executed"))
            for t in plans
            for e in t.get("trace", [])
            for s in e.get("steps", [])
        ),
        "replanning_turns": sum(max(0, len(t.get("trace", [])) - 1) for t in plans),
        "empty_predictions": sum(not p["tool_calls"] for p in predictions),
    }


def technical_preflight(summaries):
    if list(summaries) != list(ARMS):
        return False
    return (
        all(
            s["samples"] == 4
            and s["watchdog_verified"]
            and not s["timeouts"]
            and not s["execution_errors"]
            for s in summaries.values()
        )
        and summaries["plan-execute"]["sources_with_valid_program"] == 4
    )


def require_review(review, manifest_sha, runtime, models):
    if (
        review.get("stage") != "S1"
        or review.get("decision") != "proceed"
        or review.get("manifest_sha256") != manifest_sha
        or review.get("runtime") != runtime
        or review.get("models") != models
        or review.get("all_12_traces_reviewed") is not True
        or review.get("unresolved_blockers") != []
        or not review.get("findings")
        or not review.get("limitations")
        or not technical_preflight(review.get("summaries", {}))
    ):
        raise ValueError("Full152 requires a separate completed S1 evidence review")
    evidence = review.get("evidence_sha256", {})
    required = {
        f"preflight4-{a}{suffix}"
        for a in ARMS
        for suffix in (".jsonl", ".traces.jsonl", ".summary.json")
    }
    if set(evidence) != required or any(
        not isinstance(h, str)
        or len(h) != 64
        or any(c not in "0123456789abcdef" for c in h)
        for h in evidence.values()
    ):
        raise ValueError("Review must bind all preflight evidence artifacts")


def infer(bundle, model, asr, output, mode, review=None):
    if mode not in {"cpu2", "preflight", "full"}:
        raise ValueError("Unknown mode")
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    manifest_sha = digest(bundle / "research-manifest.json")
    cpu = mode == "cpu2"
    runtime = {"mode": "CPU2-no-model"} if cpu else runtime_gate()
    models = {"model_loaded": False} if cpu else verify_models(model, asr)
    if mode == "full":
        require_review(
            json.loads(review.read_text()) if review else {},
            manifest_sha,
            runtime,
            models,
        )
    output.mkdir(parents=True, exist_ok=False)
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    settings = {
        "root": str(bundle / "data"),
        "model": str(model),
        "config": arm_config("native-zero"),
        "cpu2": cpu,
        "cuda_dtype": "float16",
        "cuda_attention": "memory-efficient",
        "initial_state_hashes": cfg["initial_state_hashes"],
        "bank": str(bundle / "fewshot"),
        "membership": str(bundle / "train-membership.json"),
        "bank_pin": cfg["bank_pin"],
    }
    shared = HardWatchdog(ArchitectureSample, settings)
    stages, summaries = [], {}
    phases = (
        [("cpu2", [rows[i] for i in PREFLIGHT_INDICES[:2]])]
        if cpu
        else [("preflight4", [rows[i] for i in PREFLIGHT_INDICES])]
    )
    if mode == "full":
        phases.append(("gold152", rows))
    try:
        for phase, selected in phases:
            for arm in ARMS:
                path = output / f"{phase}-{arm}.jsonl"
                ids = [r["id"] for r in selected]
                metadata = {
                    "status": "running",
                    "mode": "CPU2-no-model" if cpu else "gold-text",
                    "arm": arm,
                    "samples": len(ids),
                    "config": arm_config(arm),
                    "runtime": runtime,
                    "models": models,
                    "manifest_sha256": manifest_sha,
                    "selection_sha256": hashlib.sha256(
                        "\n".join(ids).encode()
                    ).hexdigest(),
                }
                with RunStore(path, metadata, ids) as store:
                    run_guarded_samples(
                        selected,
                        store,
                        ArmWatchdog(shared, arm),
                        path.with_suffix(".watchdog"),
                    )
                    store.update_metadata(
                        {
                            "status": "complete",
                            "model_load_seconds": list(shared.load_seconds),
                        }
                    )
                summary = stage_summary(
                    read_jsonl(path), read_jsonl(path.with_suffix(".traces.jsonl")), ids
                )
                atomic_json(path.with_suffix(".summary.json"), summary)
                summaries[arm] = summary
                stages.append({"phase": phase, "arm": arm, **summary})
                atomic_json(
                    output / "progress.json",
                    {
                        "mode": mode,
                        "stages": stages,
                        "runtime": runtime,
                        "models": models,
                        "manifest_sha256": manifest_sha,
                        "stage_review_required": True,
                    },
                )
                print(json.dumps({"phase": phase, "arm": arm, **summary}), flush=True)
            if phase == "preflight4":
                passed = technical_preflight(summaries)
                atomic_json(
                    output / "preflight-gate.json",
                    {
                        "technical_pass": passed,
                        "decision": "pending-independent-review",
                        "quality_pass": None,
                    },
                )
                if not passed:
                    raise ValueError(
                        "Preflight needs revision; no full-panel inference"
                    )
    finally:
        shared.close()
    return stages


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("cpu2", "preflight", "full"))
    for name in ("bundle", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--asr", type=Path)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    infer(args.bundle, args.model, args.asr, args.output, args.mode, args.review)
