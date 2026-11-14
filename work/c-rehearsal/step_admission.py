"""Diagnose step admission with invented timings and the frozen controller."""

from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import build, dump


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Clock:
    def __init__(self):
        # Three invented seconds of input/preprocessing, counted in sample time.
        self.now = 3.0

    def monotonic(self):
        return self.now


class Scripted:
    def __init__(self, clock, durations, environment, *, cold_second=False):
        self.clock, self.durations, self.environment = clock, durations, environment
        self.cold_second = cold_second
        self.invocations = []
        self.tokenizer = SimpleNamespace(
            chat_template='<tool_call>{"name":"x","arguments":{}}</tool_call>'
        )
        self.prefix_cache = object()
        self.last_cached_tokens = 0
        self.last_prefill_seconds = 1.0
        self.last_finish_reason = "stop"
        self.last_generated_tokens = 16

    def complete(self, messages, *, tools, max_tokens, deadline):
        step = len(self.invocations)
        duration = self.durations[step]
        self.invocations.append(
            {
                "step": step,
                "started": self.clock.now,
                "planned_seconds": duration,
                "deadline": deadline,
                "prior_calls": copy.deepcopy(self.environment.get_tool_calls()),
                "prior_state_hash": self.environment.get_state_hash(),
            }
        )
        self.last_cached_tokens = 0 if step == 0 else 128
        self.last_prefill_seconds = min(1.0, duration / 2) if step == 0 else 0.1
        if self.cold_second and step == 1:
            self.last_cached_tokens = 0
            self.last_prefill_seconds = duration - 0.5
        self.last_generate_seconds = duration - self.last_prefill_seconds
        if self.clock.now + duration >= deadline:
            self.clock.now = deadline
            raise TimeoutError("Scripted generation respects its supplied deadline")
        self.clock.now += duration
        if step == 3:
            return "Finished."
        call = {
            "name": "notes.create",
            "arguments": {"content": f"Admission rehearsal note {step + 1}."},
        }
        return "<tool_call>" + json.dumps(call) + "</tool_call>"


