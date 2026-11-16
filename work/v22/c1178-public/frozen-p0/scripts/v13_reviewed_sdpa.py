"""T036 provenance wrapper; inherited T034 numerical component stays unchanged."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import v13_provenance_probe as p
from v13_reviewed_image import accept_modules, cuda_evidence
from v13_sdpa_diagnostic import run_component, verify_payload


def guarded_component(output, operation, guard):
    """Retain component and final source errors, including the last route."""
    evidence = {"valid": False, "guard_attempted": False}
    try:
        return operation()
    except Exception as exc:
        evidence["component_error"] = p.error(exc)
        raise
    finally:
        evidence["guard_attempted"] = True
        try:
            guard()
            evidence["valid"] = True
        except Exception as exc:
            evidence["error"] = p.error(exc)
            raise
        finally:
            p.atomic(Path(output) / "source-after.json", evidence)


def execute(config, output, *, observe=None, dependency_observer=None, component=None):
    """Injected CPU observers test orchestration without public runtime imports."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = {
        "ticket": "T-036",
        "complete": False,
        "readiness_granted": False,
        "quality_claim": False,
        "component_started": False,
    }
    before = None
    attempted = False
    try:
        runtime = (
            observe(output)
            if observe
            else p.observe(
                "runtime-before", config["packages"], output, import_modules=True
            )
        )
        acceptance = accept_modules(runtime)
        p.atomic(output / "runtime-acceptance.json", acceptance)
        if not acceptance["valid"]:
            raise ValueError("Reviewed runtime acceptance failed before arithmetic")
        dependency_observer = dependency_observer or (
            lambda phase, previous: cuda_evidence(
                config["packages"], output / (phase + ".json"), previous=previous
            )
        )
        before = dependency_observer("cuda-before", None)
        if not before["valid"]:
            raise ValueError("CUDA provenance failed before arithmetic")
        attempted = True
        summary["component_started"] = True
        result = (
            component(output, runtime)
            if component
            else run_component(config["component"], output / "component")
        )
        summary["component_complete"] = result["complete"]
        summary["classification"] = result["classification"]
    except Exception as exc:  # noqa: BLE001 - preserve failed component evidence
        summary["error"] = p.error(exc)
    finally:
        if attempted:
            try:
                after = dependency_observer("cuda-after", before)
                summary["post_cuda_valid"] = after["valid"]
                if not after["valid"]:
                    raise ValueError("Post-route CUDA evidence unresolved")
            except Exception as exc:  # noqa: BLE001
                summary["post_cuda_error"] = p.error(exc)
        summary["complete"] = bool(
            summary.get("component_complete")
            and summary.get("post_cuda_valid")
            and "error" not in summary
            and "post_cuda_error" not in summary
        )
        if not summary["complete"]:
            summary["classification"] = "incomplete_or_failed"
        p.atomic(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = verify_payload(args.bundle, args.approved_manifest_sha)
    if Path(__file__).resolve().parent != args.bundle.resolve():
        raise ValueError("Execute frozen T036 entry point only")
    for name, module in list(sys.modules.items()):
        if (args.bundle / (name + ".py")).is_file() and Path(
            module.__file__
        ).resolve() != (args.bundle / (name + ".py")).resolve():
            raise ValueError("Source import escaped frozen bundle")

    def observe(output):
        import torch

        if torch.cuda.device_count() != 2 or any(
            torch.cuda.get_device_capability(i) != (7, 5)
            or "T4" not in torch.cuda.get_device_name(i)
            for i in range(2)
        ):
            raise ValueError("Actual T4x2 required before numerical work")
        p.atomic(
            output / "gpus.json",
            [
                {
                    "name": torch.cuda.get_device_name(i),
                    "capability": list(torch.cuda.get_device_capability(i)),
                }
                for i in range(2)
            ],
        )
        return p.observe(
            "runtime-before", config["packages"], output, import_modules=True
        )

    def component(output, runtime):
        import torch

        original = torch.nn.functional.scaled_dot_product_attention

        def guard():
            from importlib import metadata

            verify_payload(args.bundle, args.approved_manifest_sha)
            if torch.nn.functional.scaled_dot_product_attention is not original:
                raise ValueError("Active SDPA callable changed")
            for name, version in config["packages"].items():
                if metadata.version(name) != version:
                    raise ValueError("Selected runtime version drift")
            bindings = []
            for name, module in runtime["modules"].items():
                active = sys.modules[name]
                if (
                    Path(active.__file__).resolve() != Path(module["file"]).resolve()
                    or Path(active.__spec__.origin).resolve()
                    != Path(module["file"]).resolve()
                ):
                    raise ValueError("Active module origin drift")
                bindings.append(module["binding"])
            bindings.extend(item["binding"] for item in runtime["libraries"])
            for binding in bindings:
                if not p.same_file(
                    binding["actual"], p.fingerprint(binding["actual"]["resolved_path"])
                ):
                    raise ValueError("Active runtime source/library drift")
            for row in runtime["distributions"]:
                if row.get("record_stable"):
                    actual = p.fingerprint(row["record"]["path"])
                    if (
                        actual.get("status") != "ok"
                        or actual.get("sha256") != row["record"]["sha256"]
                    ):
                        raise ValueError("Runtime RECORD changed")
            for path, original_image in runtime["image"].items():
                if p.bounded_text(Path(path), p.LIMITS["image"]) != original_image:
                    raise ValueError("Reviewed image identity changed")

        return guarded_component(
            output,
            lambda: run_component(
                config["component"], output / "component", provenance_check=guard
            ),
            guard,
        )

    result = execute(config, args.output, observe=observe, component=component)
    if not result["complete"]:
        raise RuntimeError("T036 incomplete or failed; see durable reports")


if __name__ == "__main__":
    main()
