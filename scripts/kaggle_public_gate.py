"""Bind public preparation and smoke to one measured CUDA release candidate."""

import ast
import hashlib
import json
from pathlib import Path

from kaggle_public_shards import require_public_reference


def frozen_backend_plan(
    notebook, deployment, gate_run, gate_report, package, *, trial_authorization=None
):
    """Read literal notebook settings without executing notebook/model code."""
    require_public_reference(gate_run, gate_report, trial_authorization)
    notebook, package = Path(notebook), Path(package)
    meta = json.loads((package / "package.json").read_text())
    template_hash = hashlib.sha256((package / "package.json").read_bytes()).hexdigest()
    projected = meta
    if "model" in meta.get("merged_checkpoints", {}):
        from stage_kaggle_llm import staged_manifest

        projected = staged_manifest(meta)
        template_hash = hashlib.sha256(
            (
                json.dumps(projected, ensure_ascii=False, indent=2, allow_nan=False)
                + "\n"
            ).encode()
        ).hexdigest()
    if (
        hashlib.sha256(notebook.read_bytes()).hexdigest()
        != deployment["notebook_sha256"]
        or deployment["samples"] != gate_run["samples"]
        or deployment["id"] != gate_report["id"]
        or template_hash != deployment["frozen_package_sha256"]
        or gate_report["template_sha256"] != deployment["frozen_package_sha256"]
    ):
        raise ValueError("Release must use the exact notebook and template of the gate")
    external = deployment.get("external_weights", {})
    omitted = set()
    for name, spec in external.items():
        relative = name.removeprefix("package/")
        if (
            not name.startswith("package/")
            or not relative.endswith(".safetensors")
            or meta["files_sha256"].get(relative) != spec.get("sha256")
        ):
            raise ValueError("External weights differ from the frozen template")
        omitted.add(relative)
    actual = {
        str(p.relative_to(package))
        for p in package.rglob("*")
        if p.is_file() and p.name != "package.json" and "__pycache__" not in p.parts
    }
    if actual != set(meta["files_sha256"]) - omitted:
        raise ValueError("Frozen package inventory changed")
    for name, expected in meta["files_sha256"].items():
        target = (package / name).resolve()
        if (
            not target.is_relative_to(package.resolve())
            or (
                name not in omitted
                and hashlib.sha256(target.read_bytes()).hexdigest() != expected
            )
            or gate_run["source_sha256"].get(name) != expected
        ):
            raise ValueError("Frozen package differs from the measured source")
    if any(
        gate_run["source_sha256"].get(k) != v
        for k, v in projected["files_sha256"].items()
    ):
        raise ValueError("Staged main differs from the measured model files")
    settings = {}
    names = {
        "ENTRYPOINT",
        "SAMPLES",
        "ARMS",
        "CUDA_ATTENTION",
        "LINEAR_KERNELS",
        "FAST_REQUIREMENTS",
        "FAST_ARM",
    }
    for cell in json.loads(notebook.read_text())["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in names:
                    if target.id in settings:
                        raise ValueError("Ambiguous notebook backend settings")
                    settings[target.id] = ast.literal_eval(node.value)
    if (
        set(settings) != names
        or settings["SAMPLES"] != deployment["samples"]
        or settings["ARMS"] != ["b1"]
        or settings["FAST_ARM"] != "b1-fla"
        or settings["LINEAR_KERNELS"] != "fla"
        or settings["FAST_REQUIREMENTS"]
        != ["flash-linear-attention==0.6.0", "fla-core==0.6.0"]
        or settings["CUDA_ATTENTION"]
        != gate_run["config"]["device"]["attention_backend"]
        or settings["ENTRYPOINT"]
        not in {
            "submission_entrypoint.py",
            "cuda_warmup.py",
            "cuda_cached.py",
            "cuda_prefill2048.py",
            "cuda_exact_cache.py",
            "cuda_fla_conv.py",
        }
        or "scripts/" + settings["ENTRYPOINT"] not in meta["files_sha256"]
    ):
        raise ValueError("Unsupported or mismatched measured CUDA backend")
    dtype_policy = gate_run["config"]["device"].get("dtype_policy")
    if dtype_policy not in {None, "auto", "float16", "bfloat16"}:
        raise ValueError("Unsupported measured CUDA dtype policy")
    result = {
        "entrypoint": "scripts/" + settings["ENTRYPOINT"],
        "cuda_attention": settings["CUDA_ATTENTION"],
        "cuda_dtype": dtype_policy,
        "requirements": settings["FAST_REQUIREMENTS"],
        "gate_run_fingerprint": gate_report["gate_run_fingerprint"],
    }
    if gate_report["gate"].get("policy") == "kaggle-retrieval-v11":
        from score_retrieval_audio import expected_pin

        arm = gate_report["retrieval"]["arm"]
        stages = deployment.get("stages", [])
        if (
            len(stages) != 1
            or stages[0].get("phase") != "audio152"
            or stages[0].get("samples") != 152
            or stages[0].get("arms") != meta.get("retrieval_arms")
            or arm not in meta.get("retrieval_arms", [])
            or gate_report["retrieval"]["pin"] != expected_pin(meta, arm)
            or "scripts/retrieval_submission_entrypoint.py" not in meta["files_sha256"]
        ):
            raise ValueError(
                "Public retrieval policy differs from the measured package"
            )
        result.update(
            entrypoint="scripts/retrieval_submission_entrypoint.py", retrieval_arm=arm
        )
    return result


def validate_public_smoke(
    summary, run, gate_run, gate_report, *, trial_authorization=None
):
    """Five real dev-A samples must finish on the exact gated runtime/source."""
    require_public_reference(gate_run, gate_report, trial_authorization)
    if (
        summary.get("samples") != 5
        or run.get("samples") != 5
        or run.get("status") != "complete"
        or run.get("mode") != "live-audio"
        or run.get("transcripts_sha256") is not None
        or run["config"].get("split") != "train"
        or summary.get("execution_errors") != 0
        or summary.get("uncertain_tool_calls") != 0
        or summary.get("validation", {}).get("unknown_state_hashes") != 0
        or summary.get("watchdog_seconds") != 30
    ):
        raise ValueError("Public inference requires complete smoke5 with actual calls")
    for key in ("source_sha256", "models"):
        if run.get(key) != gate_run.get(key):
            raise ValueError("Public smoke differs from the gated source/model")
    for key in ("controller", "device", "package_sha256"):
        if run["config"].get(key) != gate_run["config"].get(key):
            raise ValueError("Public smoke differs from the gated runtime")
    return "PASS_WITH_TIMEOUT_WARNINGS" if summary.get("timeouts") else "PASS"
