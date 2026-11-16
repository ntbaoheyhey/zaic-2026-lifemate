"""Pure CPU contracts for the v18.1 ORIG/RN and label-free screening gates."""

from __future__ import annotations

import copy
import hashlib
import json
import math

from v18_function_mask import (
    META,
    property_names,
    rename_schema,
    rename_values,
    replace_identifiers,
)


class RenameCatalog:
    """One frozen mapping for schemas, gold calls, demos and historical calls.

    Descriptions, enum values, user text and observed result values are unchanged.
    The missing-information protocol stays fixed; its referents are renamed.
    """

    def __init__(self, catalog, seed="v18.1-rn-01"):
        self.catalog = catalog

        def name(kind, original):
            return (
                kind
                + hashlib.sha256(f"{seed}:{kind}:{original}".encode()).hexdigest()[:12]
            )

        apps = {key.split(".", 1)[0] for key in catalog if key != META}
        self.apps = {app: name("a_", app) for app in sorted(apps)}
        self.tools = {
            key: self.apps[key.split(".", 1)[0]] + "." + name("f_", key)
            if key != META
            else key
            for key in catalog
        }
        self.parameters = {
            key: {
                p: name("p_", p) if key != META else p
                for p in property_names(spec["parameters"])
            }
            for key, spec in catalog.items()
        }
        if len(set(self.tools.values())) != len(self.tools):
            raise ValueError("RN tool-name collision")
        for mapping in self.parameters.values():
            if len(set(mapping.values())) != len(mapping):
                raise ValueError("RN parameter-name collision")

    def action(self, call):
        old = call["name"]
        if old not in self.catalog:
            raise ValueError("RN call is outside the frozen full catalog")
        args = rename_values(
            call.get("arguments", {}),
            self.catalog[old]["parameters"],
            self.parameters[old],
        )
        if old == META:
            referred = args["tool_name"]
            if referred not in self.tools:
                raise ValueError("Unknown missing-information tool referent")
            args["tool_name"] = self.tools[referred]
            args["params"] = [self.parameters[referred][p] for p in args["params"]]
        return {**copy.deepcopy(call), "name": self.tools[old], "arguments": args}

    def message(self, message):
        result = copy.deepcopy(message)
        for call in result.get("tool_calls", []):
            call["function"] = self.action(call["function"])
        if result.get("role") == "tool":
            result["name"] = self.tools[result["name"]]
        if (
            result.get("role") == "system"
            and "\nCURRENT CONTEXT:\n" in result["content"]
        ):
            prefix, text = result["content"].rsplit("\nCURRENT CONTEXT:\n", 1)
            context = json.loads(text)
            context["installed_apps"] = [
                self.apps.get(a, a) for a in context["installed_apps"]
            ]
            prefix = replace_identifiers(prefix, {**self.apps, **self.tools})
            result["content"] = (
                prefix
                + "\nCURRENT CONTEXT:\n"
                + json.dumps(context, ensure_ascii=False, separators=(",", ":"))
            )
        return result

    def spec(self, spec):
        result = copy.deepcopy(spec)
        old = spec["name"]
        result["name"] = self.tools[old]
        result["parameters"] = rename_schema(spec["parameters"], self.parameters[old])
        return result

    def transform(self, messages, assistant, tools):
        return (
            [self.message(m) for m in messages],
            self.message(assistant),
            [{**copy.deepcopy(t), "function": self.spec(t["function"])} for t in tools],
        )


def public_slice(rows, train_apps, *, total=160, unseen_count=110):
    """Freeze membership from input IDs and installed apps, never predictions."""
    if len({r["id"] for r in rows}) != len(rows) or not 0 <= unseen_count <= total:
        raise ValueError("Invalid public slice inputs")
    groups = {False: [], True: []}
    for row in rows:
        novel = bool(set(row["context"]["installed_apps"]) - set(train_apps))
        groups[novel].append(row["id"])
    rank = lambda sid: (hashlib.sha256(sid.encode()).hexdigest(), sid)
    wanted = {True: unseen_count, False: total - unseen_count}
    if any(len(groups[k]) < n for k, n in wanted.items()):
        raise ValueError("Insufficient sources for the frozen slice")
    selected = {
        sid for k, n in wanted.items() for sid in sorted(groups[k], key=rank)[:n]
    }
    return {
        "ids": sorted(selected, key=rank),
        "unseen_count": unseen_count,
        "selection": "SHA256(input ID), 110 unseen-app and 50 known-app inputs",
        "uses_predictions": False,
        "uses_labels": False,
    }


