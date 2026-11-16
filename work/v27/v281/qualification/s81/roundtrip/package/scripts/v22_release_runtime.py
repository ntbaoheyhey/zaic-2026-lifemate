"""Offline release execution with parent-owned ToolEnv and durable sample outcomes."""

from __future__ import annotations

import copy
import fcntl
import json
import math
import multiprocessing
import os
import signal
import time
from pathlib import Path

from submission_runtime import HardWatchdog

from lifemate.run_io import atomic_bytes, atomic_json


class SampleDeadline(BaseException):
    """A deadline must also interrupt a blocking, supplied Python tool."""


class RemoteEnvironment:
    """Expose only ToolEnv's public operations to the model process."""

    def __init__(self, connection):
        self.connection = connection

    def request(self, operation, *args):
        self.connection.send({"environment": operation, "args": args})
        reply = self.connection.recv()
        if "error" in reply:
            raise RuntimeError("Environment operation failed: " + reply["error"])
        return reply["value"]

    def call(self, name, arguments=None):
        return self.request("call", name, arguments)

    def validate(self, *args):
        return self.request("validate", *args)

    def get_tool_calls(self):
        return self.request("get_tool_calls")

    def get_state_hash(self):
        return self.request("get_state_hash")


def model_worker(connection, factory, settings):
    try:
        started = time.monotonic()
        handler = factory(settings)
        # The official environment is constructed exactly once, in the parent.
        # The model/controller sees only public tool responses through this proxy.
        handler.sample_environment = lambda *_: RemoteEnvironment(connection)
        connection.send({"ready": True, "load_seconds": time.monotonic() - started})
        while True:
            row = connection.recv()
            try:
                result = handler(row, lambda _: None)
            except Exception as error:  # noqa: BLE001 -- isolated model boundary
                result = {"error_type": type(error).__name__}
            connection.send({"result": result})
    except (EOFError, BrokenPipeError):
        pass
    except Exception as error:  # noqa: BLE001 -- report startup type without input data
        try:
            connection.send({"ready": False, "error_type": type(error).__name__})
        except (EOFError, BrokenPipeError):
            pass
    finally:
        connection.close()


