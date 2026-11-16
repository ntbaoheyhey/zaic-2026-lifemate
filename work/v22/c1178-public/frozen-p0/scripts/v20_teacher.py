"""V20 G2 teacher pilot: visible-only generation, private local verification."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

from v19_paraphrase import messages, task_request, validate_variants
from v19_synthetic import canonical, save, solve, verify


def public_task(task):
    """Invented initial fixtures are executable input; oracle outputs stay local."""
    allowed = ("id", "app", "visible_input", "initial_state", "runtime_panel")
    return {k: copy.deepcopy(task[k]) for k in allowed}


def rewrite_request(task):
    row = task_request(task)
    quoted = re.findall(r'["“]([^"”]+)["”]', row["request"])
    row["locked_values"] = sorted(
        set(row["locked_values"]) | set(quoted), key=lambda v: (-len(v), v)
    )
    return row


def runtime_at(path, panel):
    """Separate package namespaces preserve each kit's app registry."""
    name = "v20_kit_" + panel
    path = Path(path).resolve()
    if name in sys.modules:
        module = sys.modules[name]
        if Path(module.__file__).resolve() != path / "__init__.py":
            raise ValueError("Runtime alias already points elsewhere")
        return module
    spec = importlib.util.spec_from_file_location(
        name, path / "__init__.py", submodule_search_locations=[str(path)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_trajectory(task, outcome, catalog, runtime):
    check = verify(task, outcome, catalog)
    replay = runtime.Session(task["id"], copy.deepcopy(task["initial_state"]), catalog)
    results = [replay.call(c["name"], c["arguments"]) for c in outcome["actual_calls"]]
    replay_ok = (
        replay.get_tool_calls() == outcome["actual_calls"]
        and replay.get_state_hash() == outcome["state_hash"]
        and results == [s["result"] for s in outcome["observations"]]
    )
    return {
        "accepted": check["accepted"] and replay_ok,
        "reasons": check["reasons"] + ([] if replay_ok else ["replay_mismatch"]),
    }


class VllmTeacher:
    def __init__(self, model, config):
        from vllm import LLM, SamplingParams

        self.params = SamplingParams(temperature=0, max_tokens=512, seed=20261111)
        self.model = LLM(
            model=str(model),
            dtype="float16",
            quantization=config["quantization"],
            tensor_parallel_size=2,
            max_model_len=config["max_model_len"],
            max_num_seqs=config["max_num_seqs"],
            gpu_memory_utilization=config["gpu_memory_utilization"],
            enforce_eager=True,
            trust_remote_code=False,
            disable_log_stats=True,
        )
        self.tokenizer = self.model.get_tokenizer()

    def complete(self, chat, tools=None):
        prompt = self.tokenizer.apply_chat_template(
            chat,
            tools=tools,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        reply = self.model.generate([prompt], self.params, use_tqdm=False)[0].outputs[0]
        if reply.finish_reason != "stop":
            raise ValueError("Truncated teacher completion")
        return reply.text


def run(bundle, model, output, trajectories_only=False):
    bundle, output = Path(bundle), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    tasks = json.loads((bundle / "tasks.json").read_text())
    if trajectories_only:
        rows = [None] * len(tasks)
    else:
        rows = json.loads((bundle / "rewrite-requests.json").read_text())
        if len(tasks) != len(rows) or [t["id"] for t in tasks] != [
            r["id"] for r in rows
        ]:
            raise ValueError("Fixed task/rewrite slots differ")
    for task in tasks:
        if set(task) != set(public_task(task)):
            raise ValueError("Oracle or unexpected field in teacher input")
    config = json.loads((bundle / "teacher.json").read_text())
    started = time.monotonic()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    backend = VllmTeacher(model, config)
    save(output / "loaded.json", {"load_seconds": time.monotonic() - started})
    with (output / "attempts.jsonl").open("x") as handle:
        for task, row in zip(tasks, rows, strict=True):
            panel = task["runtime_panel"]
            catalog = json.loads((bundle / panel / "catalog.json").read_text())
            runtime = runtime_at(bundle / panel / "zaic_tools", panel)
            env = runtime.Session(
                task["id"], copy.deepcopy(task["initial_state"]), catalog
            )
            outcome = solve(task, catalog, env, backend, policy="grounded")
            if trajectories_only:
                rewrite = {"response": None, "error": None, "skipped": True}
            else:
                try:
                    rewrite = {
                        "response": backend.complete(messages(row)),
                        "error": None,
                    }
                except (ValueError, RuntimeError) as error:
                    rewrite = {"response": None, "error": str(error)[:300]}
            handle.write(
                canonical({"id": task["id"], "trajectory": outcome, "rewrite": rewrite})
                + "\n"
            )
            handle.flush()
            os.fsync(handle.fileno())
            print(
                canonical({"id": task["id"], "complete": outcome["completed"]}),
                flush=True,
            )
    save(
        output / "report.json",
        {
            "attempted": len(tasks),
            "elapsed_seconds": time.monotonic() - started,
            "trajectories_only": trajectories_only,
            "verification": "pending local reference/replay"
            + ("" if trajectories_only else " and rewrite semantic audit"),
        },
    )


def collect(reference, attempts, bundle, output):
    reference, attempts, bundle, output = map(
        Path, (reference, attempts, bundle, output)
    )
    output.mkdir(parents=True, exist_ok=False)
    tasks = json.loads(reference.read_text())
    by_id = {t["id"]: t for t in tasks}
    records = [json.loads(line) for line in attempts.read_text().splitlines()]
    ids = [r["id"] for r in records]
    if len(ids) != len(set(ids)) or set(ids) - set(by_id):
        raise ValueError("Duplicate or unknown teacher slot")
    outcomes, rewrites = [], []
    for record in records:
        task = by_id[record["id"]]
        if record["trajectory"]["id"] != record["id"]:
            raise ValueError("Trajectory ID mismatch")
        panel = task["runtime_panel"]
        catalog = json.loads((bundle / panel / "catalog.json").read_text())
        runtime = runtime_at(bundle / panel / "zaic_tools", panel)
        check = verify_trajectory(task, record["trajectory"], catalog, runtime)
        outcomes.append({"id": task["id"], **check, "trajectory": record["trajectory"]})
        if record["rewrite"].get("skipped") is True:
            outcomes[-1]["rewrite_rejections"] = ["not_requested"]
            continue
        accepted, rejected = validate_variants(
            rewrite_request(task), record["rewrite"]["response"]
        )
        rewrites.extend(
            {"id": task["id"] + f"-rewrite-{i}", "parent": task["id"], "request": r}
            for i, r in enumerate(accepted)
        )
        outcomes[-1]["rewrite_rejections"] = rejected
    save(output / "trajectories.json", outcomes)
    save(output / "rewrites-quarantine.json", rewrites)
    selected = sorted(
        rewrites,
        key=lambda r: hashlib.sha256(("v20-g2-audit:" + r["id"]).encode()).hexdigest(),
    )[:20]
    save(
        output / "rewrite-audit.json",
        [
            {**r, "original": by_id[r["parent"]]["visible_input"]["request"]}
            for r in selected
        ],
    )
    report = {
        "fixed_slots": len(tasks),
        "attempted": len(records),
        "verified_trajectories": sum(o["accepted"] for o in outcomes),
        "locked_rewrites_quarantined": len(rewrites),
        "rewrite_manual_audit": "not requested; no rewrites generated"
        if records and all(r["rewrite"].get("skipped") is True for r in records)
        else "pending >=18/20; no rewrite training eligible",
        "missing": sorted(set(by_id) - set(ids)),
    }
    save(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("run")
    for key in ("bundle", "model", "output"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--trajectories-only", action="store_true")
    p = sub.add_parser("collect")
    for key in ("reference", "attempts", "bundle", "output"):
        p.add_argument("--" + key, required=True)
    args = vars(parser.parse_args())
    mode = args.pop("mode")
    result = run(**args) if mode == "run" else collect(**args)
    if result:
        print(canonical(result))


if __name__ == "__main__":
    main()
