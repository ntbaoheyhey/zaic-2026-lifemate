"""Observational A/B/C continuation diagnosis; no numerical changes or model loader."""

from __future__ import annotations

import copy
import json
import os
import random
from pathlib import Path
from unittest.mock import patch

import multi_epoch_cuda as core
import v13_cuda_readiness as readiness


def clone(value):
    import torch

    if isinstance(value, torch.Tensor):
        return value.detach().cpu().clone()
    if isinstance(value, dict):
        return {k: clone(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(clone(v) for v in value)
    return copy.deepcopy(value)


def flatten(value, prefix=""):
    import torch

    if isinstance(value, torch.Tensor):
        return {prefix: value}
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            result.update(flatten(item, prefix + "/" + str(key)))
        return result
    if isinstance(value, (list, tuple)):
        result = {prefix + "/@type": type(value).__name__}
        for index, item in enumerate(value):
            result.update(flatten(item, prefix + "/" + str(index)))
        return result
    return {prefix: value}


def named_state(state, names):
    value = clone(state)
    opt = value["optimizer"]
    if len(opt["param_groups"]) != 1:
        raise ValueError("Exactly one optimizer group required")
    ids = opt["param_groups"][0]["params"]
    if len(ids) != len(names) or len(set(ids)) != len(ids):
        raise ValueError("Ordered optimizer identity changed")
    mapping = dict(zip(ids, names, strict=True))
    if set(opt["state"]) - set(mapping):
        raise ValueError("Unknown optimizer state")
    opt["state"] = {mapping[k]: v for k, v in opt["state"].items()}
    opt["param_groups"][0]["params"] = list(names)
    return value


def compare(left, right):
    """CPU-normalized exact values plus diagnostic magnitude, never a tolerance."""
    import torch

    a, b = flatten(left), flatten(right)
    result = {
        "exact": True,
        "schema_equal": set(a) == set(b),
        "tensor_differences": [],
        "scalar_differences": [],
        "missing_names": sorted(set(a) ^ set(b)),
    }
    for name in sorted(set(a) & set(b)):
        x, y = a[name], b[name]
        if isinstance(x, torch.Tensor) and isinstance(y, torch.Tensor):
            shape, dtype = x.shape == y.shape, x.dtype == y.dtype
            finite = bool(torch.isfinite(x).all() and torch.isfinite(y).all())
            exact = shape and dtype and torch.equal(x, y)
            row = {
                "name": name,
                "exact": exact,
                "shape_equal": shape,
                "dtype_equal": dtype,
                "finite": finite,
                "left_sha256": readiness.tensor_sha(x),
                "right_sha256": readiness.tensor_sha(y),
            }
            if shape and finite:
                diff = y.to(torch.float64) - x.to(torch.float64)
                norm = float(torch.linalg.vector_norm(x.to(torch.float64).reshape(-1)))
                delta = float(torch.linalg.vector_norm(diff.reshape(-1)))
                row.update(
                    changed_elements=int(torch.count_nonzero(diff)),
                    max_abs=float(diff.abs().max()) if diff.numel() else 0.0,
                    normalized_l2=delta / norm
                    if norm
                    else (0.0 if delta == 0 else None),
                    zero_reference_nonzero_delta=norm == 0 and delta != 0,
                )
            else:
                row.update(changed_elements=None, max_abs=None, normalized_l2=None)
            result["tensor_differences"].append(row)
            result["exact"] &= exact and finite
        elif (
            isinstance(x, torch.Tensor)
            or isinstance(y, torch.Tensor)
            or type(x) is not type(y)
            or x != y
        ):
            result["scalar_differences"].append(name)
            result["exact"] = False
    result["exact"] &= result["schema_equal"]
    result["changed_tensor_count"] = sum(
        not r["exact"] for r in result["tensor_differences"]
    )
    result["changed_element_count"] = sum(
        r["changed_elements"] or 0 for r in result["tensor_differences"]
    )
    result["max_abs"] = max(
        (r["max_abs"] or 0 for r in result["tensor_differences"]), default=0.0
    )
    result["zero_denominator_convention"] = (
        "normalized_l2=0 for equal zero tensors; null plus zero_reference_nonzero_delta=true for nonzero difference from zero reference"
    )
    return result


def flags(model):
    import torch

    return {
        "training": {n: m.training for n, m in model.named_modules()},
        "dropout": {
            n: float(m.p)
            for n, m in model.named_modules()
            if isinstance(m, torch.nn.Dropout)
        },
        "checkpointing": {
            n: bool(m.gradient_checkpointing)
            for n, m in model.named_modules()
            if hasattr(m, "gradient_checkpointing")
        },
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "deterministic_warn_only": torch.is_deterministic_algorithms_warn_only_enabled(),
        "cudnn_deterministic": torch.backends.cudnn.deterministic,
        "cudnn_benchmark": torch.backends.cudnn.benchmark,
        "cuda_matmul_tf32": torch.backends.cuda.matmul.allow_tf32,
        "cudnn_tf32": torch.backends.cudnn.allow_tf32,
        "threads": torch.get_num_threads(),
        "CUBLAS_WORKSPACE_CONFIG": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
        "use_cache": getattr(getattr(model, "config", None), "use_cache", None),
    }


def frozen_devices(model):
    import torch

    result = {}
    for name, value in model.named_parameters():
        if value.requires_grad:
            continue
        result[name] = str(value.device)
        quant = getattr(value, "quant_state", None)
        if quant is not None:
            result.update(
                {
                    name + ":quant_state" + key: str(item.device)
                    for key, item in flatten(quant.as_dict(packed=False)).items()
                    if isinstance(item, torch.Tensor)
                }
            )
    result.update(
        {"buffer:" + name: str(value.device) for name, value in model.named_buffers()}
    )
    return result


def capture(model, optimizer, scaler, metadata):
    import torch

    names = [n for n, p in model.named_parameters() if p.requires_grad]
    raw = {
        "trainable": {n: p for n, p in model.named_parameters() if p.requires_grad},
        "optimizer": optimizer.state_dict(),
        "scaler": scaler.state_dict(),
        "python_rng": random.getstate(),
        "torch_rng": torch.get_rng_state(),
        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
    }
    devices = {
        n: str(p.device)
        for n, p in flatten(named_optimizer_devices(raw, names)).items()
        if isinstance(p, torch.Tensor)
    }
    state = named_state(raw, names)
    return {
        "state": state,
        "devices": devices,
        "flags": flags(model),
        "frozen": readiness.frozen_fingerprint(model),
        "frozen_devices": frozen_devices(model),
        "metadata": copy.deepcopy(metadata),
    }


def named_optimizer_devices(raw, names):
    """Name live optimizer tensors without normalizing away their actual devices."""
    value = {**raw, "optimizer": dict(raw["optimizer"])}
    group = raw["optimizer"]["param_groups"][0]
    mapping = dict(zip(group["params"], names, strict=True))
    value["optimizer"]["state"] = {
        mapping[k]: v for k, v in raw["optimizer"]["state"].items()
    }
    return value


def describe(snapshot):
    import torch

    flat = flatten(snapshot["state"])
    return {
        "tensors": {
            n: {
                "shape": list(v.shape),
                "dtype": str(v.dtype),
                "intended_device": snapshot["devices"].get(n),
                "sha256": readiness.tensor_sha(v),
                "finite": bool(torch.isfinite(v).all()),
            }
            for n, v in flat.items()
            if isinstance(v, torch.Tensor)
        },
        "non_tensor_sha256": readiness.value_sha(
            {n: v for n, v in flat.items() if not isinstance(v, torch.Tensor)}
        ),
        **{
            k: snapshot[k]
            for k in ("devices", "flags", "frozen", "frozen_devices", "metadata")
        },
    }


def compare_snapshots(left, right):
    result = compare(left["state"], right["state"])
    for name in ("devices", "flags", "frozen", "frozen_devices", "metadata"):
        result[name + "_equal"] = left[name] == right[name]
        result["exact"] &= result[name + "_equal"]
    return result


def classify(comparisons):
    failed = {name for name, value in comparisons.items() if not value["exact"]}
    causes = []
    if any(name.startswith("serialization-") for name in failed):
        causes.append("serialization_mismatch")
    if "restore-C1" in failed:
        causes.append("immediate_restore_mismatch")
    if any(name in failed for name in ("A0-B0", "A0-C0", "A1-B1", "A1-C1", "A2-B2")):
        causes.append("repeated_computation_or_untracked_state")
    if not causes and "A2-C2" in failed:
        causes.append("resume_path_discrepancy")
    if any(
        name.startswith("gradients-") and not value["exact"]
        for name, value in comparisons.items()
    ):
        if "repeated_computation_or_untracked_state" not in causes and any(
            name.startswith("gradients-") and name.endswith(("-B1", "-C1", "-B2"))
            for name in failed
        ):
            causes.append("repeated_computation_or_untracked_state")
        elif not causes:
            causes.append("resume_path_discrepancy")
    return {
        "classification": "mixed"
        if len(causes) > 1
        else (
            causes[0]
            if causes
            else ("undetermined" if failed else "no_observed_divergence")
        ),
        "contributors": causes,
        "failed_comparisons": sorted(failed),
        "quality_claim": False,
        "readiness_pass_granted": False,
    }


def run_diagnostic(model, examples, plan, output, provenance, *, device, dtype):
    """Three predetermined finite routes; compact evidence survives first failure."""
    import torch

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    if plan.total_groups != 2:
        raise ValueError("Frozen two-group continuation plan required")
    initial = readiness.capture_initial(model)
    fixed = readiness.frozen_fingerprint(model)["sha256"]
    snapshots, comparisons, stages, gradients = {}, {}, [], {}
    raw_publish, raw_restore, raw_step = (
        core._publish,
        core._restore,
        torch.optim.AdamW.step,
    )
    current = {"arm": None, "group": 0}
    report = {
        "passed_finite_protocol": False,
        "plan": plan.to_dict(),
        "comparisons": comparisons,
        "completed_routes": stages,
        "limitations": [
            "Arbitrary non-tensor module state is not serialized by the unchanged core; hidden-state or kernel attribution is not established",
            "Frozen values are checked by per-name exact hashes; a frozen mutation aborts without a tolerance",
        ],
        "first_observed_state_mismatch": None,
    }

    def emit(kind, value):
        with (output / "audit.jsonl").open("a") as stream:
            stream.write(readiness.canonical({"kind": kind, **value}) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def record_comparison(name, value):
        comparisons[name] = value
        if not value["exact"] and report["first_observed_state_mismatch"] is None:
            report["first_observed_state_mismatch"] = name
        emit("comparison", {"name": name, "comparison": value})

    def compare_boundary(key):
        anchor = "A" + key[1:]
        if key[0] in ("B", "C") and anchor in snapshots:
            record_comparison(
                anchor + "-" + key, compare_snapshots(snapshots[anchor], snapshots[key])
            )

    def observed_step(optimizer, *args, **kwargs):
        current["group"] += 1
        key = current["arm"] + str(current["group"])
        named = {n: p.grad for n, p in model.named_parameters() if p.requires_grad}
        if any(v is None or not bool(torch.isfinite(v).all()) for v in named.values()):
            raise ValueError("Nonfinite or missing observed gradient")
        gradients[key] = clone(named)
        emit(
            "gradients",
            {
                "boundary": key,
                "tensors": {
                    n: {
                        "sha256": readiness.tensor_sha(v),
                        "shape": list(v.shape),
                        "dtype": str(v.dtype),
                        "device": str(v.device),
                    }
                    for n, v in named.items()
                },
            },
        )
        anchor = "A" + str(current["group"])
        if key[0] in ("B", "C") and anchor in gradients:
            record_comparison(
                "gradients-" + anchor + "-" + key,
                compare(gradients[anchor], gradients[key]),
            )
        return raw_step(optimizer, *args, **kwargs)

    def metadata(kwargs):
        return {
            "identity": kwargs["identity"],
            "plan": kwargs["plan"].to_dict(),
            "cursor": kwargs["cursor"].to_dict(),
            "journal": kwargs["rows"],
        }

    def observed_publish(path, **kwargs):
        key = current["arm"] + str(kwargs["cursor"].attempted_updates)
        live = capture(
            kwargs["model"], kwargs["optimizer"], kwargs["scaler"], metadata(kwargs)
        )
        if live["frozen"]["sha256"] != fixed:
            raise ValueError("Frozen state mutation before checkpoint")
        snapshots[key] = live
        emit("live_boundary", {"boundary": key, "snapshot": describe(live)})
        compare_boundary(key)
        raw_publish(path, **kwargs)
        document = json.loads((path / "checkpoint.json").read_text())
        if readiness.digest(path / "state.pt") != document["state_sha256"]:
            raise ValueError("Serialized checkpoint integrity failed")
        state = torch.load(path / "state.pt", map_location="cpu", weights_only=True)
        names = document["identity"]["optimizer_parameter_names"]
        serialized = named_state(state, names)
        compared = compare(live["state"], serialized)
        compared["metadata_equal"] = live["metadata"] == {
            name: document[name] for name in ("identity", "plan", "cursor", "journal")
        }
        compared["exact"] &= compared["metadata_equal"]
        record_comparison("serialization-" + key, compared)
        emit(
            "serialization",
            {
                "boundary": key,
                "comparison": compared,
                "normalization": "Loaded tensors CPU-normalized; intended live devices recorded separately",
            },
        )

    def observed_restore(path, **kwargs):
        result = raw_restore(path, **kwargs)
        cursor, rows = result
        live = capture(
            kwargs["model"],
            kwargs["optimizer"],
            kwargs["scaler"],
            {
                "identity": kwargs["identity"],
                "plan": kwargs["plan"].to_dict(),
                "cursor": cursor.to_dict(),
                "journal": rows,
            },
        )
        if live["frozen"]["sha256"] != fixed:
            raise ValueError("Frozen mutation after restore")
        snapshots["restored-C1"] = live
        record_comparison("restore-C1", compare_snapshots(snapshots["C1"], live))
        emit(
            "post_restore",
            {
                "boundary": "C1",
                "snapshot": describe(live),
                "comparison": comparisons["restore-C1"],
            },
        )
        return result

    def run(arm, **kwargs):
        current["arm"] = arm
        current["group"] = 1 if kwargs.get("resume") else 0
        readiness.reset_initial(model, initial)
        result = readiness.observed_run(
            model,
            examples,
            plan,
            output / arm,
            provenance=provenance,
            reduction="sequence_mean",
            device=device,
            dtype=dtype,
            **kwargs,
        )
        stages.append(
            {
                "arm": arm,
                "resume": bool(kwargs.get("resume")),
                "observations": result["observations"],
            }
        )

    try:
        with (
            patch.object(core, "_publish", observed_publish),
            patch.object(core, "_restore", observed_restore),
            patch.object(torch.optim.AdamW, "step", observed_step),
        ):
            run("A")
            run("B")
            run("C", stop_after=1)
            run("C", resume=output / "C" / "attempt-000001")
        report["passed_finite_protocol"] = True
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        for left, right in (
            ("A0", "B0"),
            ("A0", "C0"),
            ("A1", "B1"),
            ("A1", "C1"),
            ("A2", "B2"),
            ("A2", "C2"),
        ):
            if left in snapshots and right in snapshots:
                comparisons[left + "-" + right] = compare_snapshots(
                    snapshots[left], snapshots[right]
                )
        report["diagnosis"] = (
            classify(comparisons)
            if report["passed_finite_protocol"]
            else {
                "classification": "incomplete_finite_failure",
                "quality_claim": False,
                "readiness_pass_granted": False,
            }
        )
        report["boundary_order"] = list(snapshots)
        with (output / "report.json").open("x") as stream:
            stream.write(readiness.canonical(report) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    return report


PARENT_MANIFEST_SHA = "e301bdd0033b65a4caf0b0bb6023792d00845948b158916e921f08f128a9f297"
EXTRA_FILES = {
    "v13_continuation_diagnostic.py",
    "parent-manifest.json",
    "parent-config.json",
    "diagnostic.json",
}


def verify_payload(root):
    """Bind the unchanged T030 recipe and the new closed observational source."""
    root = Path(root).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    expected = readiness.PAYLOAD_FILES | EXTRA_FILES
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    if set(manifest["files_sha256"]) != expected or actual != expected | {
        "manifest.json"
    }:
        raise ValueError("Closed diagnostic payload inventory differs")
    for name, sha in manifest["files_sha256"].items():
        path = root / name
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(root)
            or readiness.digest(path) != sha
        ):
            raise ValueError("Diagnostic payload integrity failed")
    if readiness.digest(root / "parent-manifest.json") != PARENT_MANIFEST_SHA:
        raise ValueError("Parent T030 manifest differs")
    parent = json.loads((root / "parent-manifest.json").read_text())
    if set(parent["files_sha256"]) != readiness.PAYLOAD_FILES:
        raise ValueError("Parent inventory differs")
    for name, sha in parent["files_sha256"].items():
        path = root / ("parent-config.json" if name == "config.json" else name)
        if readiness.digest(path) != sha:
            raise ValueError("Inherited numerical recipe changed")
    config = json.loads((root / "config.json").read_text())
    original = json.loads((root / "parent-config.json").read_text())
    if config != {
        **original,
        "ticket": "T-033",
        "purpose": "continuation-diagnosis-only",
    }:
        raise ValueError("Only diagnostic ticket/purpose may change")
    vocabulary = json.loads((root / "vocabulary.json").read_text())
    document = json.loads((root / "synthetic.json").read_text())
    readiness.verify_sequences(document, vocabulary["ids"], vocabulary["special_ids"])
    rows = [r for r in document["rows"] if r["length"] == 9000]
    pins = {
        "data": readiness.value_sha(document),
        "code": readiness.digest(root / "v13_cuda_readiness.py"),
        "render": readiness.value_sha("random-integers-only"),
    }
    plan = readiness.plan_for(rows, 2, pins)
    diagnostic = json.loads((root / "diagnostic.json").read_text())
    if diagnostic != {
        "ticket": "T-033",
        "parent_manifest_sha256": PARENT_MANIFEST_SHA,
        "plan": plan.to_dict(),
        "reduction": "sequence_mean",
        "arms": ["A-uninterrupted", "B-uninterrupted", "C-first", "C-restored"],
        "row_ids": [r["id"] for r in rows],
        "repeat_ladder": False,
    }:
        raise ValueError("Predetermined diagnostic schedule differs")
    return config, document, rows, plan


def main():
    import argparse
    import importlib.metadata
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    args = parser.parse_args()
    if readiness.digest(args.bundle / "manifest.json") != args.approved_manifest_sha:
        raise ValueError("Launch manifest differs from independently approved pin")
    config, document, rows, plan = verify_payload(args.bundle)
    if Path(__file__).resolve().parent != args.bundle.resolve():
        raise ValueError("Execute only the pinned diagnostic payload")
    if args.output.exists():
        raise FileExistsError(args.output)
    import torch
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    token_audit = readiness.verify_runtime_tokenizer(
        document, tokenizer, args.model, config["model_files"]
    )
    runtime = {
        "python": sys.version,
        "fullpip": {
            d.metadata["Name"]: d.version for d in importlib.metadata.distributions()
        },
        "manifest_sha256": args.approved_manifest_sha,
        "tokenizer_contract": token_audit,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.with_suffix(".preload.json").open("x") as stream:
        stream.write(readiness.canonical(runtime) + "\n")
    try:
        model, audit = readiness.load_foundation(args.model, config)
    except Exception as exc:
        with args.output.with_suffix(".load-error.json").open("x") as stream:
            stream.write(
                readiness.canonical({"type": type(exc).__name__, "message": str(exc)})
                + "\n"
            )
        raise
    runtime.update(audit)
    with args.output.with_suffix(".runtime.json").open("x") as stream:
        stream.write(readiness.canonical(runtime) + "\n")
    run_diagnostic(
        model,
        [(r["tokens"], r["offset"]) for r in rows],
        plan,
        args.output,
        {"manifest_sha256": args.approved_manifest_sha},
        device="cuda:0",
        dtype=torch.float16,
    )


if __name__ == "__main__":
    main()
