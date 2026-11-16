"""Submission sample boundary: persistent spawned model, parent-enforced deadline.

Model loading is separate. ToolEnv construction, ASR (when supplied by a handler),
generation, tools, state hashing and CUDA synchronization are inside the boundary.
No timeout retries a sample. An uncertain in-flight tool/state is reported as such.
"""

from __future__ import annotations

import copy
import json
import math
import multiprocessing
import time
import traceback
from pathlib import Path

from lifemate.run_io import atomic_json

HARD_LIMIT_SECONDS = 30.0


def _worker(connection, factory, settings):
    try:
        started = time.monotonic()
        try:
            handler = factory(settings)
        except Exception as error:  # noqa: BLE001 -- isolated startup boundary
            # The parent can kill a failed worker before Python prints its traceback.
            # Send only code locations and the type, never exception text or locals.
            frames = traceback.extract_tb(error.__traceback__)[-3:]
            connection.send(
                {
                    "ready": False,
                    "startup_error": {
                        "type": type(error).__name__,
                        "frames": [
                            {
                                "file": Path(frame.filename).name,
                                "line": frame.lineno,
                                "function": frame.name,
                            }
                            for frame in frames
                        ],
                    },
                }
            )
            return
        connection.send({"ready": True, "load_seconds": time.monotonic() - started})
        while True:
            directory = Path(connection.recv())
            row = json.loads((directory / "input.json").read_text())

            def publish(value, directory=directory):
                atomic_json(directory / "progress.json", value)

            try:
                result = handler(row, publish)
            except Exception as error:  # noqa: BLE001 -- isolated process boundary
                # Avoid exposing sample content through exception messages/logs.
                result = {"error_type": type(error).__name__}
            atomic_json(directory / "result.json", result)
            connection.send("done")
    except (EOFError, BrokenPipeError):
        pass
    finally:
        connection.close()


class RecordedEnvironment:
    """Observe the supplied Session's call-log append before tool dispatch.

    Session.call appends to its calls list before executing, including rejected
    calls. Persist that append before allowing dispatch, without changing entries
    or creating another environment. A pending call's *result/state* is unknown.
    Fail closed if a future runtime no longer exposes this pinned log contract.
    """

    def __init__(self, env, publish):
        self.env, self.publish = env, publish
        if not isinstance(getattr(env, "calls", None), list) or env.get_tool_calls():
            raise ValueError("Runtime must provide a fresh Session.calls journal")

        class JournaledCalls(list):
            def __deepcopy__(calls, memo):
                # Session.get_tool_calls deep-copies its log; copying is not a call.
                return copy.deepcopy(list(calls), memo)

            def append(calls, entry):
                publish(
                    {
                        "tool_calls": [*calls, copy.deepcopy(entry)],
                        "state_hash": None,
                        "pending_tool_call": copy.deepcopy(entry),
                        "calls_journaled": True,
                    }
                )
                super().append(entry)

        env.calls = JournaledCalls(env.calls)
        self.snapshot()

    def snapshot(self, pending=None):
        self.publish(
            {
                "tool_calls": self.env.get_tool_calls(),
                "state_hash": self.env.get_state_hash() if pending is None else None,
                "pending_tool_call": pending,
                "calls_journaled": True,
            }
        )

    def call(self, name, arguments=None):
        try:
            return self.env.call(name, arguments)
        finally:
            self.snapshot()

    def validate(self, *args, **kwargs):
        return self.env.validate(*args, **kwargs)

    def get_tool_calls(self):
        return self.env.get_tool_calls()

    def get_state_hash(self):
        return self.env.get_state_hash()