class ReleaseWatchdog(HardWatchdog):
    """Kill model work at 30s while retaining real tool calls and the real state.

    A POSIX deadline also interrupts parent-side Python ToolEnv calls. The
    supplied runtime is local and deterministic; inference cannot call a network
    service. A final snapshot is taken from that same environment after a kill,
    including a partially executed call if its execution was interrupted.
    """

    def __init__(
        self,
        factory,
        settings,
        environment_factory,
        *,
        seconds=30,
        startup=1200,
        cpu_smoke=False,
        qualification_only=False,
    ):
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Require a finite positive watchdog")
        if qualification_only and (cpu_smoke or seconds not in (30, 50)):
            raise ValueError("CUDA qualification watchdog must be 30 or 50 seconds")
        if seconds > 30 and not (cpu_smoke or qualification_only):
            raise ValueError("Production watchdog cannot exceed 30 seconds")
        super().__init__(factory, settings, seconds=min(seconds, 30), startup=startup)
        self.seconds = seconds
        # SIGKILL/reaping and the final official state snapshot are part of the
        # measured sample. Stop model/tool work before the outer budget expires.
        self.cleanup_seconds = min(1.5, seconds * 0.05)
        self.work_seconds = seconds - self.cleanup_seconds
        self.environment_factory = environment_factory
        self.worker_starts = 0
        self.max_worker_restarts = 3

    def start(self):
        if self.process is not None:
            return
        if self.worker_starts > self.max_worker_restarts:
            raise RuntimeError("Release worker restart limit reached")
        if self.worker_starts:
            print(
                json.dumps(
                    {
                        "worker_restart": self.worker_starts,
                        "limit": self.max_worker_restarts,
                    }
                ),
                flush=True,
            )
        self.worker_starts += 1
        context = multiprocessing.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(
            target=model_worker, args=(child, self.factory, self.settings), daemon=True
        )
        self.process.start()
        child.close()
        try:
            if not self.connection.poll(self.startup):
                raise RuntimeError("Release model startup exceeded its budget")
            ready = self.connection.recv()
            if ready.get("ready") is not True:
                raise RuntimeError(
                    "Release model startup failed: "
                    + ready.get("error_type", "unknown")
                )
            self.load_seconds.append(ready["load_seconds"])
            print(
                json.dumps({"model_load_seconds": list(self.load_seconds)}), flush=True
            )
        except BaseException:
            self.close()
            raise

    def run(self, row, directory):
        directory = Path(directory)
        if directory.exists():
            raise FileExistsError("Never repeat a durable sample attempt")
        startup_error = None
        try:
            self.start()
        except Exception as error:  # noqa: BLE001 -- isolate unavailable model startup
            startup_error = type(error).__name__
            print(
                json.dumps(
                    {
                        "model_start_error": startup_error,
                        "worker_starts": self.worker_starts,
                    }
                ),
                flush=True,
            )
        directory.mkdir(parents=True)
        atomic_json(directory / "input.json", row)
        started = time.monotonic()
        env, result, reason = None, None, None
        last_prediction, pending_call = None, False

        def expired(*_):
            raise SampleDeadline()

        def snapshot(pending=False):
            nonlocal last_prediction, pending_call
            value = {
                "id": row["id"],
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            }
            if not value["state_hash"]:
                raise ValueError("Official ToolEnv returned an empty state hash")
            atomic_json(
                directory / "environment.json",
                {"prediction": value, "pending": pending},
            )
            last_prediction, pending_call = copy.deepcopy(value), pending
            return value

        previous = signal.signal(signal.SIGALRM, expired)
        previous_timer = signal.setitimer(signal.ITIMER_REAL, self.work_seconds)
        try:
            env = self.environment_factory(row["id"])
            snapshot()
            if startup_error is not None:
                raise RuntimeError("Model unavailable after bounded startup")
            self.connection.send(row)
            while True:
                if not self.connection.poll(
                    max(0, self.work_seconds - (time.monotonic() - started))
                ):
                    raise SampleDeadline()
                message = self.connection.recv()
                if not isinstance(message, dict):
                    raise TypeError("Malformed model worker message")
                if "result" in message:
                    result = message["result"]
                    if not isinstance(result, dict) or not isinstance(
                        result.get("trace", {}), dict
                    ):
                        result = None
                        raise TypeError("Malformed model worker result")
                    if "error_type" in result:
                        reason = "worker_error"
                    break
                operation = message.get("environment")
                if operation not in {
                    "call",
                    "validate",
                    "get_tool_calls",
                    "get_state_hash",
                }:
                    raise ValueError("Unsupported environment RPC")
                if operation == "call":
                    snapshot(pending=True)
                try:
                    value = getattr(env, operation)(*message["args"])
                    reply = {"value": value}
                except Exception as error:  # noqa: BLE001 -- public tool RPC boundary
                    reply = {"error": type(error).__name__}
                if operation == "call":
                    snapshot()
                self.connection.send(reply)
        except SampleDeadline:
            reason = "hard_timeout"
        except (EOFError, BrokenPipeError, OSError):
            reason = "worker_exit"
        except Exception as error:  # noqa: BLE001 -- preserve this sample's own environment
            reason = "model_unavailable" if startup_error else "sample_error"
            print(
                json.dumps({"sample_error": type(error).__name__, "id": row["id"]}),
                flush=True,
            )
        except BaseException:
            self.close()
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
            if previous_timer[0]:
                signal.setitimer(signal.ITIMER_REAL, *previous_timer)
        if reason:
            self.close()
        try:
            if env is None:
                raise RuntimeError("ToolEnv did not initialize")
            prediction = snapshot()
        except Exception as error:  # noqa: BLE001 -- continue the remaining samples
            reason = reason or "environment_snapshot_error"
            self.close()
            # Reuse only a confirmed snapshot with no subsequent in-flight call.
            # An unavailable state stays unknown; never invent a state hash.
            prediction = (
                last_prediction
                if last_prediction is not None and not pending_call
                else {"id": row["id"], "tool_calls": [], "state_hash": ""}
            )
            print(
                json.dumps(
                    {"environment_error": type(error).__name__, "id": row["id"]}
                ),
                flush=True,
            )
        state_known = bool(prediction["state_hash"])
        trace = copy.deepcopy((result or {}).get("trace", {}))
        trace.update(
            id=row["id"],
            elapsed_seconds=time.monotonic() - started,
            watchdog_seconds=self.seconds,
            model_work_seconds=self.work_seconds,
            cleanup_reserve_seconds=self.cleanup_seconds,
            watchdog_kind="spawn-process-sigkill",
            watchdog_fired=reason == "hard_timeout",
            state_hash_known=state_known,
            actual_calls_complete=state_known,
            pending_tool_call=pending_call if not state_known else None,
            tool_completion_known=state_known,
            environment_owner="parent",
        )
        if reason:
            trace.update(
                stop_reason=reason,
                timed_out=reason == "hard_timeout",
                execution_error=reason != "hard_timeout",
            )
        outcome = {"prediction": prediction, "trace": trace}
        atomic_json(directory / "outcome.json", outcome)
        return outcome


