"""TRAIN-only rollout boundary; no launch, model selection or training export."""

import copy
import hashlib
import json
import time
import weakref
from pathlib import Path

from submission_runtime import HardWatchdog, RecordedEnvironment
from v19_rollout_sampling import TrainingSampler

from lifemate.data import make_input
from lifemate.native_agent import run_agent


def attempt_key(source_id, attempt):
    if not isinstance(source_id, str) or not source_id or type(attempt) is not int:
        raise ValueError("Invalid TRAIN attempt identity")
    if attempt < 0:
        raise ValueError("Negative TRAIN attempt")
    return hashlib.sha256(
        json.dumps([source_id, attempt], separators=(",", ":")).encode()
    ).hexdigest()


class TrainingRolloutSample:
    """Use only frozen visible inputs; construct a fresh environment per attempt.

    The factory, catalog, model and source pins must be established by a later
    preregistered job. This dependency-injected handler does not load a model.
    Use run_training_attempts, which supplies the process watchdog, to execute it.
    """

    def __init__(
        self,
        sampler,
        rows,
        catalog,
        env_factory,
        initial_hashes,
        *,
        attempts=2,
        controller_options=None,
    ):
        if not isinstance(sampler, TrainingSampler):
            raise TypeError("An isolated TrainingSampler is required")
        ids = [row["id"] for row in rows]
        if (
            len(set(ids)) != len(ids)
            or set(ids) != sampler.allowed_sources
            or set(initial_hashes) != set(ids)
            or any(not isinstance(h, str) or not h for h in initial_hashes.values())
            or type(attempts) is not int
            or attempts < 1
        ):
            raise ValueError("Frozen TRAIN rows, initial hashes and allowlist differ")
        self.items = {
            row["id"]: copy.deepcopy(make_input(row, "train")) for row in rows
        }
        self.sampler, self.catalog = sampler, copy.deepcopy(catalog)
        self.env_factory = env_factory
        self.initial_hashes = dict(initial_hashes)
        self.attempts = attempts
        self.controller_options = copy.deepcopy(controller_options or {})
        safe_flags = {
            "normalize_arguments",
            "block_repeated_calls",
            "contact_ambiguity_guard",
            "partial_capability_prompt",
        }
        if not self.controller_options.keys() <= safe_flags | {
            "min_generation_seconds"
        }:
            raise ValueError("Unapproved TRAIN controller option")
        if any(
            type(v) is not bool
            for k, v in self.controller_options.items()
            if k in safe_flags
        ):
            raise ValueError("Controller flags must be explicit booleans")
        minimum = self.controller_options.get("min_generation_seconds", 0)
        if type(minimum) not in {int, float} or not 0 <= minimum <= 30:
            raise ValueError("Invalid minimum generation budget")
        self.seen = set()
        self.environments = weakref.WeakSet()

    def __call__(self, row, publish):
        started = time.monotonic()
        if set(row) != {"id", "attempt"}:
            raise ValueError("Only TRAIN source and attempt identity may be dispatched")
        source, attempt = row["id"], row["attempt"]
        key = attempt_key(source, attempt)
        if source not in self.items or attempt >= self.attempts or key in self.seen:
            raise ValueError("Unregistered or repeated TRAIN attempt")
        # Failed attempts remain consumed. Parent journals also survive worker death.
        self.seen.add(key)
        env = self.env_factory(source)
        if env in self.environments:
            raise ValueError("ToolEnv instance reused across TRAIN attempts")
        self.environments.add(env)
        if env.get_tool_calls() or env.get_state_hash() != self.initial_hashes[source]:
            raise ValueError("TRAIN environment is not fresh or initial state changed")
        with self.sampler.attempt(source, attempt) as receipt:

            def publish_attempt(progress):
                publish({**progress, "sampling": copy.deepcopy(receipt)})

            recorded = RecordedEnvironment(env, publish_attempt)
            prediction, trace = run_agent(
                copy.deepcopy(self.items[source]),
                self.catalog,
                recorded,
                self.sampler,
                timeout=max(0, 30 - (time.monotonic() - started)),
                max_steps=10,
                max_calls=10,
                max_tokens=256,
                soft_deadline=started + 27.5,
                **self.controller_options,
            )
            recorded.snapshot()
            trace["sampling"] = copy.deepcopy(receipt)
            trace["initial_state_hash"] = self.initial_hashes[source]
            trace["training_rollout_only"] = True
            trace["controller_options"] = copy.deepcopy(self.controller_options)
            trace["execution_error"] = trace["stop_reason"] in {
                "backend_error",
                "tool_error",
            }
            return {"prediction": prediction, "trace": trace}


def run_training_attempts(watchdog, attempts, directory):
    """Execute a frozen list once; preserve successful and failed outcome files.

    An existing attempt directory always blocks replay, including after a crash.
    No timeout retries, filtering, score-based selection or implicit resume occurs.
    """
    if not isinstance(watchdog, HardWatchdog) or not 0 < watchdog.seconds <= 30:
        raise TypeError("The existing hard process watchdog is required")
    attempts = list(attempts)
    keys = []
    for row in attempts:
        if set(row) != {"id", "attempt"}:
            raise ValueError("Unexpected TRAIN dispatch fields")
        keys.append(attempt_key(row["id"], row["attempt"]))
    directory = Path(directory)
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("Empty or duplicate TRAIN attempt list")
    if any((directory / key).exists() for key in keys):
        raise FileExistsError("Existing TRAIN attempt; never silently replay")
    outcomes = []
    try:
        for row, key in zip(attempts, keys):
            outcomes.append(watchdog.run(row, directory / key))
    finally:
        watchdog.close()
    return outcomes
