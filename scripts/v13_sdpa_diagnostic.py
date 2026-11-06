"""T034 isolated efficient SDPA, six prospective routes and no model loading."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

from autopilot_state import atomic_write
from v13_continuation_diagnostic import compare
from v13_cuda_readiness import tensor_sha
from v13_runtime_origins import audit_origins, file_hash, mapped_torch_libraries

ROUTES = [
    ("D1", False),
    ("S1", True),
    ("D2", False),
    ("S2", True),
    ("D3", False),
    ("S3", True),
]
PAIRS = [("D1", "D2"), ("D1", "D3"), ("S1", "S2"), ("S1", "S3"), ("D1", "S1")]
MODULES = {
    "torch": "torch",
    "torch._C": "torch",
    "torch.nn.functional": "torch",
    "torch.nn.attention": "torch",
    "numpy": "numpy",
    "numpy._core._multiarray_umath": "numpy",
    "packaging": "packaging",
    "packaging.version": "packaging",
    "markupsafe": "markupsafe",
    "markupsafe._speedups": "markupsafe",
}
CONFIG = {
    "seed": 2026,
    "batch": 1,
    "query_heads": 16,
    "kv_heads": 4,
    "sequence": 9000,
    "head": 256,
    "amplitude": 0.125,
    "dtype": "float16",
    "device": "cuda:0",
    "scale": 0.0625,
    "groups": 4,
    "causal": True,
    "dropout": 0,
    "backward": "autograd.backward(output, upstream)",
    "profiler": "CPU operation names, forward and backward",
}


def describe(value):
    import torch

    return {
        "shape": list(value.shape),
        "stride": list(value.stride()),
        "dtype": str(value.dtype),
        "device": str(value.device),
        "sha256": tensor_sha(value),
        "finite": bool(torch.isfinite(value).all()),
        "nonzero": bool(torch.count_nonzero(value)),
        "is_leaf": value.is_leaf,
        "grad_absent": value.grad is None if value.is_leaf else None,
    }


def fixture(config):
    import torch

    generator = torch.Generator(device="cpu")
    generator.manual_seed(config["seed"])
    qshape = (
        config["batch"],
        config["query_heads"],
        config["sequence"],
        config["head"],
    )
    kvshape = (config["batch"], config["kv_heads"], config["sequence"], config["head"])
    return {
        name: (
            torch.randn(shape, generator=generator, dtype=torch.float32, device="cpu")
            * config["amplitude"]
        ).to(torch.float16)
        for name, shape in zip(
            ("q", "k", "v", "upstream"), (qshape, kvshape, kvshape, qshape), strict=True
        )
    }


@contextmanager
def deterministic(enabled):
    import torch

    before = (
        torch.are_deterministic_algorithms_enabled(),
        torch.is_deterministic_algorithms_warn_only_enabled(),
    )
    try:
        torch.use_deterministic_algorithms(enabled, warn_only=False)
        yield
    finally:
        torch.use_deterministic_algorithms(before[0], warn_only=before[1])


def effective_flags():
    import torch

    return {
        "deterministic": torch.are_deterministic_algorithms_enabled(),
        "warn_only": torch.is_deterministic_algorithms_warn_only_enabled(),
        "CUBLAS_WORKSPACE_CONFIG": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
        "threads": torch.get_num_threads(),
        "matmul_tf32": torch.backends.cuda.matmul.allow_tf32,
        "cudnn_tf32": torch.backends.cudnn.allow_tf32,
        "cudnn_deterministic": torch.backends.cudnn.deterministic,
        "cudnn_benchmark": torch.backends.cudnn.benchmark,
    }


def classify(comparisons, complete):
    if not complete:
        return "incomplete_or_failed"
    default = all(comparisons[a + "-" + b]["exact"] for a, b in PAIRS[:2])
    strict = all(comparisons[a + "-" + b]["exact"] for a, b in PAIRS[2:4])
    if default and strict:
        return "non_reproduction_on_fixture"
    if strict:
        return "isolated_default_variation_strict_exact"
    return "strict_variation_unresolved"


def run_component(
    config, output, *, operation=None, provenance_check=None, profile=True
):
    """Tests inject tiny CPU arithmetic; production directly calls efficient SDPA."""
    import torch

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "ticket": "T-034",
        "complete": False,
        "routes": [],
        "comparisons": {},
        "classification": "incomplete_or_failed",
        "quality_claim": False,
        "readiness_pass_granted": False,
        "config": config,
        "original_flags": effective_flags(),
    }
    results = {}
    baseline = None
    synchronize = lambda: (
        torch.cuda.synchronize(config["device"])
        if config["device"].startswith("cuda")
        else None
    )
    try:
        base = fixture(config)
        baseline = {k: describe(v) for k, v in base.items()}
        report["fixture"] = baseline
        if not all(x["finite"] and x["nonzero"] for x in baseline.values()):
            raise ValueError("Invalid immutable fixture")
        for name, strict in ROUTES:
            route = {"name": name, "strict": strict, "valid": False}
            report["routes"].append(route)
            if provenance_check:
                provenance_check()
            if {k: describe(v) for k, v in base.items()} != baseline:
                raise ValueError("Immutable input drift")
            leaves = {
                k: base[k].to(config["device"]).clone().detach().requires_grad_(True)
                for k in ("q", "k", "v")
            }
            upstream = base["upstream"].to(config["device"]).clone()
            route["inputs"] = {k: describe(v) for k, v in leaves.items()}
            route["upstream"] = describe(upstream)
            for key, value in route["inputs"].items():
                if (
                    value["sha256"] != baseline[key]["sha256"]
                    or not value["is_leaf"]
                    or not value["grad_absent"]
                    or value["dtype"] != "torch.float16"
                    or value["device"] != config["device"]
                    or value["shape"] != baseline[key]["shape"]
                    or value["stride"] != baseline[key]["stride"]
                ):
                    raise ValueError("Route input shape/device/bytes/leaf drift")
            if route["upstream"]["sha256"] != baseline["upstream"]["sha256"]:
                raise ValueError("Upstream drift")
            if config["device"].startswith("cuda"):
                torch.cuda.reset_peak_memory_stats(config["device"])
            synchronize()
            started = time.monotonic()
            profiler = (
                torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU])
                if profile
                else nullcontext()
            )
            with deterministic(strict), profiler as trace:
                route["forward_flags"] = effective_flags()
                if operation is None:
                    from torch.nn.attention import SDPBackend, sdpa_kernel

                    expanded = {
                        "q": leaves["q"],
                        "k": leaves["k"].repeat_interleave(config["groups"], dim=1),
                        "v": leaves["v"].repeat_interleave(config["groups"], dim=1),
                    }
                    route["expanded_inputs"] = {
                        k: describe(v) for k, v in expanded.items()
                    }
                    route["sdpa_kwargs"] = {
                        "attn_mask": None,
                        "dropout_p": 0,
                        "scale": config["scale"],
                        "is_causal": True,
                        "enable_gqa": False,
                    }
                    if any(
                        v.shape != leaves["q"].shape
                        or v.dtype != torch.float16
                        or str(v.device) != config["device"]
                        for v in expanded.values()
                    ):
                        raise ValueError("Expanded SDPA shape/device/dtype differs")
                    with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
                        route["backend_flags"] = {
                            "efficient": torch.backends.cuda.mem_efficient_sdp_enabled(),
                            "math": torch.backends.cuda.math_sdp_enabled(),
                            "flash": torch.backends.cuda.flash_sdp_enabled(),
                            "cudnn": torch.backends.cuda.cudnn_sdp_enabled(),
                        }
                        if route["backend_flags"] != {
                            "efficient": True,
                            "math": False,
                            "flash": False,
                            "cudnn": False,
                        }:
                            raise ValueError("Efficient-only backend flags differ")
                        values = torch.nn.functional.scaled_dot_product_attention(
                            expanded["q"],
                            expanded["k"],
                            expanded["v"],
                            **route["sdpa_kwargs"],
                        )
                    del expanded
                else:
                    values = operation(leaves["q"], leaves["k"], leaves["v"], name)
                route["output"] = describe(values)
                if not route["output"]["finite"]:
                    raise ValueError("Nonfinite output")
                expected = [
                    config["batch"],
                    config["query_heads"],
                    config["sequence"],
                    config["head"],
                ]
                if (
                    list(values.shape) != expected
                    or values.dtype != torch.float16
                    or str(values.device) != config["device"]
                ):
                    raise ValueError("Output shape/device/dtype differs")
                route["backward_flags"] = effective_flags()
                torch.autograd.backward(values, upstream)
                route["after_backward_flags"] = effective_flags()
                if not all(
                    route[key]["deterministic"] is strict
                    and route[key]["warn_only"] is False
                    for key in [
                        "forward_flags",
                        "backward_flags",
                        "after_backward_flags",
                    ]
                ):
                    raise ValueError(
                        "Deterministic mode did not cover forward/backward"
                    )
            synchronize()
            route["seconds"] = time.monotonic() - started
            route["timing_scope"] = (
                "Forward, backward, profiler and observation/hash overhead; first-call cost retained by route order, no speed claim"
            )
            route["gradient"] = {
                k: describe(v.grad) if v.grad is not None else None
                for k, v in leaves.items()
            }
            if not all(
                v is not None and v["finite"] and v["nonzero"]
                for v in route["gradient"].values()
            ):
                raise ValueError("Missing, nonfinite or zero leaf gradient")
            if profile:
                route["operations"] = sorted(
                    {
                        e.key
                        for e in trace.key_averages()
                        if "attention" in e.key.lower() or "sdpa" in e.key.lower()
                    }
                )
                if not {
                    "aten::_scaled_dot_product_efficient_attention",
                    "aten::_scaled_dot_product_efficient_attention_backward",
                } <= set(route["operations"]):
                    raise ValueError(
                        "Efficient-only forward/backward operation evidence missing"
                    )
                if any(
                    "flash_attention" in x
                    or "attention_math" in x
                    or "cudnn_attention" in x
                    for x in route["operations"]
                ):
                    raise ValueError("Unexpected SDPA backend fallback")
            if config["device"].startswith("cuda"):
                route["memory_bytes"] = {
                    "allocated_peak": torch.cuda.max_memory_allocated(config["device"]),
                    "reserved_peak": torch.cuda.max_memory_reserved(config["device"]),
                }
            results[name] = {
                "output": values.detach().cpu().clone(),
                **{k: v.grad.detach().cpu().clone() for k, v in leaves.items()},
            }
            if {k: describe(v) for k, v in base.items()} != baseline or any(
                tensor_sha(v) != baseline[k]["sha256"] for k, v in leaves.items()
            ):
                raise ValueError("Input changed during route")
            route["valid"] = True
            for a, b in PAIRS:
                if b == name and a in results:
                    report["comparisons"][a + "-" + b] = compare(results[a], results[b])
            atomic_write(output / "report.json", report)
            del values, leaves, upstream
        report["complete"] = True
        report["classification"] = classify(report["comparisons"], True)
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        report["restored_flags"] = effective_flags()
        report["flags_restored"] = report["restored_flags"] == report["original_flags"]
        atomic_write(output / "report.json", report)
    return report


def verify_payload(root, expected):
    root = Path(root)
    if file_hash(root / "manifest.json") != expected:
        raise ValueError("Exact component manifest approval required")
    manifest = json.loads((root / "manifest.json").read_text())
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != root / "manifest.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Component payload inventory differs")
    for name, sha in manifest["files_sha256"].items():
        path = root / name
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
            or file_hash(path) != sha
        ):
            raise ValueError("Component source pin differs")
    config = json.loads((root / "config.json").read_text())
    if config["component"] != CONFIG:
        raise ValueError("Registered component fixture differs")
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = verify_payload(args.bundle, args.approved_manifest_sha)
    if Path(__file__).resolve().parent != args.bundle.resolve():
        raise ValueError("Execute only frozen component entry point")
    for name, module in list(sys.modules.items()):
        if (args.bundle / (name + ".py")).is_file() and Path(
            module.__file__
        ).resolve() != (args.bundle / (name + ".py")).resolve():
            raise ValueError("Imported component source escaped payload")
    args.output.mkdir(parents=True, exist_ok=False)
    provenance = {"valid": False, "manifest_sha256": args.approved_manifest_sha}
    try:
        import torch

        if torch.cuda.device_count() != 2 or any(
            torch.cuda.get_device_capability(i) != (7, 5)
            or "T4" not in torch.cuda.get_device_name(i)
            for i in range(2)
        ):
            raise ValueError("Actual T4x2 worker required")
        libraries = lambda: mapped_torch_libraries(torch.__file__, "/proc/self/maps")
        provenance.update(
            audit_origins(
                config["packages"],
                MODULES,
                libraries=libraries,
                version_modules=("torch", "numpy", "packaging", "markupsafe"),
            )
        )
        provenance["gpus"] = [
            {
                "name": torch.cuda.get_device_name(i),
                "capability": list(torch.cuda.get_device_capability(i)),
            }
            for i in range(2)
        ]
        if not provenance["valid"]:
            raise ValueError("Unresolved active import provenance; no numerical work")
    except Exception as exc:
        provenance["valid"] = False
        provenance.setdefault(
            "error", {"type": type(exc).__name__, "message": str(exc)}
        )
        raise
    finally:
        atomic_write(args.output / "runtime.json", provenance)
    original_operation = torch.nn.functional.scaled_dot_product_attention

    def source_guard():
        from importlib import metadata

        verify_payload(args.bundle, args.approved_manifest_sha)
        if torch.nn.functional.scaled_dot_product_attention is not original_operation:
            raise ValueError("Active SDPA callable changed")
        for name, version in config["packages"].items():
            if metadata.version(name) != version:
                raise ValueError("Selected runtime version drift")
        for name, bound in provenance["modules"].items():
            if Path(sys.modules[name].__file__).resolve() != Path(bound["origin"]):
                raise ValueError("Imported module origin drift")
        for bound in list(provenance["modules"].values()) + provenance["libraries"]:
            if file_hash(bound["origin"]) != bound["sha256"]:
                raise ValueError("Active runtime file drift")

    run_component(
        config["component"], args.output / "component", provenance_check=source_guard
    )


if __name__ == "__main__":
    main()
