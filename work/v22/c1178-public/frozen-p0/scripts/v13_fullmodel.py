"""T048 paired full-model observations with source-bound generated extensions."""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

import v13_fullmodel_contract as contract
import v13_provenance_probe as p

MODES = {"default": False, "strict": True}
POLICY_BOOLEANS = {
    "deterministic",
    "warn_only",
    "fill_uninitialized_memory",
    "effective_fill",
    "inductor_present",
    "inductor_deterministic",
}
POLICY_ENVIRONMENT = {
    "CUBLAS_WORKSPACE_CONFIG",
    "TORCHINDUCTOR_DETERMINISTIC",
    "FLA_DISABLE_BACKEND_DISPATCH",
}
POLICY_DERIVATIVES = {"deterministic", "effective_fill", "inductor_deterministic"}


def policy(torch):
    """Observe imported configuration without imports or RNG draws."""
    inductor = sys.modules.get("torch._inductor.config")
    deterministic = torch.are_deterministic_algorithms_enabled()
    fill = torch.utils.deterministic.fill_uninitialized_memory
    return {
        "deterministic": deterministic,
        "warn_only": torch.is_deterministic_algorithms_warn_only_enabled(),
        "fill_uninitialized_memory": fill,
        "effective_fill": bool(deterministic and fill),
        "inductor_present": inductor is not None,
        "inductor_deterministic": None if inductor is None else inductor.deterministic,
        "CUBLAS_WORKSPACE_CONFIG": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
        "TORCHINDUCTOR_DETERMINISTIC": os.environ.get("TORCHINDUCTOR_DETERMINISTIC"),
        "FLA_DISABLE_BACKEND_DISPATCH": os.environ.get("FLA_DISABLE_BACKEND_DISPATCH"),
    }


def loaded_state(model, modules):
    """Hash the actual freshly loaded state before setting the treatment mode."""
    torch = modules["torch"]
    diagnostic = modules["v13_continuation_diagnostic"]
    readiness = modules["v13_cuda_readiness"]
    values = diagnostic.flatten(readiness.capture_initial(model))
    return {
        "tensors": {
            name: {
                "shape": list(value.shape),
                "dtype": str(value.dtype),
                "sha256": readiness.tensor_sha(value),
                "finite": bool(torch.isfinite(value).all()),
            }
            for name, value in values.items()
            if isinstance(value, torch.Tensor)
        },
        "non_tensor_sha256": readiness.value_sha(
            {
                name: value
                for name, value in values.items()
                if not isinstance(value, torch.Tensor)
            }
        ),
        "placements": {
            name: str(value.device) for name, value in model.named_parameters()
        },
        "frozen": readiness.frozen_fingerprint(model),
        "frozen_devices": diagnostic.frozen_devices(model),
        "flags": diagnostic.flags(model),
        "policy": policy(torch),
    }


def verify_policy(value, expected):
    """Validate the nine observed fields and three source-defined derivatives."""
    if (
        not isinstance(value, dict)
        or set(value) != POLICY_BOOLEANS | POLICY_ENVIRONMENT
    ):
        raise ValueError("Outer policy field inventory differs")
    if any(type(value[key]) is not bool for key in POLICY_BOOLEANS):
        raise ValueError("Outer policy boolean type differs")
    if any(
        value[key] is not None and not isinstance(value[key], str)
        for key in POLICY_ENVIRONMENT
    ):
        raise ValueError("Outer policy environment type differs")
    if (
        value["deterministic"] is not expected
        or value["warn_only"] is not False
        or value["effective_fill"]
        is not (expected and value["fill_uninitialized_memory"])
        or value["inductor_present"] is not True
        or value["inductor_deterministic"] is not expected
    ):
        raise ValueError("Outer deterministic policy or checked derivative differs")
    return {key: item for key, item in value.items() if key not in POLICY_DERIVATIVES}


def verify_mode_policies(records, expected):
    """Require exact policy equality at set, before and after boundaries."""
    if set(records) != {"set", "before", "after"}:
        raise ValueError("Outer policy boundary inventory differs")
    for value in records.values():
        verify_policy(value, expected)
        if value != records["set"]:
            raise ValueError("Outer policy changed within mode")
    return records["set"]


def verify_policies(default, strict):
    """Compare both modes after validating their exact policy derivatives."""
    normalized = [verify_policy(default, False), verify_policy(strict, True)]
    if normalized[0] != normalized[1]:
        raise ValueError("Outer policies differ outside checked derivatives")
    return {"equal_except_checked_derivatives": True}


