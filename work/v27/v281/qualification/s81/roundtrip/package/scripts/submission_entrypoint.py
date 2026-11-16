"""Offline CUDA audio entrypoint for the BTC flat or nested input folder.

Input environment files are never opened/copied here. A flat folder is aliased
as a directory so the supplied ToolEnv and existing audio path checks can use it.
"""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

from cuda_audio import CudaAudioSample, summarize_audio, verify_checkpoint
from cuda_latency import digest, verify_bundle, write_new
from submission_runtime import HardWatchdog, run_guarded_samples

from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
from lifemate.numerics import cuda_dtype
from lifemate.run_io import RunStore, timestamp

SPLITS = ("public_test", "private_test", "train")
BOOLEAN_FLAGS = (
    "ask_continues",
    "recheck_empty_done",
    "compact_tool_spec",
    "normalize_arguments",
    "rationale",
    "ask_policy_fix",
    "block_repeated_calls",
    "asr_aware_prompt",
    "batch_grounded_reads",
    "visible_grounding",
    "contact_ambiguity_guard",
    "appliance_ambiguity_guard",
    "light_exception_guard",
    "completion_recheck",
    "failed_action_recheck",
    "price_comparison_feedback",
    "empty_read_review",
    "recover_empty_search",
    "date_table",
    "untranslated_fallback",
    "record_grounding_prompt",
    "calendar_reference_prompt",
    "conditional_branch_prompt",
    "request_revision_prompt",
    "appliance_delay_prompt",
    "partial_capability_prompt",
    "requested_optional_prompt",
    "referent_grounding_prompt",
    "asr_current_beam_search",
    "asr_current_auto_language",
    "phone_digit_grounding",
    "payment_source_grounding",
    "asr_context_visible",
)


def input_layout(directory, split=None, *, production=False):
    directory = Path(directory).resolve()
    if split is not None and split not in SPLITS:
        raise ValueError("Unsupported input split")
    candidates = []
    for name in [split] if split else SPLITS:
        for folder, flat in ((directory, True), (directory / name, False)):
            if (
                (folder / f"{name}.jsonl").is_file()
                and (folder / f"{name}_tools_catalog.json").is_file()
                and (folder / "zaic_tools/__init__.py").is_file()
            ):
                candidates.append((name, folder, flat))
    if production and split is None and candidates:
        priority = {
            name: index
            for index, name in enumerate(("private_test", "public_test", "train"))
        }
        candidates.sort(key=lambda item: (priority[item[0]], item[2]))
        candidates = candidates[:1]
    if len(candidates) != 1:
        raise ValueError(
            "Input layout is absent or ambiguous; choose one split explicitly"
        )
    name, folder, flat = candidates[0]
    return {
        "split": name,
        "folder": folder,
        "input": folder / f"{name}.jsonl",
        "catalog": folder / f"{name}_tools_catalog.json",
        "flat": flat,
    }


def runtime_root(layout, workspace):
    folder = layout["folder"]
    if not layout["flat"]:
        return folder.parent
    workspace = Path(workspace).resolve()
    if workspace.is_relative_to(folder):
        raise ValueError("Runtime workspace must be outside the supplied input")
    key = hashlib.sha256(str(folder).encode()).hexdigest()[:16]
    parent = workspace / f"input-{key}"
    parent.mkdir(parents=True, exist_ok=True)
    alias = parent / layout["split"]
    if alias.is_symlink():
        if alias.resolve() != folder:
            raise ValueError("Existing input alias points at different data")
    elif alias.exists():
        raise ValueError("Input alias path already contains unrelated data")
    else:
        alias.symlink_to(folder, target_is_directory=True)
    return parent