class HardWatchdog:
    def __init__(
        self,
        factory,
        settings,
        *,
        seconds=HARD_LIMIT_SECONDS,
        startup=600,
        measurement_budget=False,
    ):
        limit = 50.0 if measurement_budget else HARD_LIMIT_SECONDS
        if not math.isfinite(seconds) or not 0 < seconds <= limit:
            raise ValueError(
                f"Hard watchdog must be finite, positive and <={limit:g} seconds"
            )
        self.factory, self.settings = factory, settings
        self.seconds, self.startup = seconds, startup
        self.process = self.connection = None
        self.load_seconds = []

    def start(self):
        if self.process is not None:
            return
        context = multiprocessing.get_context("spawn")  # never fork CUDA state
        self.connection, child = context.Pipe()
        self.process = context.Process(
            target=_worker, args=(child, self.factory, self.settings), daemon=True
        )
        self.process.start()
        child.close()
        try:
            if not self.connection.poll(self.startup):
                raise RuntimeError("Model startup exceeded separate startup budget")
            ready = self.connection.recv()
            if not ready.get("ready"):
                error = ready.get("startup_error", {})
                raise RuntimeError(
                    "Submission worker did not initialize: "
                    + json.dumps(error, sort_keys=True)
                )
            self.load_seconds.append(ready["load_seconds"])
        except BaseException:
            self.close()
            raise

    def close(self, *, final=False):
        if self.process is not None:
            if self.process.is_alive():
                self.process.kill()  # SIGKILL; independent of Python/GPU cooperation
            # A large killed model can take longer than one second to release
            # its threads/mappings. Only final, post-output cleanup gets this
            # extra reaping budget; sample timeout cleanup stays at one second.
            self.process.join(timeout=30 if final else 1)
            if self.process.is_alive():
                raise RuntimeError("Worker did not exit after SIGKILL; stop this run")
            self.process.close()
            self.process = None
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def run(self, row, directory):
        directory = Path(directory)
        # A durable attempt is never silently replayed, even after a parent crash.
        if directory.exists():
            raise FileExistsError("Watchdog attempt already exists")
        self.start()
        directory.mkdir(parents=True, exist_ok=False)
        atomic_json(directory / "input.json", row)
        started = time.monotonic()
        reason, result = None, None
        try:
            self.connection.send(str(directory.resolve()))
            remaining = max(0, self.seconds - (time.monotonic() - started))
            if not self.connection.poll(remaining):
                reason = "hard_timeout"
            elif self.connection.recv() != "done":
                reason = "worker_protocol_error"
            elif time.monotonic() - started >= self.seconds:
                reason = "hard_timeout"
            else:
                result = json.loads((directory / "result.json").read_text())
                if "error_type" in result:
                    reason = "worker_error"
        except (EOFError, BrokenPipeError, OSError):
            reason = "worker_exit"
        except BaseException:
            self.close()
            raise
        if reason:
            self.close()
            progress_path = directory / "progress.json"
            progress = (
                json.loads(progress_path.read_text()) if progress_path.exists() else {}
            )
            pending = progress.get("pending_tool_call")
            result = {
                "prediction": {
                    "tool_calls": progress.get("tool_calls", []),
                    "state_hash": progress.get("state_hash"),
                },
                "trace": {
                    "stop_reason": reason,
                    "timed_out": reason == "hard_timeout",
                    "execution_error": reason != "hard_timeout",
                    "pending_tool_call": pending,
                    "actual_calls_complete": progress.get("calls_journaled", False),
                    "tool_completion_known": pending is None,
                    "state_hash_known": progress.get("state_hash") is not None,
                    "trace": [],
                },
            }
        elapsed = time.monotonic() - started
        result["prediction"]["id"] = row["id"]
        result["trace"].update(
            {
                "id": row["id"],
                "pipeline_elapsed_seconds": result["trace"].get("elapsed_seconds"),
                "elapsed_seconds": elapsed,
                "watchdog_seconds": self.seconds,
                "watchdog_kind": "spawn-process-sigkill",
                "watchdog_fired": reason == "hard_timeout",
                "deadline_overrun_seconds": max(0, elapsed - self.seconds),
                "timing_scope": "sample-dispatch-through-result-including-cleanup",
            }
        )
        atomic_json(directory / "outcome.json", result)
        return result