def execute_mode(
    output,
    mode,
    *,
    prepare,
    load,
    capture,
    set_mode,
    observe,
    guard,
    operation,
    finalize=None,
):
    """Retain both independent final guards after any loading or route failure."""
    if mode not in MODES:
        raise ValueError("Unregistered comparison mode")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = {
        "ticket": "T-044",
        "mode": mode,
        "complete": False,
        "readiness_granted": False,
        "quality_claim": False,
        "loaded": False,
    }
    started = time.monotonic()
    before = None
    try:
        prepare()
        guard()
        load()
        summary["loaded"] = True
        p.atomic(output / "loaded-initial.json", capture())
        set_mode(MODES[mode])
        before = observe("before", None, True)
        summary["startup_kind"] = before.get("startup", {}).get("kind")
        if not before["accepted"]:
            raise ValueError("Full-model active provenance gate failed")
        guard()
        summary["diagnostic_started"] = True
        result = operation()
        summary["finite_protocol_complete"] = result["passed_finite_protocol"]
        summary["numerical_classification"] = result["diagnosis"]["classification"]
    except Exception as exc:  # noqa: BLE001 - durable evidence precedes failure
        summary["error"] = p.error(exc)
    finally:
        try:
            after = observe("after", before, summary["loaded"])
            summary.setdefault("startup_kind", after.get("startup", {}).get("kind"))
            summary["final_provenance_accepted"] = after["accepted"]
            if not after["accepted"]:
                raise ValueError("Final full-model provenance gate failed")
        except Exception as exc:  # noqa: BLE001
            summary["final_provenance_error"] = p.error(exc)
        try:
            guard()
            summary["final_sources_accepted"] = True
        except Exception as exc:  # noqa: BLE001
            summary["final_source_error"] = p.error(exc)
        if finalize is not None:
            try:
                generated_final = finalize()
                summary["generated_final"] = {
                    key: generated_final.get(key)
                    for key in ("accepted", "pid", "mode", "journal_sha256")
                }
                if not generated_final["accepted"]:
                    raise ValueError("Generated lifecycle finalization refused")
            except Exception as exc:  # noqa: BLE001 - retain all earlier guards
                summary["generated_final_error"] = p.error(exc)
        summary["complete"] = bool(
            summary.get("finite_protocol_complete")
            and summary.get("final_provenance_accepted")
            and summary.get("final_sources_accepted")
            and not any(key.endswith("error") for key in summary)
        )
        summary["classification"] = (
            summary["numerical_classification"]
            if summary["complete"]
            else "incomplete_or_failed"
        )
        summary["seconds"] = time.monotonic() - started
        p.atomic(output / "summary.json", summary)
    return summary