def runtime_config(config, *, measurement_budget=False):
    allowed = {
        "controller",
        "timeout",
        "max_steps",
        "max_tokens",
        "context_limit",
        "soft_stop_seconds",
        "min_generation_seconds",
        "soft_deadline_seconds",
        "fewshot_token_budget",
        "max_recovery_calls",
        *BOOLEAN_FLAGS,
    }
    if set(config) - allowed:
        raise ValueError("Unpackaged or unsupported controller option")
    result = {
        "controller": "native",
        "timeout": 30,
        "max_steps": 10,
        "max_tokens": 256,
        "context_limit": 16384,
        "soft_stop_seconds": 0,
        "min_generation_seconds": 0,
        "fewshot_token_budget": 2048,
        **dict.fromkeys(BOOLEAN_FLAGS, False),
        **config,
    }
    if "max_recovery_calls" in result and (
        type(result["max_recovery_calls"]) is not int
        or not 1 <= result["max_recovery_calls"] <= 3
    ):
        raise ValueError("max_recovery_calls must be an integer from one to three")
    allowed_timeout = (30, 50) if measurement_budget else (30,)
    if (
        result["controller"] not in {"native", "baseline"}
        or result["timeout"] not in allowed_timeout
    ):
        raise ValueError(
            "Only native/baseline with an explicitly supported hard budget is supported"
        )
    if (
        any(
            type(result[k]) is not int or result[k] <= 0
            for k in (
                "max_steps",
                "max_tokens",
                "context_limit",
            )
        )
        or not result["max_tokens"] < result["context_limit"] <= 16384
        or type(result["fewshot_token_budget"]) is not int
        or result["fewshot_token_budget"] < 0
    ):
        raise ValueError("Invalid context or generation limits")
    if any(type(result[k]) is not bool for k in BOOLEAN_FLAGS):
        raise ValueError("Controller flags must be booleans")
    if (
        not isinstance(result["soft_stop_seconds"], (int, float))
        or not math.isfinite(result["soft_stop_seconds"])
        or result["soft_stop_seconds"] < 0
    ):
        raise ValueError("Invalid soft-stop budget")
    if (
        not isinstance(result["min_generation_seconds"], (int, float))
        or not math.isfinite(result["min_generation_seconds"])
        or result["min_generation_seconds"] < 0
    ):
        raise ValueError("Invalid minimum generation budget")
    if result["controller"] != "native" and any(
        result[k]
        for k in (
            "compact_tool_spec",
            "normalize_arguments",
            "rationale",
            "ask_policy_fix",
            "asr_aware_prompt",
            "batch_grounded_reads",
            "block_repeated_calls",
            "soft_stop_seconds",
            "min_generation_seconds",
            "visible_grounding",
            "contact_ambiguity_guard",
            "appliance_ambiguity_guard",
            "light_exception_guard",
            "completion_recheck",
            "failed_action_recheck",
            "price_comparison_feedback",
            "empty_read_review",
            "recover_empty_search",
            "date_table",
            "untranslated_fallback",
            "record_grounding_prompt",
            "calendar_reference_prompt",
            "conditional_branch_prompt",
            "request_revision_prompt",
            "appliance_delay_prompt",
            "partial_capability_prompt",
            "requested_optional_prompt",
            "referent_grounding_prompt",
            "phone_digit_grounding",
            "payment_source_grounding",
        )
    ):
        raise ValueError("Native-only options cannot be attached to baseline")
    soft = result.get("soft_deadline_seconds", 0)
    if (
        not isinstance(soft, (int, float))
        or not math.isfinite(soft)
        or not 0 <= soft < result["timeout"]
        or (soft and result["controller"] != "native")
    ):
        raise ValueError("Invalid native soft deadline; must be below the hard timeout")
    return result


def verify_package(directory):
    directory = Path(directory).resolve()
    package = json.loads((directory / "package.json").read_text())
    expected = package["files_sha256"]
    actual = {
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if p.is_file()
        and p.name != "package.json"
        and "__pycache__" not in p.parts
        and ".cache" not in p.parts
        and not any(x.endswith(".egg-info") for x in p.parts)
    }
    if set(expected) != actual:
        raise ValueError("Package has missing or unlisted files")
    for name, value in expected.items():
        if any(part.endswith("_environment") for part in Path(name).parts):
            raise ValueError(
                "Input environments must remain outside the deployment package"
            )
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or digest(path) != value:
            raise ValueError("Deployment package provenance mismatch")
    runtime_config(package["config"])
    registry = json.loads((directory / "configs/models.json").read_text())
    if package["model_key"] not in {"qwen3-4b", "qwen3.5-4b"}:
        raise ValueError("LLM is outside the supported allowlist")
    for name, key in (("model", package["model_key"]), ("asr", "qwen3-asr")):
        entry = registry[key]
        if (
            package[name]["repo_id"] != entry["base_model"]
            or package[name]["revision"] != entry["base_revision"]
            or package[name]["base_parameter_count"] != entry["base_parameter_count"]
        ):
            raise ValueError("Package model differs from the pinned allowlist")
    if package.get("fewshot"):
        from lifemate.fewshot import FewShotBank

        if package["config"].get("controller", "native") != "native":
            raise ValueError("Portable demonstrations require the native controller")
        spec = package["fewshot"]
        bank_dir = (directory / spec["directory"]).resolve()
        membership = (directory / spec["original_manifest"]).resolve()
        if not bank_dir.is_relative_to(directory) or not membership.is_relative_to(
            directory
        ):
            raise ValueError("Few-shot data must stay inside the pinned package")
        bank = FewShotBank(bank_dir, membership)
        if (
            bank.pin != spec["runtime_pin"]
            or bank.pin["examples_sha256"] != spec["source_pin"]["examples_sha256"]
        ):
            raise ValueError("Portable bank differs from the original-train source")
    return package