class ReleaseStore:
    """Atomic completed lines; durable outcomes are the recovery authority.

    Reconstruct an output after an interrupted write without executing any
    completed sample again. An unfinished sample is preserved for diagnosis and
    is never silently replayed against a fresh environment.
    """

    def __init__(self, output, metadata, rows, *, include_time=False, production=False):
        self.output = Path(output)
        self.meta_path = self.output.with_suffix(".run.json")
        self.attempts = self.output.with_suffix(".watchdog")
        self.metadata = dict(metadata)
        self.include_time = include_time
        self.production = production
        if include_time:
            self.metadata["output_time_unit"] = "milliseconds"
        self.rows = rows
        self.completed = []
        self.outcomes = []

    def __enter__(self):
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.lock = self.output.with_suffix(".lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.meta_path.exists():
                if json.loads(self.meta_path.read_text()) != self.metadata:
                    raise ValueError("Resume input, selection or release changed")
            else:
                orphaned = (
                    self.output.exists()
                    or self.output.is_symlink()
                    or self.attempts.exists()
                )
                if orphaned:
                    if not self.production:
                        raise ValueError("Orphan release output lacks provenance")
                    suffix = ".preexisting-" + str(time.time_ns())
                    for path in (
                        self.output,
                        self.attempts,
                        self.output.with_suffix(".traces.jsonl"),
                    ):
                        if path.exists() or path.is_symlink():
                            path.rename(path.with_name(path.name + suffix))
                    print(
                        json.dumps(
                            {
                                "preserved_orphan_output": self.output.name,
                                "suffix": suffix,
                            }
                        ),
                        flush=True,
                    )
                atomic_json(self.meta_path, self.metadata)
            self.attempts.mkdir(exist_ok=True)
            for index, row in enumerate(self.rows):
                directory = self.attempts / f"{index:06d}"
                if not directory.exists():
                    break
                if json.loads((directory / "input.json").read_text()) != row:
                    raise ValueError("Durable attempt input changed")
                outcome = directory / "outcome.json"
                if not outcome.exists():
                    # Preserve all completed rows even when the current attempt
                    # cannot be recovered without guessing its tool effects.
                    self.flush()
                    raise ValueError("Unfinished sample preserved; never replay tools")
                self.accept(json.loads(outcome.read_text()))
            self.flush()
            return self
        except BaseException:
            self.lock.close()
            raise

    def accept(self, outcome):
        expected = self.rows[len(self.completed)]["id"]
        pred, trace = outcome["prediction"], outcome["trace"]
        if pred.get("id") != expected or trace.get("id") != expected:
            raise ValueError("Completed results must be an ordered input prefix")
        unknown_production_state = (
            self.production and trace.get("state_hash_known") is False
        )
        if set(pred) != {"id", "tool_calls", "state_hash"} or (
            not pred["state_hash"] and not unknown_production_state
        ):
            raise ValueError("Completed output lacks official state or fields")
        if self.include_time:
            seconds = trace.get("elapsed_seconds")
            if (
                not isinstance(seconds, (int, float))
                or isinstance(seconds, bool)
                or not math.isfinite(seconds)
                or seconds < 0
            ):
                raise ValueError("Notebook output requires observed sample time")
        self.completed.append(expected)
        self.outcomes.append(outcome)

    def flush(self):
        for key, path in (
            ("prediction", self.output),
            ("trace", self.output.with_suffix(".traces.jsonl")),
        ):
            records = [r[key] for r in self.outcomes]
            if key == "prediction" and self.include_time:
                records = [
                    {
                        **r["prediction"],
                        "time": int(r["trace"]["elapsed_seconds"] * 1000),
                    }
                    for r in self.outcomes
                ]
            payload = "".join(
                json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                for row in records
            ).encode()
            atomic_bytes(path, payload)

    def append(self, outcome):
        self.accept(outcome)
        # The separately fsynced outcome is the recovery authority. Append each
        # derived stream once; __enter__ repairs either stream after a torn write.
        prediction = outcome["prediction"]
        if self.include_time:
            prediction = {
                **prediction,
                "time": int(outcome["trace"]["elapsed_seconds"] * 1000),
            }
        for record, path in (
            (prediction, self.output),
            (outcome["trace"], self.output.with_suffix(".traces.jsonl")),
        ):
            payload = (
                json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
            ).encode()
            with path.open("ab") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())

    def __exit__(self, *_):
        self.lock.close()