def run_child(args, inner, settings):
    import v13_fullmodel_selectors as selectors
    import v13_isolated_runtime as isolated
    import v13_startup_evidence as startup
    from v13_combined_runtime import CombinedRuntime as GeneratedRuntime
    from v13_runtime_lock import validate_closure

    bundle, output = args.bundle.resolve(), args.output
    config, document, rows, plan = inner["v13_continuation_diagnostic"].verify_payload(
        bundle / "inner"
    )
    closure = json.loads((bundle / "closure.json").read_text())
    validate_closure(closure, (bundle / "requirements.txt").read_text())
    effective = json.loads((bundle / "loader-manifest.json").read_text())
    projection = contract.verify_loader(
        config, effective, closure, settings["projection"]
    )
    if (
        contract.sha256(bundle / "loader-manifest.json")
        != settings["loader_manifest_sha256"]
    ):
        raise ValueError("Effective loader manifest pin differs")
    references = json.loads(args.references.read_text())
    pip_check = json.loads(args.pip_check.read_text())
    site = args.venv.resolve() / "lib/python3.13/site-packages"
    public = {}
    state = {}
    tracked = {}
    startup_tracked = {}
    local = contract.guard_inner(bundle / "inner", inner)
    local = {name: {**row, "module": inner[name]} for name, row in local.items()}
    original_calls = {
        (name, function): getattr(inner[name], function)
        for name, function in (
            ("v13_continuation_diagnostic", "run_diagnostic"),
            ("v13_cuda_readiness", "load_foundation"),
            ("multi_epoch_cuda", "_publish"),
            ("multi_epoch_cuda", "_restore"),
        )
    }

    def guard():
        contract.verify_inventory(bundle, args.approved_manifest_sha)
        contract.guard_inner(bundle / "inner", inner)
        for name, module in list(sys.modules.items()):
            expected = bundle / (name + ".py")
            if (
                expected.is_file()
                and Path(getattr(module, "__file__", "")).resolve() != expected
            ):
                raise ValueError("Outer module source identity changed")
        isolated.process_evidence(args.venv, bundle, site)
        isolated.startup_state(site)
        if (
            contract.sha256(args.references) != args.references_sha
            or contract.sha256(args.pip_check) != args.pip_check_sha
        ):
            raise ValueError("Installer receipt changed")
        for name, module in public.items():
            if sys.modules.get(name) is not module:
                raise ValueError("Fixed imported module replaced")
        for (name, function), original in original_calls.items():
            if getattr(inner[name], function) is not original:
                raise ValueError("Original diagnostic callable replaced")
        for path, original in tracked.items():
            if not p.same_file(original, p.fingerprint(path)):
                raise ValueError("Observed active source changed")
        if "generated" in state:
            state["generated"].verify_cache()
            state["generated"].witness.check_callback()
        startup_result = startup.observe(
            pip_check, previous={"tracked": startup_tracked}
        )
        if not startup_result["accepted"]:
            raise ValueError("Startup source/state changed")

    def prepare():
        if (
            contract.sha256(args.references) != args.references_sha
            or contract.sha256(args.pip_check) != args.pip_check_sha
        ):
            raise ValueError("Pinned installer receipt differs before import")
        if (
            pip_check["returncode"] != 0
            or pip_check["stdout"].strip() != "No broken requirements found."
        ):
            raise ValueError("Actual isolated pip check failed")
        p.atomic(
            output / "process.json", isolated.process_evidence(args.venv, bundle, site)
        )
        p.atomic(output / "startup-state.json", isolated.startup_state(site))
        p.atomic(output / "loader-projection.json", projection)
        initial = startup.observe(pip_check)
        p.atomic(output / "startup-preimport.json", initial)
        startup_tracked.update(initial["tracked"])
        if not initial["accepted"]:
            raise ValueError("Initial startup evidence failed")
        preimport = isolated.observe(
            closure, references, site, output / "preimport.json", collect_active=False
        )
        tracked.update(preimport["tracked"])
        if not preimport["accepted"]:
            raise ValueError("Preimport metadata failed")
        generated_settings = json.loads(
            (bundle / "generated-contract.json").read_text()
        )
        state["generated"] = GeneratedRuntime(
            site,
            generated_settings["source_pins"],
            output,
            args.generated_cache,
            args.generated_cache_sha,
            prior_receipts=args.prior_creations,
            prior_sha=args.prior_creations_sha,
            mode=args.mode,
        )
        state["generated"].start()
        public.update(isolated.import_fixed_modules())
        torch = public["torch"]
        if torch.cuda.device_count() != 2 or any(
            torch.cuda.get_device_capability(index) != (7, 5)
            or "T4" not in torch.cuda.get_device_name(index)
            for index in range(2)
        ):
            raise ValueError("Exactly two T4 GPUs required")
        p.atomic(
            output / "gpus.json",
            [
                {
                    "name": torch.cuda.get_device_name(index),
                    "capability": list(torch.cuda.get_device_capability(index)),
                }
                for index in range(2)
            ],
        )

    def load():
        from transformers import AutoTokenizer

        readiness = inner["v13_cuda_readiness"]
        tokenizer = AutoTokenizer.from_pretrained(
            args.model, local_files_only=True, trust_remote_code=False
        )
        p.atomic(
            output / "tokenizer.json",
            readiness.verify_runtime_tokenizer(
                document, tokenizer, args.model, config["model_files"]
            ),
        )
        state["tokenizer"] = tokenizer
        model, audit = readiness.load_foundation(args.model, effective)
        state["model"] = model
        p.atomic(output / "load-audit.json", audit)

    def set_mode(value):
        torch = public["torch"]
        torch.use_deterministic_algorithms(value, warn_only=False)
        actual = policy(torch)
        p.atomic(output / "policy-set.json", actual)
        if actual["deterministic"] is not value or actual["warn_only"] is not False:
            raise ValueError("Actual global policy differs")

    def observe(phase, previous, loaded):
        result = isolated.observe(
            closure,
            references,
            site,
            output / (phase + ".json"),
            previous=previous,
            require_dynamic=bool(public),
            require_triton=phase == "after" and loaded,
            local_sources=local,
            generated_runtime=state.get("generated"),
            require_generated_utility=loaded,
            require_generated_launchers=state.get("operation_complete", False),
        )
        initial = startup.observe(pip_check, previous={"tracked": startup_tracked})
        p.atomic(output / ("startup-" + phase + ".json"), initial)
        result["startup"] = initial
        result["accepted"] = bool(result["accepted"] and initial["accepted"])
        if "model" in state:
            configured = selectors.observe(
                state["model"],
                state["tokenizer"],
                config,
                result,
                local,
                output / ("selectors-" + phase + ".json"),
            )
            result["selectors_accepted"] = configured["accepted"]
            result["accepted"] &= configured["accepted"]
            current = policy(public["torch"])
            p.atomic(output / ("policy-" + phase + ".json"), current)
            result["policy"] = current
            if (
                current["deterministic"] is not MODES[args.mode]
                or current["warn_only"] is not False
            ):
                result["accepted"] = False
            if previous is not None and current != previous.get("policy"):
                result["accepted"] = False
                result["policy_changed"] = True
        if phase == "before":
            tracked.update(
                {
                    path: row
                    for path, row in result["tracked"].items()
                    if ".so" not in Path(path).name
                }
            )
        p.atomic(output / (phase + ".json"), result)
        return result

    def operation():
        diagnostic = inner["v13_continuation_diagnostic"]
        result = diagnostic.run_diagnostic(
            state["model"],
            [(row["tokens"], row["offset"]) for row in rows],
            plan,
            output / "diagnostic",
            {"manifest_sha256": contract.INNER_MANIFEST_SHA},
            device="cuda:0",
            dtype=public["torch"].float16,
        )
        audit = [
            json.loads(line)
            for line in (output / "diagnostic/audit.jsonl").read_text().splitlines()
        ]
        p.atomic(output / "actual-initial.json", contract.actual_initial(audit))
        state["operation_complete"] = result["passed_finite_protocol"]
        return result

    def finalize():
        if "generated" not in state:
            raise ValueError("Generated lifecycle failed before construction setup")
        return state["generated"].finish()

    return execute_mode(
        output,
        args.mode,
        prepare=prepare,
        load=load,
        capture=lambda: loaded_state(state["model"], {**inner, **public}),
        set_mode=set_mode,
        observe=observe,
        guard=guard,
        operation=operation,
        finalize=finalize,
    )