def verify_execution_sources(package, source_directory, script_directory):
    roots = {
        "src/lifemate": Path(source_directory).resolve(),
        "scripts": Path(script_directory).resolve(),
    }
    for relative, expected in package["files_sha256"].items():
        for prefix, root in roots.items():
            if relative.startswith(prefix + "/"):
                actual = (root / Path(relative).relative_to(prefix)).resolve()
                if (
                    not actual.is_relative_to(root)
                    or not actual.is_file()
                    or digest(actual) != expected
                ):
                    raise ValueError(
                        "Execution source differs from the frozen package; use its matching installation/container"
                    )


def validate_predictions(predictions, traces, ids):
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Submission IDs must be unique and nonempty")
    if [x.get("id") for x in predictions] != ids or [
        x.get("id") for x in traces
    ] != ids:
        raise ValueError("Every input ID needs exactly one ordered result")
    unknown = 0
    for prediction, trace in zip(predictions, traces, strict=True):
        if set(prediction) != {"id", "tool_calls", "state_hash"} or not isinstance(
            prediction["tool_calls"], list
        ):
            raise ValueError("Submission must contain only id/tool_calls/state_hash")
        for call in prediction["tool_calls"]:
            if (
                set(call) != {"name", "arguments"}
                or not isinstance(call["name"], str)
                or not isinstance(call["arguments"], dict)
            ):
                raise ValueError("Malformed actual tool-call record")
        recorded = trace.get("executed_call_count")
        if recorded is not None and recorded != len(prediction["tool_calls"]):
            raise ValueError("Submission differs from the actual call count")
        state_hash = prediction["state_hash"]
        if state_hash is None and (
            trace.get("timed_out") or trace.get("execution_error")
        ):
            unknown += 1
        elif not isinstance(state_hash, str) or not state_hash:
            raise ValueError("Successful sample needs the hash returned by ToolEnv")
        json.dumps(prediction, allow_nan=False)
    return {
        "samples": len(ids),
        "unknown_state_hashes": unknown,
        "portal_schema_verified": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", type=Path, required=True)
    p.add_argument("--input", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT"))
    p.add_argument("--split", choices=SPLITS)
    p.add_argument("--output", type=Path, default=Path("result/submission.jsonl"))
    p.add_argument("--dev-a-bundle", type=Path)
    p.add_argument("--dev-a-limit", type=int)
    p.add_argument("--resume", action="store_true")
    p.add_argument(
        "--cuda-attention", choices=("auto", "memory-efficient"), default="auto"
    )
    p.add_argument(
        "--cuda-dtype", choices=("auto", "float16", "bfloat16"), default="auto"
    )
    args = p.parse_args()
    if args.input is None:
        p.error("Set LIFEMATE_DATA_ROOT or --input")
    started = time.monotonic()
    layout = input_layout(args.input, args.split)
    output = args.output.resolve()
    if output.is_relative_to(args.input.resolve()):
        raise ValueError("Output must not modify the supplied input folder")
    if args.resume and layout["split"] != "train":
        raise ValueError("Test-set retry/resume is not permitted by this entrypoint")
    dev_bundle = None
    if layout["split"] == "train":
        if args.dev_a_bundle is None:
            raise ValueError("Train execution requires an audited dev-A audio bundle")
        dev_bundle, _ = verify_bundle(args.dev_a_bundle, audio=True)
        if layout["folder"] != (args.dev_a_bundle / "data/train").resolve():
            raise ValueError("Dev-A bundle must be the actual input folder")
    rows = read_jsonl(layout["input"])
    if args.dev_a_limit is not None:
        if dev_bundle is None or not 1 <= args.dev_a_limit <= len(rows):
            raise ValueError("A bounded prefix requires the audited dev-A bundle")
        rows = rows[: args.dev_a_limit]
    ids = [row["id"] for row in rows]
    if not ids or any(
        not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid)
        for sid in ids
    ):
        raise ValueError("Input IDs must be nonempty safe sample identifiers")
    root = runtime_root(layout, output.parent / ".runtime-input")
    for row in rows:
        if {"label", "final_state", "audio_text"} & row.keys():
            raise ValueError(
                "Live submission input must not contain supervision or gold text"
            )
        for turn in row.get("history", []):
            if turn.get("role") == "user" and ("audio_text" in turn or "text" in turn):
                raise ValueError("Historical user turns must use live audio")
        for relative in audio_references(row):
            audio_path(root, layout["split"], relative)
    package = verify_package(args.package)
    import lifemate

    verify_execution_sources(
        package, Path(lifemate.__file__).parent, Path(__file__).parent
    )
    model_dir = (args.package / package["model_directory"]).resolve()
    asr_dir = (args.package / package["asr_directory"]).resolve()
    if not all(
        path.is_relative_to(args.package.resolve()) for path in (model_dir, asr_dir)
    ):
        raise ValueError("Model directories must be inside the verified package")
    llm = verify_checkpoint(model_dir, package["model"])
    asr = verify_checkpoint(asr_dir, package["asr"], converted=True)
    total = llm["tensor_elements_conservative"] + asr["tensor_elements_conservative"]
    if llm["tensor_elements_conservative"] >= 5_000_000_000 or total >= 6_000_000_000:
        raise ValueError("Actual conservative tensor budget exceeded")
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    import numpy as np
    import torch

    random.seed(2026)
    np.random.seed(2026)
    torch.manual_seed(2026)
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError(
            "Expose exactly one CUDA device; CPU/disk offload is not accepted"
        )
    torch.cuda.manual_seed_all(2026)
    torch.backends.cudnn.benchmark = False
    device = {
        "gpu_name": torch.cuda.get_device_name(0),
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "dtype": str(cuda_dtype(torch, precision=args.cuda_dtype)).removeprefix(
            "torch."
        ),
        "dtype_policy": args.cuda_dtype,
        "python_version": sys.version.split()[0],
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("transformers", "tokenizers", "accelerate", "numpy")
        },
        "seed": 2026,
        "attention_backend": args.cuda_attention,
    }
    config = runtime_config(package["config"])
    runtime_hashes = {
        str(f.relative_to(layout["folder"])): digest(f)
        for f in sorted((layout["folder"] / "zaic_tools").rglob("*.py"))
    }
    metadata = {
        "mode": "live-audio" if dev_bundle else "live-audio-test",
        "config": {
            "split": layout["split"],
            "package_sha256": digest(args.package / "package.json"),
            "input_folder": str(layout["folder"]),
            "controller": config,
            "device": device,
            "runtime_sha256": runtime_hashes,
        },
        "source_sha256": package["files_sha256"],
        "models": {"llm": llm, "asr": asr},
        "dataset_sha256": digest(layout["input"]),
        "manifest_sha256": digest(args.dev_a_bundle / "bundle.json")
        if dev_bundle
        else None,
        "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "transcripts_sha256": None,
        "samples": len(ids),
        "startup_validation_seconds": time.monotonic() - started,
    }
    summary_path = output.with_suffix(".summary.json")
    if summary_path.exists():
        raise ValueError(
            "Completed output already exists; never overwrite/reselect results"
        )
    worker = HardWatchdog(
        CudaAudioSample,
        {
            "root": str(root),
            "split": layout["split"],
            "model": str(model_dir),
            "asr_model": str(asr_dir),
            "cuda_attention": args.cuda_attention,
            "cuda_dtype": device["dtype"],
            "config": config,
            "fewshot": {
                "directory": str(
                    (args.package / package["fewshot"]["directory"]).resolve()
                ),
                "original_manifest": str(
                    (args.package / package["fewshot"]["original_manifest"]).resolve()
                ),
            }
            if package.get("fewshot")
            else None,
            "initial_state_hashes": dev_bundle.get("initial_state_hashes")
            if dev_bundle
            else None,
        },
    )
    with RunStore(output, metadata, ids, resume=args.resume) as store:
        run_guarded_samples(
            rows, store, worker, output.with_suffix(".watchdog"), check_first=5
        )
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
        validation=validate_predictions(predictions, traces, ids),
        conservative_tensor_total=total,
        package_sha256=metadata["config"]["package_sha256"],
        platform="docker-or-local-cuda",
        official_score_claim=False,
    )
    write_new(summary_path, report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "samples",
                    "gpu_name",
                    "p95_seconds",
                    "timeouts",
                    "execution_errors",
                    "conservative_tensor_total",
                    "g5_passed",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