def exercise(
    native, runtime, fixture, catalog, durations, controller, *, cold_second=False
):
    row = fixture["rows"][0]
    environment = runtime.ToolEnv(
        fixture["split"], row["id"], root=Path(fixture["root"])
    )
    clock = Clock()
    backend = Scripted(clock, durations, environment, cold_second=cold_second)
    item = {
        "context": row["context"],
        "history": [],
        "request": "Create three notes, numbered one, two and three.",
    }
    options = {
        name: value
        for name, value in controller.items()
        if name in inspect.signature(native.run_agent).parameters
        and name not in {"timeout", "soft_deadline"}
    }
    # Replace only this module's time binding, never the shared time module.
    # No guard, branch, controller source or prediction is patched.
    with patch.object(native, "time", SimpleNamespace(monotonic=clock.monotonic)):
        prediction, trace = native.run_agent(
            item,
            catalog,
            environment,
            backend,
            timeout=30.0 - clock.now,
            soft_deadline=27.0,
            **options,
        )
    return {
        "durations": durations,
        "cold_second": cold_second,
        "sample_elapsed_seconds": clock.now,
        "preprocessing_seconds": 3.0,
        "hard_boundary": 30.0,
        "soft_boundary": 27.0,
        "controller_options": options,
        "prediction": prediction,
        "trace": trace,
        "invocations": backend.invocations,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--kit-root", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument(
        "--expect-fixed",
        action="store_true",
        help="Require the feasible action to execute on a corrected frozen source",
    )
    args = parser.parse_args()
    directory, context = args.directory.resolve(), args.context.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    sys.dont_write_bytecode = True
    os.environ.update(
        PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"
    )
    release_path = context / "release.json"
    release_pin = digest(release_path)
    release = json.loads(release_path.read_text())
    assert release["watchdog_seconds"] == 30 and release["internal_seconds"] == 27
    pins = {
        name: sha
        for name, sha in release["source_sha256"].items()
        if name.startswith("package/")
    }
    assert pins and all(digest(context / name) == sha for name, sha in pins.items())
    sys.path[:0] = [str(context / "package/src")]
    from lifemate import native_agent
    from lifemate.data import load_runtime, tools_from_catalog

    fixture = build(directory, "layout-private", args.kit_root)
    runtime = load_runtime(Path(fixture["root"]), fixture["split"])
    catalog = tools_from_catalog(Path(fixture["root"]), fixture["split"])
    cases = {}
    for name, durations, cold in (
        ("long_previous", [2.0, 14.0, 0.5, 0.1], False),
        ("balanced_previous", [8.0, 8.0, 0.5, 0.1], False),
        ("cold_prefill_adjusted", [2.0, 14.0, 0.5, 0.1], True),
        ("next_step_exceeds_deadline", [8.0, 8.0, 9.0, 0.1], False),
        ("fresh_sample", [0.5, 0.5, 0.5, 0.1], False),
    ):
        cases[name] = exercise(
            native_agent,
            runtime,
            fixture,
            catalog,
            durations,
            release["controller"],
            cold_second=cold,
        )
    long = cases["long_previous"]
    balanced = cases["balanced_previous"]
    cold = cases["cold_prefill_adjusted"]
    late = cases["next_step_exceeds_deadline"]
    fresh = cases["fresh_sample"]
    stopped = long["trace"]["trace"][-1]
    admitted = balanced["invocations"][2]
    long_before_third = (
        long["invocations"][2]
        if len(long["invocations"]) > 2
        else {
            "prior_state_hash": long["prediction"]["state_hash"],
            "prior_calls": long["prediction"]["tool_calls"],
            "started": long["sample_elapsed_seconds"],
        }
    )
    checks = {
        "all_scripted_calls_validate": all(
            "validation_error" not in event and "error" not in event
            for case in cases.values()
            for event in case["trace"]["trace"]
        ),
        "same_state_before_third_action": long_before_third["prior_state_hash"]
        == admitted["prior_state_hash"],
        "same_calls_before_third_action": long_before_third["prior_calls"]
        == admitted["prior_calls"],
        "same_elapsed_before_third_action": long_before_third["started"]
        == admitted["started"]
        == 19.0,
        "short_action_feasible_under_unchanged_bounds": len(
            balanced["prediction"]["tool_calls"]
        )
        == 3
        and balanced["sample_elapsed_seconds"] == 19.6
        and balanced["trace"]["stop_reason"] == "final_text",
        "cold_prefill_case_preserves_actions": cold["prediction"]
        == balanced["prediction"]
        and cold["sample_elapsed_seconds"] == balanced["sample_elapsed_seconds"],
        "late_generation_still_stops_at_soft_deadline": len(
            late["prediction"]["tool_calls"]
        )
        == 2
        and late["sample_elapsed_seconds"] == 27.0
        and late["trace"]["stop_reason"] == "soft_deadline",
        "fresh_sample_unaffected": fresh["prediction"] == balanced["prediction"]
        and fresh["sample_elapsed_seconds"] < 5.0,
        "every_generation_gets_same_soft_boundary": all(
            call["deadline"] == 27.0
            for case in cases.values()
            for call in case["invocations"]
        ),
        "hard_boundary_preserved": all(
            case["sample_elapsed_seconds"] <= case["hard_boundary"] == 30.0
            for case in cases.values()
        ),
        "frozen_source_unchanged": digest(release_path) == release_pin
        and all(digest(context / name) == sha for name, sha in pins.items()),
    }
    if args.expect_fixed:
        checks.update(
            long_previous_preserves_feasible_action=long["prediction"]
            == balanced["prediction"]
            and long["sample_elapsed_seconds"] == 19.6
            and long["trace"]["stop_reason"] == "final_text",
            no_previous_step_estimate_discards_actions=all(
                event.get("not_executed")
                != "predicted next step exceeds soft budget"
                for case in cases.values()
                for event in case["trace"]["trace"]
            ),
        )
    else:
        checks.update(
            long_previous_discards_third_action=len(long["prediction"]["tool_calls"])
            == 2
            and stopped.get("not_executed")
            == "predicted next step exceeds soft budget",
            eight_seconds_remain_but_estimate_is_fourteen=stopped.get(
                "remaining_seconds"
            )
            == 8.0
            and stopped.get("estimated_step_seconds") == 14.0,
        )
    imported = {
        name: str(Path(module.__file__).resolve().relative_to(context))
        for name, module in sys.modules.items()
        if name.startswith("lifemate") and getattr(module, "__file__", None)
    }
    checks["imports_match_frozen_pins"] = all(p in pins for p in imported.values())
    report = {
        "time": datetime.now(timezone.utc).isoformat(),
        "source_commit": release["source_commit"],
        "release_manifest_sha256": release_pin,
        "native_agent_sha256": pins["package/src/lifemate/native_agent.py"],
        "harness_sha256": digest(__file__),
        "fixture_builder_sha256": digest(Path(__file__).with_name("fixtures.py")),
        "imports": imported,
        "cases": cases,
        "checks": checks,
        "pass": all(checks.values()),
        "expect_fixed": args.expect_fixed,
        "finding": (
            "Corrected source preserves feasible actions and enforced deadlines."
            if args.expect_fixed
            else "The previous-step estimate can discard a feasible short action."
        ),
        "scope": "Invented inputs and timings, train kit schemas/runtime, unmodified frozen controller. Logical30s/27s bounds are preserved. No models, actual latency, process watchdog, GPU, image, public parity or score qualification is claimed.",
    }
    dump(directory / "report.json", report)
    print(json.dumps({"cases": len(cases), "checks": checks, "pass": report["pass"]}))
    if not report["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