def run_pair(args, *, run=subprocess.run):
    import v13_isolated_install as installer
    import v13_isolated_runtime as isolated
    import v13_startup_evidence as startup
    from v13_generated_runtime import (
        cache_identity,
        create_cache,
        file_hash,
        read_transfer,
    )

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    from v13_outer_progress import Progress
    progress = Progress(echo=False, journal_path=output.parent / "operational/pair.jsonl")
    if run is subprocess.run:
        run = progress.run
    summary = {
        "ticket": "T-048",
        "complete": False,
        "readiness_granted": False,
        "quality_claim": False,
        "modes": [],
        "errors": [],
    }
    initial = startup.observe(json.loads(args.pip_check.read_text()))
    p.atomic(output / "startup-parent.json", initial)
    summary["startup_kind"] = initial.get("kind")
    try:
        if not initial["accepted"]:
            raise ValueError("Pair parent startup evidence failed")
        cache_record = create_cache(output)
        cache_sha = file_hash(cache_record)
        summary["generated_cache"] = {
            "path": str(cache_record),
            "sha256": cache_sha,
        }
        for mode in MODES:
            row = {"mode": mode, "complete": False}
            summary["modes"].append(row)
            try:
                contract.verify_inventory(args.bundle, args.approved_manifest_sha)
                arguments = ["--role", "child", "--mode", mode, "--model", args.model]
                for name in (
                    "bundle",
                    "approved_manifest_sha",
                    "references",
                    "references_sha",
                    "pip_check",
                    "pip_check_sha",
                    "venv",
                ):
                    arguments.extend(
                        ["--" + name.replace("_", "-"), getattr(args, name)]
                    )
                arguments.extend(["--output", output / mode])
                arguments.extend(
                    [
                        "--generated-cache",
                        cache_record,
                        "--generated-cache-sha",
                        cache_sha,
                    ]
                )
                transfer = output / "default/generated-creations.json"
                if mode == "strict":
                    transfer_sha = (
                        file_hash(transfer) if transfer.is_file() else "missing"
                    )
                    row["prior_creations"] = {
                        "path": str(transfer),
                        "sha256": transfer_sha,
                    }
                    arguments.extend(
                        [
                            "--prior-creations",
                            transfer,
                            "--prior-creations-sha",
                            transfer_sha,
                        ]
                    )
                argv = installer.bootstrap_command(
                    args.venv / "bin/python", args.bundle, "v13_fullmodel.py", arguments
                )
                environment = isolated.child_environment(os.environ)
                environment["TRITON_CACHE_DIR"] = str(output / "generated-cache")
                result = run(
                    argv,
                    env=environment,
                    cwd=output,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                receipt = {
                    "argv": list(map(str, argv)),
                    "returncode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                }
                p.atomic(output / (mode + "-child.json"), receipt)
                (output / (mode + "-child.log")).write_text(
                    result.stdout + result.stderr
                )
                row["creation_transfer"] = read_transfer(output / mode, mode, cache_sha)
                if row["creation_transfer"]["prior_transfer"] != row.get(
                    "prior_creations"
                ):
                    raise ValueError("Child receipt does not bind the parent transfer")
                child = json.loads((output / mode / "summary.json").read_text())
                row["startup_witness"] = startup.validate_child_stderr(
                    child, result.stderr
                )
                row["summary"] = child
                row["complete"] = (
                    result.returncode == 0 and child.get("complete") is True
                )
            except Exception as exc:  # noqa: BLE001 - always attempt the other preregistered mode
                row["error"] = p.error(exc)
            p.atomic(output / "summary.json", summary)
        if (
            file_hash(cache_record) != cache_sha
            or cache_identity(output / "generated-cache")
            != json.loads(cache_record.read_text())["identity"]
            or len({row["creation_transfer"]["pid"] for row in summary["modes"]}) != 2
        ):
            raise ValueError("Pair cache identity or distinct child process differs")
        loaded = [
            json.loads((output / mode / "loaded-initial.json").read_text())
            for mode in MODES
        ]
        summary["loaded_initial_equal"] = loaded[0] == loaded[1]
        if not summary["loaded_initial_equal"]:
            raise ValueError("Freshly loaded pre-mode states differ")
        actual = []
        for mode in MODES:
            audit = [
                json.loads(line)
                for line in (output / mode / "diagnostic/audit.jsonl")
                .read_text()
                .splitlines()
            ]
            actual.append(contract.actual_initial(audit))
        summary["actual_initial"] = contract.compare_initial(*actual)
        summary["outer_policy"] = verify_policies(
            *[
                verify_mode_policies(
                    {
                        phase: json.loads(
                            (output / mode / f"policy-{phase}.json").read_text()
                        )
                        for phase in ("set", "before", "after")
                    },
                    expected,
                )
                for mode, expected in MODES.items()
            ]
        )
        summary["complete"] = all(row["complete"] for row in summary["modes"])
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(p.error(exc))
    finally:
        with progress.stage("pair_finalization"):
            try:
                contract.verify_inventory(args.bundle, args.approved_manifest_sha)
                final_startup = startup.observe(
                    json.loads(args.pip_check.read_text()), previous=initial
                )
                p.atomic(output / "startup-parent-final.json", final_startup)
                if not final_startup["accepted"]:
                    raise ValueError("Pair parent final startup evidence failed")
                summary["final_parent_sources_accepted"] = True
            except Exception as exc:  # noqa: BLE001
                summary["errors"].append(p.error(exc))
                summary["complete"] = False
            summary["classification"] = (
                "paired_fullmodel_observed"
                if summary["complete"]
                else "incomplete_or_failed"
            )
            p.atomic(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("install", "pair", "child"), required=True)
    parser.add_argument("--mode", choices=tuple(MODES))
    for name in ("bundle", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    for name in ("references", "pip-check", "venv"):
        parser.add_argument("--" + name, type=Path)
    for name in ("references-sha", "pip-check-sha"):
        parser.add_argument("--" + name)
    for name in ("generated-cache", "prior-creations"):
        parser.add_argument("--" + name, type=Path)
        parser.add_argument("--" + name + "-sha")
    args = parser.parse_args()
    contract.verify_inventory(args.bundle, args.approved_manifest_sha)
    settings = json.loads((args.bundle / "fullmodel-contract.json").read_text())
    inner = contract.load_inner(args.bundle / "inner")
    if args.role == "install":
        import v13_isolated_install as installer

        if (
            sys.version_info[:2] != (3, 13)
            or platform.system() != "Linux"
            or platform.machine() != "x86_64"
            or sysconfig.get_config_var("Py_GIL_DISABLED")
            or not Path.cwd().resolve().is_relative_to(Path("/kaggle"))
        ):
            raise ValueError("Approved CPython3.13 Linux Kaggle worker required")
        libc, version = platform.libc_ver()
        if libc != "glibc" or tuple(map(int, version.split(".")[:2])) < (2, 28):
            raise ValueError("Target manylinux2.28 baseline not satisfied")
        result = installer.execute(
            args.bundle,
            args.approved_manifest_sha,
            args.output,
            child_script="v13_fullmodel.py",
            child_arguments=("--role", "pair", "--model", args.model),
        )
    elif args.role == "pair":
        result = run_pair(args)
    else:
        result = run_child(args, inner, settings)
    if not result["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
