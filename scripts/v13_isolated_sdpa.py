"""T039 child: isolated official provenance gates unchanged six-route arithmetic."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import v13_isolated_runtime as isolated
import v13_provenance_probe as p
import v13_startup_evidence as startup
from v13_runtime_lock import validate_closure
from v13_sdpa_diagnostic import run_component, verify_payload


def execute(
    output, *, observe, source_guard, operation, device_gate, prepare=lambda: None
):
    """Independent final guards run on success and every prior error path."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = {
        "ticket": "T-039",
        "complete": False,
        "component_started": False,
        "readiness_granted": False,
        "quality_claim": False,
    }
    before = None
    try:
        prepare()
        source_guard()
        device_gate()
        before = observe("before", None)
        summary["startup_kind"] = before.get("startup", {}).get("kind")
        if not before["accepted"]:
            raise ValueError("Complete isolated provenance gate failed")
        summary["component_started"] = True
        result = operation()
        summary["component_complete"] = result["complete"]
        summary["classification"] = result["classification"]
    except Exception as exc:  # noqa: BLE001
        summary["error"] = p.error(exc)
    finally:
        try:
            after = observe("after", before)
            if "startup_kind" not in summary:
                summary["startup_kind"] = after.get("startup", {}).get("kind")
            summary["final_provenance_accepted"] = after["accepted"]
            if not after["accepted"]:
                raise ValueError("Final isolated provenance gate failed")
        except Exception as exc:  # noqa: BLE001
            summary["final_provenance_error"] = p.error(exc)
        try:
            source_guard()
            summary["final_sources_accepted"] = True
        except Exception as exc:  # noqa: BLE001
            summary["final_source_error"] = p.error(exc)
        summary["complete"] = bool(
            summary.get("component_complete")
            and summary.get("final_provenance_accepted")
            and summary.get("final_sources_accepted")
            and "error" not in summary
            and "final_provenance_error" not in summary
            and "final_source_error" not in summary
        )
        if not summary["complete"]:
            summary["classification"] = "incomplete_or_failed"
        p.atomic(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "references", "pip-check", "venv", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("approved-manifest-sha", "references-sha", "pip-check-sha"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    config = verify_payload(args.bundle, args.approved_manifest_sha)
    closure = json.loads((args.bundle / "closure.json").read_text())
    validate_closure(closure, (args.bundle / "requirements.txt").read_text())
    if (
        p.fingerprint(args.references)["sha256"] != args.references_sha
        or p.fingerprint(args.pip_check)["sha256"] != args.pip_check_sha
    ):
        raise ValueError("Installer reference/closure receipt changed")
    references = json.loads(args.references.read_text())
    pip_check = json.loads(args.pip_check.read_text())
    if (
        pip_check["returncode"] != 0
        or pip_check["stdout"].strip() != "No broken requirements found."
    ):
        raise ValueError("Actual isolated pip check not satisfied")
    isolated.check_startup(references)
    site = args.venv.resolve() / "lib" / "python3.13" / "site-packages"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    modules = {}
    active_sdpa = None
    source_snapshots = {}
    startup_snapshots = {}

    def prepare():
        nonlocal active_sdpa
        p.atomic(
            args.output / "process.json",
            isolated.process_evidence(args.venv, args.bundle, site),
        )
        p.atomic(args.output / "startup-state.json", isolated.startup_state(site))
        initial_startup = startup.observe(pip_check)
        p.atomic(args.output / "startup-preimport.json", initial_startup)
        startup_snapshots.update(initial_startup["tracked"])
        if not initial_startup["accepted"]:
            raise ValueError("Inherited startup evidence gate failed")
        preimport = isolated.observe(
            closure,
            references,
            site,
            args.output / "preimport.json",
            collect_active=False,
        )
        source_snapshots.update(preimport["tracked"])
        if not preimport["accepted"]:
            raise ValueError("Pre-import isolated metadata gate failed")
        modules.update(isolated.import_fixed_modules())
        active_sdpa = modules["torch"].nn.functional.scaled_dot_product_attention

    def source_guard():
        verify_payload(args.bundle, args.approved_manifest_sha)
        for name, module in list(sys.modules.items()):
            source = args.bundle / (name + ".py")
            if (
                source.is_file()
                and Path(getattr(module, "__file__", "")).resolve() != source.resolve()
            ):
                raise ValueError("Payload module origin changed")
        isolated.process_evidence(args.venv, args.bundle, site)
        isolated.startup_state(site)
        current_startup = startup.observe(
            pip_check, previous={"tracked": startup_snapshots}
        )
        if not current_startup["accepted"]:
            raise ValueError("Inherited startup state/source changed")
        if (
            p.fingerprint(args.references)["sha256"] != args.references_sha
            or p.fingerprint(args.pip_check)["sha256"] != args.pip_check_sha
        ):
            raise ValueError("Pinned installer evidence drift")
        if (
            "torch" in modules
            and modules["torch"].nn.functional.scaled_dot_product_attention
            is not active_sdpa
        ):
            raise ValueError("Active SDPA callable changed")
        for name, module in modules.items():
            if sys.modules.get(name) is not module:
                raise ValueError("Fixed module object changed")
        for path, original in source_snapshots.items():
            if not p.same_file(original, p.fingerprint(path)):
                raise ValueError("Observed source/metadata drift")

    def observe(phase, previous):
        result = isolated.observe(
            closure,
            references,
            site,
            args.output / (phase + ".json"),
            previous=previous,
            require_dynamic=True,
            require_triton=phase == "after",
        )
        startup_result = startup.observe(
            pip_check, previous={"tracked": startup_snapshots}
        )
        p.atomic(args.output / ("startup-" + phase + ".json"), startup_result)
        result["startup"] = startup_result
        result["accepted"] = result["accepted"] and startup_result["accepted"]
        p.atomic(args.output / (phase + ".json"), result)
        if phase == "before":
            source_snapshots.update(
                {
                    path: value
                    for path, value in result["tracked"].items()
                    if ".so" not in Path(path).name
                }
            )
        return result

    def device_gate():
        torch = modules["torch"]
        if torch.cuda.device_count() != 2 or any(
            torch.cuda.get_device_capability(i) != (7, 5)
            or "T4" not in torch.cuda.get_device_name(i)
            for i in range(2)
        ):
            raise ValueError("Actual T4x2 required before arithmetic")
        p.atomic(
            args.output / "gpus.json",
            [
                {
                    "name": torch.cuda.get_device_name(i),
                    "capability": list(torch.cuda.get_device_capability(i)),
                }
                for i in range(2)
            ],
        )

    result = execute(
        args.output,
        prepare=prepare,
        observe=observe,
        source_guard=source_guard,
        device_gate=device_gate,
        operation=lambda: run_component(
            config["component"],
            args.output / "component",
            provenance_check=source_guard,
        ),
    )
    if not result["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
