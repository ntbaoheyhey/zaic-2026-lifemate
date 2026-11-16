"""Offline qualification only: frozen controller parity and read-recovery replay."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import statistics
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.grounding_controller import (
    empty_read_result,
    list_lengths,
    recovery_candidates,
)
from lifemate.native_agent import native_protocol, run_agent
from lifemate.run_io import atomic_json


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


class RecordedBackend:
    """Replay saved generations; this does not run or qualify GPU inference."""

    def __init__(self, trace, template):
        self.tokenizer = SimpleNamespace(chat_template=template)
        steps = {}
        for event in trace:
            if "model_output" in event:
                steps.setdefault(event["step"], event)
        self.events = iter(steps.values())
        self.messages = []
        self.last_finish_reason = "stop"

    def complete(self, messages, tools=None, **kwargs):
        self.messages.append(copy.deepcopy({"messages": messages, "tools": tools}))
        event = next(self.events, {"model_output": "Finished", "finish_reason": "stop"})
        self.last_finish_reason = event.get("finish_reason", "stop")
        return event["model_output"]


def parity(repo, source, root, shard, output, tokenizer):
    template_path = tokenizer / "chat_template.jinja"
    template = (
        template_path.read_text()
        if template_path.exists()
        else json.loads((tokenizer / "tokenizer_config.json").read_text())[
            "chat_template"
        ]
    )
    if native_protocol(template) != "json":
        raise ValueError("F4-final requires the pinned Qwen3 JSON tool-call template")
    frozen = source / "src/lifemate/native_agent.py"
    spec = importlib.util.spec_from_file_location("lifemate.frozen_f4_native", frozen)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    catalog = tools_from_catalog(root, "public_test")
    runtime = load_runtime(root, "public_test")
    traces = read_jsonl(shard / "public.traces.jsonl")
    predictions = {r["id"]: r for r in read_jsonl(shard / "public.jsonl")}
    rows = {r["id"]: r for r in read_jsonl(root / "public_test/public_test.jsonl")}
    controller = json.loads((source.parent / "spec.json").read_text())["controller"]
    options = {
        k: v
        for k, v in controller.items()
        if k not in {"controller", "context_limit", "fewshot_token_budget"}
    }
    options["timeout"] = 50
    pairs, failed = [], []
    retained_matches = 0
    for trace in traces:
        row = rows[trace["id"]]
        mapping = {
            segment["audio"]: segment["text"] for segment in trace["asr_segments"]
        }
        item = make_input(row, "public_test", mapping)
        results = []
        for runner in (module.run_agent, run_agent):
            backend = RecordedBackend(trace["trace"], template)
            env = runtime.ToolEnv("public_test", row["id"], root=root)
            with patch("time.monotonic", return_value=100.0):
                prediction, details = runner(item, catalog, env, backend, **options)
            results.append(
                {
                    "prediction": prediction,
                    "conversation": backend.messages,
                    "trace": details,
                }
            )
        hashes = [digest(x) for x in results]
        if hashes[0] != hashes[1]:
            failed.append(row["id"])
        retained = {k: v for k, v in predictions[row["id"]].items() if k != "id"}
        retained_matches += results[0]["prediction"] == retained
        pairs.append({"id": row["id"], "old": hashes[0], "new": hashes[1]})
    report = {
        "mode": "all-flags-off-recorded-generation-parity",
        "samples": len(traces),
        "byte_identical_predictions_conversations_traces": not failed,
        "mismatches": failed,
        "retained_prediction_matches": retained_matches,
        "native_protocol": "json",
        "chat_template_sha256": hashlib.sha256(template.encode()).hexdigest(),
        "pairs_sha256": digest(pairs),
        "baseline_native_sha256": hashlib.sha256(frozen.read_bytes()).hexdigest(),
        "candidate_native_sha256": hashlib.sha256(
            (repo / "src/lifemate/native_agent.py").read_bytes()
        ).hexdigest(),
        "scope": "Full stored shard, fixed generations and clock, real fresh ToolEnv per controller/sample. Byte comparison includes prompts, tools, real predictions/state hashes and controller traces. No GPU generation/timing parity is claimed.",
        "no_model_loaded": True,
        "direct_environment_reads": False,
    }
    atomic_json(output, report)
    atomic_json(output.with_name(output.stem + "-pairs.json"), pairs)
    if failed or retained_matches != len(traces):
        raise ValueError(
            f"All-off parity has {len(failed)} candidate mismatches and "
            f"{len(traces) - retained_matches} retained prediction mismatches"
        )
    return report


def replay(root, shards, output):
    catalog = tools_from_catalog(root, "public_test")
    runtime = load_runtime(root, "public_test")
    rows = {r["id"]: r for r in read_jsonl(root / "public_test/public_test.jsonl")}
    reports, recovered_lengths, mismatches = [], [], []
    for shard in shards:
        for trace in read_jsonl(shard / "public.traces.jsonl"):
            row = rows[trace["id"]]
            allowed = {
                n for a in row["context"]["installed_apps"].values() for n in a["tools"]
            }
            prefix, attempts, count, seen = [], [], 0, set()
            for event in trace["trace"]:
                if "executed" not in event:
                    continue
                original, result = event["executed"], event["result"]
                prefix.append(original)
                seen.add(digest(original))
                candidates = recovery_candidates(original, result, catalog, allowed)
                if not candidates or count >= 3:
                    continue
                env = runtime.ToolEnv("public_test", row["id"], root=root)
                # Original trace prefix is replayed only inside this disposable
                # simulator. Every NEW controller call below is a catalog read.
                observed = None
                for action in prefix:
                    observed = env.call(action["name"], action["arguments"])
                if observed != result:
                    mismatches.append({"id": row["id"], "prefix_calls": len(prefix)})
                    continue
                for candidate in candidates:
                    if (
                        not empty_read_result(observed)
                        or count >= 3
                        or len(prefix) + count >= 10
                    ):
                        break
                    action = candidate["action"]
                    assert catalog[action["name"]]["kind"] == "read"
                    if digest(action) in seen:
                        continue
                    validation = env.validate(action["name"], action["arguments"])
                    attempt = {
                        "original": original,
                        **candidate,
                        "validation": validation,
                        "executed": False,
                    }
                    attempts.append(attempt)
                    if validation.get("ok") is not True:
                        break
                    observed = env.call(action["name"], action["arguments"])
                    seen.add(digest(action))
                    count += 1
                    lengths = list_lengths(observed)
                    attempt.update(
                        executed=True,
                        result=observed,
                        nonempty=any(lengths),
                        list_lengths=lengths,
                    )
                    if any(lengths):
                        recovered_lengths.extend(n for n in lengths if n)
            reports.append({"id": row["id"], "attempts": attempts})
    report = {
        "mode": "offline-read-recovery-replay",
        "samples": len(reports),
        "candidate_samples": sum(bool(r["attempts"]) for r in reports),
        "fires_on_samples": sum(
            any(a["executed"] for a in r["attempts"]) for r in reports
        ),
        "nonempty_recovery_samples": sum(
            any(a.get("nonempty") for a in r["attempts"]) for r in reports
        ),
        "median_nonempty_list_length": statistics.median(recovered_lengths)
        if recovered_lengths
        else None,
        "schema_blocked_attempts": sum(
            not a["validation"].get("ok") for r in reports for a in r["attempts"]
        ),
        "prefix_result_mismatches": mismatches,
        "details_sha256": digest(reports),
        "no_model_loaded": True,
        "direct_environment_reads": False,
        "new_controller_writes": 0,
        "scope": "Diagnostic on stored F4-final generations. Each eligible original prefix is replayed in a fresh ToolEnv; added calls are read-only. No counterfactual model response or public score is inferred.",
    }
    atomic_json(output, report)
    atomic_json(output.with_name(output.stem + "-details.json"), reports)
    if mismatches:
        raise ValueError("Stored result differs from ToolEnv prefix replay")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("parity", "replay"))
    p.add_argument("--repo", type=Path, default=Path.cwd())
    p.add_argument("--source", type=Path)
    p.add_argument("--tokenizer", type=Path)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--shards", type=Path, nargs="+", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.mode == "parity":
        if not args.source or not args.tokenizer:
            p.error("parity requires --source and --tokenizer")
        report = parity(
            args.repo,
            args.source,
            args.root,
            args.shards[0],
            args.output,
            args.tokenizer,
        )
    else:
        report = replay(args.root, args.shards, args.output)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