def run_guarded_samples(rows, store, watchdog, attempts, *, check_first=0):
    """Recover durable outcomes; never re-execute interrupted/uncertain attempts."""
    attempts = Path(attempts)
    completed = set(store.completed)
    prefix_errors = 0
    try:
        for index, row in enumerate(rows):
            if check_first and index == check_first and prefix_errors:
                raise ValueError(
                    "CUDA smoke prefix has execution errors; preserve outcomes"
                )
            if row["id"] in completed:
                if index < check_first:
                    previous = attempts / f"{index:06d}" / "outcome.json"
                    prefix_errors += bool(
                        json.loads(previous.read_text())["trace"].get("execution_error")
                    )
                continue
            directory = attempts / f"{index:06d}"
            if directory.exists():
                outcome = directory / "outcome.json"
                if not outcome.exists():
                    raise ValueError("Unresolved watchdog attempt; do not retry sample")
                if json.loads((directory / "input.json").read_text()) != row:
                    raise ValueError("Watchdog attempt input changed; do not reuse")
                result = json.loads(outcome.read_text())
            else:
                result = watchdog.run(row, directory)
            store.append(result["prediction"], result["trace"])
            if index < check_first:
                prefix_errors += bool(result["trace"].get("execution_error"))
        if prefix_errors:
            raise ValueError(
                "CUDA smoke prefix has execution errors; preserve outcomes"
            )
    finally:
        watchdog.close()


class CudaSubmissionSample:
    """Gold entrypoint used by Track L; one original ToolEnv per sample."""

    def __init__(self, settings):
        import random

        import numpy as np
        import torch

        from lifemate.backends import TransformersBackend
        from lifemate.data import load_runtime, tools_from_catalog

        random.seed(2026)
        np.random.seed(2026)
        torch.manual_seed(2026)
        torch.cuda.manual_seed_all(2026)
        torch.backends.cudnn.benchmark = False
        self.root = Path(settings["root"])
        self.split = settings.get("split", "train")
        self.config = dict(settings["config"])
        if settings.get("fewshot"):
            from lifemate.fewshot import FewShotBank

            bank = settings["fewshot"]
            self.config["fewshot_bank"] = FewShotBank(
                bank["directory"], bank["original_manifest"]
            )
        self.initial_state_hashes = settings.get("initial_state_hashes")
        self.catalog = tools_from_catalog(self.root, self.split)
        self.runtime = load_runtime(self.root, self.split)
        self.backend = TransformersBackend(
            settings["model"],
            context_limit=self.config["context_limit"],
            cuda_attention=settings.get("cuda_attention", "auto"),
            precision=settings.get("cuda_dtype", "auto"),
        )
        if any(p.device.type != "cuda" for p in self.backend.model.parameters()):
            raise RuntimeError("CPU/disk offload invalidates CUDA measurement")
        self.tensor_count = sum(p.numel() for p in self.backend.model.parameters())
        if self.tensor_count >= 5_000_000_000:
            raise ValueError("Actual LLM tensors must be <5B")

        reset_prefix_cache = self.backend.start_sample

        def start_sample():
            reset_prefix_cache()
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()

        def memory_stats():
            torch.cuda.synchronize()
            return {
                "cuda_peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                "cuda_peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
            }

        self.backend.start_sample = start_sample
        self.backend.memory_stats = memory_stats

    def sample_environment(self, sample_id, publish):
        env = self.runtime.ToolEnv(
            getattr(self, "split", "train"), sample_id, root=self.root
        )
        expected = getattr(self, "initial_state_hashes", None)
        if expected is not None and env.get_state_hash() != expected.get(sample_id):
            raise ValueError("Initial state differs from the ToolEnv preparation hash")
        return RecordedEnvironment(env, publish)

    def __call__(self, row, publish):
        from lifemate.pipeline import run_sample

        env = self.sample_environment(row["id"], publish)
        config = {k: v for k, v in self.config.items() if k != "context_limit"}
        prediction, trace, _ = run_sample(
            row,
            getattr(self, "split", "train"),
            self.root,
            self.catalog,
            env,
            self.backend,
            **config,
        )
        trace["actual_llm_parameters"] = self.tensor_count
        return {"prediction": prediction, "trace": trace}