def calibrate_eos(rows):
    """Largest recall of actionable requests under the fixed true-empty limit.

    With stop iff p_eos > tau, the largest feasible tau recovers the most
    actionable requests. Ties are indivisible; no source-specific rule exists.
    """
    if not rows or len({r["source_id"] for r in rows}) != len(rows):
        raise ValueError("Calibration requires unique first decisions")
    if any(
        r["step"] != 0
        or r["panel"] == "RN"
        or r.get("timed_out")
        or not math.isfinite(r["p_eos"])
        or not 0 <= r["p_eos"] <= 1
        for r in rows
    ):
        raise ValueError("Incomplete or non-ORIG calibration")
    true_empty = [r for r in rows if r["gold_empty"]]
    if not true_empty or all(r["gold_empty"] for r in rows):
        raise ValueError("Calibration needs empty and actionable requests")
    # Safety is measured on all gold empties, including ones BEST misclassified.
    allowed = len(rows) // 150
    thresholds = sorted(
        {
            -1.0,
            1.0,
            *(r["p_eos"] for r in rows),
            *(math.nextafter(r["p_eos"], -math.inf) for r in true_empty),
        }
    )
    valid = [
        tau
        for tau in thresholds
        if sum(r["p_eos"] <= tau for r in true_empty) <= allowed
    ]
    tau = max(valid)
    return {
        "tau": tau,
        "sources": len(rows),
        "true_empty": len(true_empty),
        "false_forced_empty": sum(r["p_eos"] <= tau for r in true_empty),
        "false_forced_empty_limit": allowed,
        "actionable_call_decisions": sum(
            r["p_eos"] <= tau for r in rows if not r["gold_empty"]
        ),
        "stop_rule": "step0 only: stop iff p_eos > tau",
        "p_call_used_for_threshold": False,
    }


def s1_gate(control, candidate):
    """A two-point RN gain with both ORIG metrics within one point."""
    deltas = {
        panel: {
            metric: candidate[panel][metric] - control[panel][metric]
            for metric in ("tool_accuracy", "exact_call_accuracy")
        }
        for panel in ("ORIG", "RN")
    }
    return {
        "passed": max(deltas["RN"].values()) >= 2.0 - 1e-9
        and min(deltas["ORIG"].values()) >= -1.0 - 1e-9,
        "delta_pp": deltas,
    }


def s2_metrics(predictions, traces, inputs, train_apps, expected_ids):
    """Label-free counts on the frozen slice, including actual calls only."""
    ids = set(expected_ids)
    if not ids or len(ids) != len(expected_ids):
        raise ValueError("S2 requires unique frozen IDs")
    tables = []
    for rows in (predictions, traces, inputs):
        table = {r["id"]: r for r in rows}
        if len(table) != len(rows) or set(table) != ids:
            raise ValueError("S2 rows differ from the frozen slice")
        tables.append(table)
    predictions, traces, inputs = tables
    unseen_inputs = unseen_calls = ask = empty = rejected = 0
    unseen_input_calls = unavailable_traces = 0
    train_apps = set(train_apps)
    for sid in expected_ids:
        novel = set(inputs[sid]["context"]["installed_apps"]) - train_apps
        calls = predictions[sid]["tool_calls"]
        trace = traces[sid]
        journal_only = (
            trace.get("watchdog_fired") is True
            and trace.get("timed_out") is True
            and trace.get("actual_calls_complete") is True
            and trace.get("state_hash_known") is True
            and not trace["trace"]
        )
        executed = [t["executed"] for t in trace["trace"] if "executed" in t]
        if calls != executed and not journal_only:
            raise ValueError("S2 prediction differs from actual call journal")
        unavailable_traces += journal_only
        calls_unseen = any(c["name"].split(".", 1)[0] in novel for c in calls)
        unseen_inputs += bool(novel)
        unseen_calls += calls_unseen
        unseen_input_calls += bool(novel) and calls_unseen
        empty += not calls
        ask += any(c["name"] == "sys.ask_missing_info" for c in calls)
        rejected += sum(bool(t.get("validation_error")) for t in traces[sid]["trace"])
    return {
        "samples": len(ids),
        "ids_sha256": hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest(),
        "empty": empty,
        "ask_samples": ask,
        "unseen_app_inputs": unseen_inputs,
        "unseen_tool_call_samples": unseen_calls,
        "unseen_tool_call_rate": unseen_calls / len(ids),
        "unseen_input_tool_call_rate": unseen_input_calls / unseen_inputs
        if unseen_inputs
        else None,
        "schema_rejections": rejected,
        "schema_rejections_are_lower_bound": bool(unavailable_traces),
        "unavailable_generation_traces": unavailable_traces,
        "timeouts": sum(bool(t["timed_out"]) for t in traces.values()),
        "execution_errors": sum(bool(t["execution_error"]) for t in traces.values()),
        "uses_labels": False,
    }


def s2_gate(control, candidate):
    """v18.2 disaster switch; public scores decide ordinary variation."""
    if any(
        control[k] != candidate[k]
        for k in ("samples", "ids_sha256", "unseen_app_inputs")
    ):
        raise ValueError("S2 comparison requires the same frozen inputs")
    margins = {"empty": 6, "timeouts": 4, "schema_rejections": 2}
    checks = {k: candidate[k] <= control[k] + margin for k, margin in margins.items()}
    checks["execution_errors"] = candidate["execution_errors"] == 0
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "schema_observation_complete": not candidate["unavailable_generation_traces"],
        "rule_version": "v18.2",
    }
