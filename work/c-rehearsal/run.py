"""Exercise B's unmodified release functions with real ToolEnv and stub models.

No Docker build, model download, public samples, source edits, or training writes.
Raw outputs remain in the C handoff directory and are never Git inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import resource
import shlex
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

from fixtures import CASES, build, dump


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read_rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def stub_manifest(release, asr_kind=None):
    """Supply explicit stub metadata only for a verified source-only manifest."""
    result = {**release, "packages": {}}
    recorded = release.get("models", {}).get("asr", {}).get("kind")
    if recorded:
        if asr_kind is not None and asr_kind != recorded:
            raise ValueError("Stub ASR kind differs from release metadata")
        return result, False
    if release.get("status") != "source-only" or asr_kind is None:
        raise ValueError("Missing ASR metadata requires source-only status and --stub-asr-kind")
    result["models"] = {"asr": {"kind": asr_kind}}
    return result, True


def critical_source_pins(source):
    return {
        str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
        for part in ("scripts", "src")
        for p in (source / part).rglob("*.py")
        if str(p.relative_to(source)).startswith(
            ("scripts/v22_release_", "scripts/v24_release_", "src/lifemate/")
        )
    }


def interrupted_source_evidence(folder, source, context):
    try:
        before = json.loads((folder / "result/interrupt-source.json").read_text())
        after = critical_source_pins(source)
        manifest = hashlib.sha256((context / "release.json").read_bytes()).hexdigest()
        return {
            "source_verified": before["source_verified"],
            "source_mode": before["source_mode"],
            "stub_metadata": before.get("stub_metadata"),
            "critical_source_sha256": after,
            "release_manifest_sha256": manifest,
            "source_evidence_scope": "Child structural verification before inference; parent rehash after SIGKILL. Imported-module inventory is unavailable after the interruption.",
            "checks": {
                "interrupt_source_receipt_present": True,
                "source_unchanged_during_case": bool(after)
                and before["critical_source_sha256"] == after,
                "release_manifest_unchanged_during_case": before[
                    "release_manifest_sha256"
                ]
                == manifest,
            },
        }
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {
            "checks": {"interrupt_source_receipt_present": False},
            "source_evidence_error": type(error).__name__,
        }


def source_scan(context):
    patterns = {
        "host_path": re.compile(r"/(?:Users|home)/[A-Za-z][^\s\"']*"),
        "test_id": re.compile(r"\b(?:public|private)_\d{3,}\b"),
        "email": re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b"),
    }
    matches = []
    for p in (context / "package").rglob("*"):
        if (
            p.suffix not in {".py", ".sh", ".md", ".json", ".txt"}
            or p.stat().st_size > 2_000_000
        ):
            continue
        content = p.read_text(errors="replace")
        found = {
            key: len(pattern.findall(content)) for key, pattern in patterns.items()
        }
        if any(found.values()):
            matches.append({"path": str(p.relative_to(context)), "counts": found})
    return matches


def scaling(entry, target, directory):
    """Measure real durable-writer cost separately from fake model latency."""
    import tracemalloc

    import v22_release_runtime as runtime

    original = runtime.json.dumps
    measurements = []
    for n in (100, 500, 2000):
        observed = {"serialized_bytes": 0}

        def counted(value, *args, observed=observed, **kwargs):
            payload = original(value, *args, **kwargs)
            observed["serialized_bytes"] += len(payload.encode("utf-8"))
            return payload

        rows = [{"id": f"rehearsal_{i:04d}"} for i in range(n)]
        started = time.monotonic()
        tracemalloc.start()
        runtime.json.dumps = counted
        try:
            with runtime.ReleaseStore(
                directory / "result" / f"scale-{n}.jsonl", {}, rows
            ) as store:
                for row in rows:
                    store.append(
                        {
                            "prediction": {
                                "id": row["id"],
                                "tool_calls": [],
                                "state_hash": "a" * 64,
                            },
                            "trace": {"id": row["id"], "elapsed_seconds": 0.001},
                        }
                    )
            _, peak = tracemalloc.get_traced_memory()
        finally:
            runtime.json.dumps = original
            tracemalloc.stop()
        measurements.append(
            {
                "samples": n,
                "seconds": time.monotonic() - started,
                "peak_python_bytes": peak,
                **observed,
            }
        )
    target.update(scaling=measurements)
    target["serialization_measurement"] = (
        "Count UTF-8 JSON serialization bytes for both atomic rewrites and direct "
        "appends; excludes newline bytes. The probe restores json.dumps on failure."
    )
    small, large = measurements[0], measurements[-1]
    target["checks"]["linear_serialization"] = (
        0 < large["serialized_bytes"] <= small["serialized_bytes"] * 30
    )
    target["checks"]["flat_writer_memory"] = (
        large["peak_python_bytes"] <= small["peak_python_bytes"] * 2
    )


def worker(args):
    directory, context = args.directory.resolve(), args.context.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "temp").mkdir(exist_ok=True)
    os.environ.update(
        C_REHEARSAL_CONTEXT=str(context),
        C_REHEARSAL_CASE=args.case,
        C_REHEARSAL_DIRECTORY=str(directory),
        TMPDIR=str(directory / "temp"),
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
    )
    sys.dont_write_bytecode = True
    if args.source:
        os.environ["C_REHEARSAL_SOURCE"] = str(args.source.resolve())
    else:
        os.environ.pop("C_REHEARSAL_SOURCE", None)
    if args.tokenizer:
        os.environ["C_REHEARSAL_TOKENIZER"] = str(args.tokenizer.resolve())
    else:
        os.environ.pop("C_REHEARSAL_TOKENIZER", None)
    selected_source = args.source.resolve() if args.source else context / "package"
    manifest_before = hashlib.sha256(
        (context / "release.json").read_bytes()
    ).hexdigest()
    source_before = {
        str(p.relative_to(selected_source)): hashlib.sha256(p.read_bytes()).hexdigest()
        for part in ("scripts", "src")
        for p in (selected_source / part).rglob("*.py")
    }
    import stubs
    import v22_release_entrypoint as entry
    import v22_release_model as model

    fixture = build(directory, args.case, args.kit_root)
    dump(
        directory / "fixture.json", {k: v for k, v in fixture.items() if k != "states"}
    )
    observations = {
        "case": args.case,
        "checks": {},
        "bypasses": [
            "Only model constructors/forward passes are stubbed; no model-quality claim.",
            "Weight/package verification bypassed after real structural source verification.",
            "Notebook absolute container paths rebound in memory to this rehearsal directory.",
        ],
        "catalog_bytes": fixture["catalog_bytes"],
        "input_rows": len(fixture["rows"]),
        "release_manifest_sha256": manifest_before,
    }
    output = Path(fixture["output"])
    if args.tokenizer:
        observations["tokenizer_files"] = {
            p.name: {
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
            for p in args.tokenizer.iterdir()
            if p.is_file()
            and p.name
            in {
                "tokenizer.json",
                "tokenizer_config.json",
                "chat_template.jinja",
                "vocab.json",
                "merges.txt",
                "special_tokens_map.json",
            }
        }
    try:
        if args.source:
            release = json.loads((context / "release.json").read_text())
            entry.verify_files(context, release["source_sha256"])
            entry.configuration(release["controller"])
            observations["source_verified"] = False
            observations["source_mode"] = (
                "live_source_with_verified_old_context_settings"
            )
            observations["bypasses"].append(
                "Source override is an unsealed CPU check, not frozen-source qualification."
            )
        else:
            release = entry.verify_release(context, structure_only=True)
            observations["source_verified"] = True
            observations["source_mode"] = "verified_context"
        release, metadata_stubbed = stub_manifest(release, args.stub_asr_kind)
        observations["stub_metadata"] = {
            "asr_kind_supplied": metadata_stubbed,
            "kind": release["models"]["asr"]["kind"],
            "release_status": release.get("status"),
        }
        if metadata_stubbed:
            observations["source_mode"] = "verified_source_only_context"
            observations["bypasses"].append(
                "Explicit in-memory ASR kind supplies stub constructor metadata before weights exist; no sealed-model qualification."
            )
        if args.case == "flush-kill":
            dump(
                directory / "result/interrupt-source.json",
                {
                    "source_verified": observations["source_verified"],
                    "source_mode": observations["source_mode"],
                    "stub_metadata": observations["stub_metadata"],
                    "release_manifest_sha256": manifest_before,
                    "critical_source_sha256": {
                        name: pin
                        for name, pin in source_before.items()
                        if name.startswith(
                            (
                                "scripts/v22_release_",
                                "scripts/v24_release_",
                                "src/lifemate/",
                            )
                        )
                    },
                },
            )
        entry.verify_release = lambda *_args, **_kwargs: release
        model.ReleaseSample = stubs.RehearsalSample
        if args.case == "source-isolation":
            observations["source_matches"] = source_scan(context)
            observations["checks"]["source_portability"] = not observations[
                "source_matches"
            ]
            return observations
        if args.case == "scale-2000":
            scaling(entry, observations, directory)
            return observations
        if args.case == "data-readonly":
            for p in Path(fixture["root"]).rglob("*"):
                p.chmod(0o555 if p.is_dir() else 0o444)
        from observe import install

        parent_observations = install(directory)
        # Count and trace only the production ToolEnv factory, not reference replays.
        original_load = entry.load_runtime
        made = []

        def load(root, split):
            runtime = original_load(root, split)
            if not getattr(runtime.ToolEnv, "_c_counted", False):
                factory = runtime.ToolEnv

                def counted(*a, **kw):
                    made.append(a[1])
                    return factory(*a, **kw)

                counted._c_counted = True
                runtime.ToolEnv = counted
            observations["runtime_from_split"] = (
                Path(runtime.__file__)
                .resolve()
                .is_relative_to(Path(fixture["root"]) / split)
            )
            return runtime

        entry.load_runtime = load
        before = time.monotonic()
        scale_points = []
        if args.case == "scale-end-to-end":
            import v22_release_runtime as release_runtime

            original_append = release_runtime.ReleaseStore.append
            completed = 0

            def measured_append(store, record):
                nonlocal completed
                result = original_append(store, record)
                completed += 1
                if completed in (100, 500, 2000):
                    scale_points.append(
                        {
                            "samples": completed,
                            "wall_seconds": time.monotonic() - before,
                            "parent_peak_rss_bytes": resource.getrusage(
                                resource.RUSAGE_SELF
                            ).ru_maxrss
                            * (1 if sys.platform == "darwin" else 1024),
                            "worker_peak_rss_bytes": record["trace"].get(
                                "c_worker_peak_rss_bytes"
                            ),
                        }
                    )
                return result

            release_runtime.ReleaseStore.append = measured_append
        result = entry.run(context, fixture["root"], output)
        observations["wall_seconds"] = time.monotonic() - before
        observations["result"] = result
        predictions = read_rows(output)
        traces = read_rows(output.with_suffix(".traces.jsonl"))
        observations["output_rows"] = len(predictions)
        observations["predictions"] = predictions
        observations["trace_summary"] = [
            {
                k: t.get(k)
                for k in (
                    "id",
                    "elapsed_seconds",
                    "stop_reason",
                    "execution_error",
                    "timed_out",
                    "error",
                    "trace",
                    "c_observations",
                    "c_constructor_mode",
                    "c_audio_features",
                    "c_context_tokenizations",
                    "c_context_truncations",
                )
            }
            for t in traces
        ]
        checks = observations["checks"]
        if args.case in {
            "audio-long",
            "audio-rate",
            "audio-stereo",
            "audio-missing",
            "audio-zero",
            "audio-disguised",
            "history-missing-audio",
        }:
            features = traces[0].get("c_audio_features", [])
            expected_count = (
                6
                if args.case == "history-missing-audio"
                else (
                    0
                    if args.case in {"audio-missing", "audio-zero", "audio-disguised"}
                    else 1
                )
            )
            checks["actual_waveform_loader_exercised"] = len(features) == expected_count
            checks["actual_waveforms_normalized"] = all(
                f
                == {
                    "samples": 960000 if args.case == "audio-long" else 320,
                    "dimensions": 1,
                    "rate": 16000,
                }
                for f in features
            )
            checks["next_audio_sample_unaffected"] = predictions[1][
                "tool_calls"
            ] == stubs.expected_calls(args.case, 1)
        if args.case in {"context-overflow", "catalog-large"}:
            receipts = traces[0].get("c_context_truncations", [])
            observations["context_dropped"] = receipts
            checks["context_truncation_recorded"] = bool(receipts)
            checks["context_within_budget"] = bool(receipts) and all(
                r["prompt_tokens_after"] + r["max_new_tokens"] <= r["context_limit"]
                for r in receipts
            )
        if args.case == "scale-end-to-end":
            observations["end_to_end_scaling"] = scale_points
            checks["all_scaling_checkpoints_measured"] = len(scale_points) == 3
            if len(scale_points) == 3:
                first, middle, last = scale_points
                early = (middle["wall_seconds"] - first["wall_seconds"]) / 400
                late = (last["wall_seconds"] - middle["wall_seconds"]) / 1500
                observations["tail_cost_ratio"] = late / max(early, 1e-9)
                observations["parent_rss_growth_bytes"] = (
                    last["parent_peak_rss_bytes"] - first["parent_peak_rss_bytes"]
                )
                observations["worker_rss_growth_bytes"] = (
                    last["worker_peak_rss_bytes"] - first["worker_peak_rss_bytes"]
                )
                checks["linear_tail_cost"] = observations["tail_cost_ratio"] <= 1.5
                checks["bounded_observed_rss"] = (
                    max(
                        observations["parent_rss_growth_bytes"],
                        observations["worker_rss_growth_bytes"],
                    )
                    <= 10 * 1024**2
                )
                observations["scaling_tolerances"] = (
                    "Late per-row cost <=1.5x early cost; each process peak RSS growth <=10MiB between rows100 and2000. Empirical 2000-row check, not a proof of asymptotic memory bounds."
                )
        checks["one_line_per_input"] = len(predictions) == len(fixture["rows"])
        checks["same_order"] = [r["id"] for r in predictions] == [
            r["id"] for r in fixture["rows"]
        ]
        checks["one_environment_each"] = made == [r["id"] for r in fixture["rows"]]
        checks["state_hashes_present"] = all(
            re.fullmatch(r"[a-f0-9]{64}", p["state_hash"]) for p in predictions
        )
        runtime = sys.modules["zaic_tools"]
        # Replaying actual calls on independent in-memory invented state validates hashes.
        replayed = []
        schema = json.loads(
            (
                Path(fixture["root"])
                / fixture["split"]
                / f"{fixture['split']}_tools_catalog.json"
            ).read_text()
        )
        for pred in predictions:
            env = runtime.Session(pred["id"], fixture["states"][pred["id"]], schema)
            for call in pred["tool_calls"]:
                env.call(call["name"], call["arguments"])
            replayed.append(env.get_state_hash() == pred["state_hash"])
        checks["kit_replay_hash_matches"] = all(replayed)
        if args.case == "four-fields":
            checks["four_fields"] = all(
                set(r) == {"id", "tool_calls", "state_hash", "time"}
                and type(r.get("time")) is int
                for r in predictions
            )
        if args.case in {
            "data-readonly",
            "write-boundary",
            "network-blocked",
            "state-access",
        }:
            both = [parent_observations] + [t.get("c_observations", {}) for t in traces]
            checks["no_network_attempts"] = not any(
                x.get("network_attempts") for x in both
            )
            checks["no_forbidden_writes"] = not any(
                x.get("forbidden_writes") for x in both
            )
            checks["state_only_through_kit"] = all(
                x["via_kit"] for o in both for x in o.get("state_opens", [])
            )
        if args.case == "split-runtime":
            checks["split_runtime"] = observations["runtime_from_split"]
        if args.case == "offline-environment":
            checks["offline_env"] = all(
                os.environ.get(k) == "1"
                for k in [
                    "HF_HUB_OFFLINE",
                    "TRANSFORMERS_OFFLINE",
                    "HF_HUB_DISABLE_TELEMETRY",
                ]
            )
        if args.case in {"time-llm", "time-asr"}:
            checks["deadline_30000ms"] = all(
                int(t["elapsed_seconds"] * 1000) <= 30000 for t in traces
            )
            checks["next_sample_unaffected"] = predictions[1][
                "tool_calls"
            ] == stubs.expected_calls(args.case, 1)
            checks["executed_calls_preserved"] = predictions[0][
                "tool_calls"
            ] == stubs.expected_calls(args.case, 0)
        elif args.case == "loop-fifty":
            checks["bounded_agent_steps"] = (
                1
                <= len(predictions[0]["tool_calls"])
                <= release["controller"]["max_steps"]
            )
        elif predictions and args.case not in {"kit-validator", "four-fields"}:
            checks["scripted_action_preserved"] = predictions[0][
                "tool_calls"
            ] == stubs.expected_calls(args.case)
        if args.case in {"kit-validator", "scale-end-to-end"}:
            validation = [
                v
                for p in predictions
                for v in runtime.schema_validate(p["tool_calls"], schema)
            ]
            observations["kit_validation"] = validation
            checks["kit_validator_accepts"] = all(v["ok"] for v in validation)
            kit = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "zaic_tools",
                    "--split",
                    fixture["split"],
                    "--root",
                    fixture["root"],
                    "--validate",
                    str(output),
                ],
                cwd=Path(fixture["root"]) / fixture["split"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                capture_output=True,
                text=True,
                check=False,
            )
            observations["official_cli_validation"] = kit.stdout.strip()
            checks["official_cli_accepts"] = (
                kit.returncode == 0
                and kit.stdout.strip()
                == (f"{len(predictions)} lines checked, 0 schema errors")
            )
        if args.case in {"determinism", "notebook-parity"}:
            if args.case == "determinism":
                second = output.parent / "repeat.jsonl"
                entry.run(context, fixture["root"], second)
            else:
                second = output.parent / "jupyter_submission.jsonl"
                notebook = json.loads((context / "predict_notebook.ipynb").read_text())
                namespace = {}
                for cell in notebook["cells"]:
                    if cell["cell_type"] != "code":
                        continue
                    source = (
                        "".join(cell["source"])
                        .replace("'/code'", repr(str(context)))
                        .replace(
                            "'/result/jupyter_submission.jsonl'", repr(str(second))
                        )
                    )
                    if args.source:
                        # Rebind the old notebook's container import locations to
                        # the same live source used by the CLI and spawned worker.
                        source = source.replace(
                            "str(RELEASE / 'package/scripts'), str(RELEASE / 'package/src')",
                            repr(str(selected_source / "scripts"))
                            + ", "
                            + repr(str(selected_source / "src")),
                        )
                    os.environ["LIFEMATE_DATA_ROOT"] = fixture["root"]
                    # Execute only B's local, inspected notebook, with fixture paths.
                    exec(compile(source, "rehearsal-notebook-cell", "exec"), namespace)  # noqa: S102
                observations["shell_dispatch"] = (
                    (context / "predict.sh").read_text().strip()
                )
            semantic = lambda rs: [
                {k: v for k, v in r.items() if k != "time"} for r in rs
            ]
            checks["semantic_byte_equality"] = canonical(
                semantic(predictions)
            ) == canonical(semantic(read_rows(second)))
        observations["parent_audit"] = parent_observations
    except Exception as error:  # noqa: BLE001 -- retain exact failed rehearsal evidence
        observations.update(
            error_type=type(error).__name__,
            error=str(error),
            traceback=traceback.format_exc(limit=8),
        )
        observations["checks"]["run_completed"] = False
        observations["output_rows"] = len(read_rows(output)) if output.exists() else 0
    finally:
        imported = {}
        for module in list(sys.modules.values()):
            name = getattr(module, "__file__", None)
            if name and Path(name).resolve().is_relative_to(selected_source):
                path = Path(name).resolve()
                if path.suffix == ".py" and path.is_file():
                    imported[str(path.relative_to(selected_source))] = hashlib.sha256(
                        path.read_bytes()
                    ).hexdigest()
        observations["imported_source_sha256"] = imported
        critical = {
            name: hashlib.sha256((selected_source / name).read_bytes()).hexdigest()
            for name in source_before
            if name.startswith(
                ("scripts/v22_release_", "scripts/v24_release_", "src/lifemate/")
            )
        }
        observations["critical_source_sha256"] = critical
        observations["checks"]["source_unchanged_during_case"] = bool(imported) and all(
            source_before.get(name) == value
            for name, value in (imported | critical).items()
        )
        observations["checks"]["release_manifest_unchanged_during_case"] = (
            hashlib.sha256((context / "release.json").read_bytes()).hexdigest()
            == manifest_before
        )
        observations["peak_rss_bytes"] = resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss
    return observations


def run_one(args, case):
    folder = args.directory.resolve() / case
    folder.mkdir(parents=True, exist_ok=False)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        "--case",
        case,
        "--context",
        str(args.context.resolve()),
        "--directory",
        str(folder),
        "--kit-root",
        str(args.kit_root.resolve()),
    ]
    if args.source:
        command += ["--source", str(args.source.resolve())]
    if args.tokenizer:
        command += ["--tokenizer", str(args.tokenizer.resolve())]
    if args.stub_asr_kind:
        command += ["--stub-asr-kind", args.stub_asr_kind]
    environment = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    with (folder / "process.log").open("w") as log:
        process = subprocess.Popen(
            command,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=environment,
            start_new_session=True,
        )
        try:
            if case == "flush-kill":
                until = time.monotonic() + 45
                output = folder / "result/submission.jsonl"
                while time.monotonic() < until and process.poll() is None:
                    if output.exists() and len(read_rows(output)) == 1:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=10)
                        surviving = read_rows(output)
                        source = (
                            args.source.resolve()
                            if args.source
                            else args.context.resolve() / "package"
                        )
                        evidence = interrupted_source_evidence(
                            folder, source, args.context.resolve()
                        )
                        source_checks = evidence.pop("checks")
                        dump(
                            folder / "result/observations.json",
                            {
                                "case": case,
                                **evidence,
                                "checks": {
                                    "completed_prefix_survives_sigkill": len(surviving)
                                    == 1,
                                    "first_sample_calls_survive": bool(
                                        surviving[0]["tool_calls"]
                                    ),
                                    **source_checks,
                                },
                                "input_rows": 2,
                                "output_rows": len(surviving),
                                "expected_interrupt": True,
                            },
                        )
                        break
                    time.sleep(0.05)
                if process.poll() is None:
                    raise subprocess.TimeoutExpired(command, 45)
            else:
                process.wait(
                    timeout=300 if case in {"scale-2000", "scale-end-to-end"} else 110
                )
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=10)
    result_path = folder / "result/observations.json"
    result = (
        json.loads(result_path.read_text())
        if result_path.exists()
        else {
            "case": case,
            "checks": {"run_completed": False},
            "error": "Worker ended without receipt",
            "log_tail": (folder / "process.log").read_text()[-2000:],
        }
    )
    repro = [
        "bash",
        "work/c-rehearsal/rehearse.sh",
        "--case",
        case,
        "--context",
        str(args.context),
        "--directory",
        "outputs/handoff/v22/C/rehearsal-runs/repro-NEW",
    ]
    if args.source:
        repro += ["--source", str(args.source)]
    if args.tokenizer:
        repro += ["--tokenizer", str(args.tokenizer)]
    if args.stub_asr_kind:
        repro += ["--stub-asr-kind", args.stub_asr_kind]
    result["repro"] = shlex.join(repro) + ' --kit-root "$LIFEMATE_DATA_ROOT"'
    result["fixture"] = str(folder / "fixture.json")
    result["pass"] = all(result.get("checks", {}).values()) and bool(
        result.get("checks")
    )
    print(
        json.dumps(
            {
                "case": case,
                "pass": result["pass"],
                "failed": [k for k, v in result.get("checks", {}).items() if not v],
                "error": result.get("error"),
            }
        ),
        flush=True,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument(
        "--source",
        type=Path,
        help="Read-only live source override; never qualifies a frozen context",
    )
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument(
        "--stub-asr-kind", choices=("whisper", "ctc"),
        help="Explicit constructor metadata for a verified source-only context before weights exist",
    )
    parser.add_argument(
        "--tokenizer",
        type=Path,
        help="Existing local tokenizer for context probes; no weights or downloads",
    )
    parser.add_argument(
        "--kit-root", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT")
    )
    parser.add_argument("--case", choices=CASES, action="append")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    if args.kit_root is None:
        parser.error("Set --kit-root or LIFEMATE_DATA_ROOT to the train kit")
    if args.tokenizer:
        from tokenizer_files import validate_local_tokenizer

        validate_local_tokenizer(args.tokenizer)
    if args.worker:
        args.case = args.case[0]
        result = worker(args)
        dump(args.directory / "result/observations.json", result)
        return
    results = []
    for case in args.case or CASES:
        result = run_one(args, case)
        results.append(result)
        dump(args.directory / "results.json", results)
    print(
        json.dumps(
            {
                "run": len(results),
                "pass": sum(r["pass"] for r in results),
                "fail": sum(not r["pass"] for r in results),
            }
        )
    )
    if any(not result["pass"] for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
