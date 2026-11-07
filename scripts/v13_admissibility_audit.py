"""T-004 offline finite-set audit; candidate construction never receives targets."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.native_agent import parse_native_plan
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def eligible_ids():
    original = json.loads(Path("outputs/splits.json").read_text())["partitions"][
        "train"
    ]
    agent = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )["ids"]
    loss = json.loads(
        Path("outputs/p4-training-partition-01/manifest.json").read_text()
    )["partitions"]["train-heldout"]
    result = set(original) - set(agent) - set(loss)
    if len(result) != 911:
        raise ValueError("Eligible train membership changed")
    return result


class Tracker:
    """Accept only catalog, whitelisted user input and actual call/result pairs."""

    def __init__(self, catalog, item):
        self.catalog = catalog
        self.refs = {
            spec["x-ref"]
            for tool in catalog.values()
            for spec in tool.get("parameters", {}).get("properties", {}).values()
            if spec.get("type") == "string" and "x-ref" in spec
        }
        self.seen = defaultdict(set)
        text = [item["request"]]
        text += [t["text"] for t in item.get("history", []) if t["role"] == "user"]
        self.literals = set(re.findall(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", "\n".join(text)))
        for turn in item.get("history", []):
            if turn["role"] != "assistant":
                continue
            calls, results = (
                turn.get("tool_calls") or [],
                turn.get("tool_results") or [],
            )
            if len(calls) != len(results):
                raise ValueError("Incomplete historical call/result provenance")
            for call, result in zip(calls, results, strict=True):
                self.observe(call, result)

    def observe(self, call, result):
        if not isinstance(result, dict) or result.get("ok") is not True:
            return
        name = call["name"]
        namespace = name.split(".")[0]
        for ref in self.refs:
            app, collection = ref.split(".", 1)
            if app != namespace or "." in collection:
                continue
            singular = (
                collection[:-3] + "y"
                if collection.endswith("ies")
                else collection.removesuffix("s")
            )
            for key in {collection, singular}:
                records = result.get(key, [])
                if isinstance(records, dict):
                    records = [records]
                if not isinstance(records, list):
                    continue
                for row in records:
                    if isinstance(row, dict) and isinstance(row.get("id"), str):
                        self.seen[ref].add(row["id"])
        props = self.catalog.get(name, {}).get("parameters", {}).get("properties", {})
        for field, value in call.get("arguments", {}).items():
            ref = props.get(field, {}).get("x-ref")
            if ref in self.refs and isinstance(value, str):
                self.seen[ref].add(value)

    def candidates(self, name, field):
        spec = (
            self.catalog.get(name, {})
            .get("parameters", {})
            .get("properties", {})
            .get(field, {})
        )
        if spec.get("type") != "string":
            return "unsupported", None
        if "enum" in spec:
            if not all(isinstance(v, str) for v in spec["enum"]):
                return "unsupported", None
            return "enum", set(spec["enum"])
        ref = spec.get("x-ref")
        if ref:
            if not self.seen[ref]:
                return "unknown_xref", None
            return "xref", self.seen[ref] | self.literals
        return "unsupported", None


def fields(tracker, action, source, origin, step, target=None):
    rows = []
    for key, value in action.get("arguments", {}).items():
        kind, candidates = tracker.candidates(action["name"], key)
        record = {
            "source_id": source,
            "origin": origin,
            "step": step,
            "tool": action["name"],
            "field": key,
            "kind": kind,
        }
        if value is None:
            record["kind"] = "null_unmasked"
        elif candidates is not None:
            record["allowed"] = isinstance(value, str) and value in candidates
            record["candidate_count"] = len(candidates)
            if target is not None and key in target.get("arguments", {}):
                expected = target["arguments"][key]
                record["wrong"] = type(value) is not type(expected) or value != expected
            if not record["allowed"]:
                record["value"] = value
        rows.append(record)
    return rows


def audit_gold(trajectory, catalog):
    tracker = Tracker(catalog, trajectory["item"])
    rows = []
    for i, step in enumerate(trajectory["steps"]):
        rows += fields(tracker, step["action"], trajectory["id"], "gold", i)
        tracker.observe(step["action"], step["result"])
    return rows


def audit_model(trajectory, trace, catalog):
    tracker = Tracker(catalog, trajectory["item"])
    gold = trajectory["steps"]
    previous = []
    aligned = True
    groups = defaultdict(list)
    for event in trace.get("trace", []):
        groups[event.get("step")].append(event)
    rows, diagnostics = [], Counter()
    for step, events in groups.items():
        snapshot = copy.deepcopy(tracker)
        replies = {e["model_output"] for e in events if "model_output" in e}
        if len(replies) != 1:
            diagnostics["missing_or_ambiguous_proposal"] += 1
            aligned = False
        else:
            try:
                actions, _ = parse_native_plan(next(iter(replies)), catalog)
            except (ValueError, TypeError):
                actions = []
                diagnostics["malformed_proposal"] += 1
                aligned = False
            for i, action in enumerate(actions):
                target = None
                if aligned and i == 0 and len(previous) < len(gold):
                    expected = gold[len(previous)]["action"]
                    if expected["name"] == action["name"]:
                        target = expected
                        diagnostics["aligned_proposal"] += 1
                    else:
                        diagnostics["wrong_next_tool"] += 1
                else:
                    diagnostics["unaligned_proposal"] += 1
                rows += fields(
                    snapshot, action, trajectory["id"], "model", step, target
                )
        for event in events:
            if "executed" in event:
                actual = {"action": event["executed"], "result": event.get("result")}
                index = len(previous)
                if index >= len(gold) or actual != gold[index]:
                    aligned = False
                previous.append(actual)
                tracker.observe(actual["action"], actual["result"])
            if "validation_error" in event or "not_executed" in event:
                aligned = False
    return rows, diagnostics


def summarize(rows):
    count = Counter()
    sources = defaultdict(set)
    for row in rows:
        prefix = row["origin"] + ":" + row["kind"]
        keys = [prefix]
        if "allowed" in row:
            keys.append(prefix + (":retained" if row["allowed"] else ":excluded"))
        if row.get("wrong") is True:
            keys.append(
                "model:wrong:" + ("admissible" if row["allowed"] else "excluded")
            )
        for key in keys:
            count[key] += 1
            sources[key].add(row["source_id"])
    return {
        k: {"fields": v, "sources": len(sources[k])} for k, v in sorted(count.items())
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--traces")
    parser.add_argument("--model-plan")
    args = parser.parse_args()
    if bool(args.traces) != bool(args.model_plan):
        raise ValueError("Trace audit needs its frozen plan")
    allowed = eligible_ids()
    replay_path = "outputs/p4-g3-gold-01/replay.jsonl"
    replays = {r["id"]: r for r in read_jsonl(replay_path) if r["id"] in allowed}
    catalog = tools_from_catalog(args.data_root, "train")
    rows = [field for r in replays.values() for field in audit_gold(r, catalog)]
    diagnostics = Counter()
    provenance = {replay_path: digest(replay_path), "audit_code": digest(__file__)}
    if args.traces:
        plan = json.loads(Path(args.model_plan).read_text())
        traces = read_jsonl(args.traces)
        if {r["id"] for r in traces} != set(plan["ids"]) or not set(
            plan["ids"]
        ) <= allowed:
            raise ValueError("Incomplete traces or unapproved sources")
        if set(plan["ids"]) - set(replays):
            raise ValueError("Missing matching gold replay")
        for trace in traces:
            result, counts = audit_model(replays[trace["id"]], trace, catalog)
            rows.extend(result)
            diagnostics.update(counts)
        provenance.update({p: digest(p) for p in [args.traces, args.model_plan]})
    summary = summarize(rows)
    excluded = sum(
        v["fields"]
        for k, v in summary.items()
        if k.startswith("gold:") and k.endswith(":excluded")
    )
    wrong = summary.get("model:wrong:excluded", {"fields": 0, "sources": 0})
    verdict = (
        "reject_gold_exclusion"
        if excluded
        else "pass"
        if wrong["fields"] >= 10 and wrong["sources"] >= 10
        else "insufficient_error_exclusion"
    )
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(
        output / "report.json",
        {
            "ticket": "T-004",
            "eligible_sources": len(allowed),
            "replay_sources": len(replays),
            "missing_replay_sources": sorted(allowed - set(replays)),
            "counts": summary,
            "model_diagnostics": dict(diagnostics),
            "verdict": verdict,
            "inputs_sha256": provenance,
            "scope": "Offline admissibility only; no causal score gain or inference mask",
        },
    )
    atomic_json(output / "fields.json", rows)
    print(
        json.dumps(
            {
                "verdict": verdict,
                "replay_sources": len(replays),
                "gold_excluded": excluded,
                "wrong_excluded": wrong,
            }
        )
    )


if __name__ == "__main__":
    main()
