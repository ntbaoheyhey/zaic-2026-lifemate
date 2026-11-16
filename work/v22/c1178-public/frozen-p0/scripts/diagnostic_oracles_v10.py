"""Local label-aware oracle inference. Never upload or use for submission."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import time
from pathlib import Path

from diagnose_v10 import selected

from lifemate.backends import MLXBackend
from lifemate.data import load_runtime, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.native_agent import parse_native_plan
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json


def xml_call(name, arguments):
    values = []
    for key, value in arguments.items():
        text = (
            value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        )
        values.append(f"<parameter={key}>\n{text}\n</parameter>")
    return (
        f"<tool_call>\n<function={name}>\n"
        + "\n".join(values)
        + "\n</function>\n</tool_call>"
    )


class OracleBackend:
    """Expose only names, never gold arguments/results or target environment."""

    def __init__(self, backend, names, mode, env, catalog):
        self.backend, self.names, self.mode = backend, names, mode
        self.env, self.catalog = env, catalog
        self.interventions = []

    def __getattr__(self, name):
        return getattr(self.backend, name)

    def complete(self, messages, tools, **kwargs):
        done = len(self.env.get_tool_calls())
        if not self.names or (self.mode == "sequence" and done >= len(self.names)):
            self.backend.last_finish_reason = "oracle_stop"
            self.backend.last_generated_tokens = 0
            self.interventions.append({"oracle_stop": True, "executed": done})
            return "Đã hoàn tất."
        messages = copy.deepcopy(messages)
        if self.mode == "names":
            names = sorted(set(self.names))
            hint = (
                "Chẩn đoán oracle: chỉ các tool sau cần cho yêu cầu cuối: "
                + json.dumps(names)
            )
            hint += (
                ". Tự quyết định thứ tự, số lần và argument từ input cùng kết quả tool."
            )
            tools = [t for t in tools if t["function"]["name"] in names]
        else:
            name = self.names[done]
            hint = f"Chẩn đoán oracle: call tiếp theo có tên {name}. Chỉ sinh một tool call này, tự điền argument từ yêu cầu/context/history/kết quả tool. Không có argument gold được cung cấp."
        messages[0]["content"] += "\n" + hint
        reply = self.backend.complete(messages, tools=tools, **kwargs)
        event = {"executed_before": done, "raw_model_output": reply}
        if self.mode == "names":
            try:
                plan, _ = parse_native_plan(reply, self.catalog)
                if any(p["name"] not in self.names for p in plan):
                    raise ValueError("Name outside the oracle set")
            except (ValueError, TypeError) as error:
                event["parse_error"] = str(error)
                reply = "<tool_call>"
        if self.mode == "sequence":
            event["forced_name"] = name
            try:
                plan, _ = parse_native_plan(reply, self.catalog)
                if not plan:
                    raise ValueError("No argument proposal")
                event["model_name"] = plan[0]["name"]
                event["discarded_extra_proposals"] = len(plan) - 1
                reply = xml_call(name, plan[0]["arguments"])
            except (ValueError, TypeError) as error:
                event["parse_error"] = str(error)
                # Force the existing controller's format repair, never fabricate args.
                reply = "<tool_call>"
        self.interventions.append(event)
        return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--mode", choices=["names", "sequence"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Never overwrite an existing oracle artifact")
    if args.offset < 0 or (args.limit is not None and args.limit < 1):
        raise ValueError("Require a nonnegative offset and positive chunk size")
    rows = selected(args.root, "dev-A")[args.offset :][: args.limit]
    if not rows:
        raise ValueError("Empty diagnostic chunk")
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    bank = FewShotBank("outputs/e5-fewshot-bank-v4-02")
    lock = json.loads(Path("outputs/handoff/mac-model.json").read_text())
    if (
        lock.get("session") != "D"
        or not Path("outputs/handoff/mac-model.lockdir").is_dir()
    ):
        raise ValueError("D must own the shared Mac lock")
    run = {
        "status": "running",
        "oracle": args.mode,
        "samples": len(rows),
        "offset": args.offset,
        "model": args.model,
        "ids": [r["id"] for r in rows],
        "label_fields_exposed": ["tool_names"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sequence_caveat": "Exact name/order/count includes oracle stopping. Arguments are model generated; native schema/reference/L3 checks remain. No latency claim.",
    }
    atomic_json(args.output.with_suffix(".run.json"), run)
    backend = MLXBackend(args.model)
    with (
        args.output.open("x") as pred,
        args.output.with_suffix(".traces.jsonl").open("x") as tracefile,
    ):
        for index, row in enumerate(rows):
            env = runtime.ToolEnv("train", row["id"], root=args.root)
            names = [c["name"] for c in row["label"]["tool_calls"]]
            wrapped = OracleBackend(backend, names, args.mode, env, catalog)
            started = time.monotonic()
            prediction, trace, _ = run_sample(
                row,
                "train",
                args.root,
                catalog,
                env,
                wrapped,
                controller="native",
                timeout=60,
                max_steps=10,
                max_tokens=256,
                block_repeated_calls=True,
                min_generation_seconds=3,
                fewshot_bank=bank,
                fewshot_token_budget=2048,
            )
            prediction["id"] = row["id"]
            trace.update(
                id=row["id"],
                oracle_interventions=wrapped.interventions,
                oracle_name_sequence=names,
            )
            pred.write(json.dumps(prediction, ensure_ascii=False) + "\n")
            tracefile.write(json.dumps(trace, ensure_ascii=False) + "\n")
            pred.flush()
            tracefile.flush()
            print(
                json.dumps(
                    {
                        "index": index + 1,
                        "id": row["id"],
                        "seconds": round(time.monotonic() - started, 2),
                    }
                ),
                flush=True,
            )
    run.update(status="complete")
    atomic_json(args.output.with_suffix(".run.json"), run)


if __name__ == "__main__":
    main()
