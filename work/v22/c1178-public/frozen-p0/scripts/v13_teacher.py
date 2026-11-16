"""T-005 local teacher pilot: independent solvers, durable fixed attempt slots."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import time
from pathlib import Path

from build_trajectories import allowed_specs, replay

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp

MODEL = Path("models/v13-teacher-qwen3-14b-4bit")
READINESS = Path("outputs/v13-eng/t005-readiness-01")
RECIPE = {
    "temperature": 0.6,
    "top_p": 0.95,
    "top_k": 20,
    "builder_tokens": 1024,
    "solver_tokens": 512,
    "context_limit": 16384,
    "max_calls": 10,
    "max_turns": 16,
    "thinking": False,
}
BUILDER_SYSTEM = """Create exactly two distinct natural Vietnamese requests for the same
initial training environment. The supplied original trajectory is verified training
reference material, not a target to paraphrase. Ground requests in the installed
tools, context/history and observed records. For action sources prefer alternate
record selection or a useful new combination of supported actions. For ask sources
at least one variant must genuinely lack required information. For no-call sources
at least one variant must remain non-actionable. Do not invent unseen entities,
IDs, prices or capabilities. Observations contain only successful original reads
before the first non-read action. Each request must stand on its own with the supplied context/history.
Return only a JSON array of exactly two objects, each with string fields request
and rationale. The rationale explains supporting observations and semantic novelty;
it will be hidden from both independent solvers. Do not output target tool calls."""
SOLVER_SYSTEM = """You are a Vietnamese assistant acting in the supplied environment.
Use only the provided tools and real observations. Values and identifiers must
come from the request, supplied history or observed tool results; never invent
unseen records or guess missing required information. Read current records when
needed. If required information is absent, call sys.ask_missing_info. If the user
does not request an available action, respond without calling tools. Use the
official JSON tool-call format supplied by the chat template, then inspect the
real results before taking dependent actions. When finished, give a brief final
response. Do not emit reasoning or XML function/parameter syntax."""


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def seed_for(source, variant, role):
    text = f"T-005:{source}:{variant}:{role}"
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big")


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def solver_messages(item, request):
    if not isinstance(request, str) or not request.strip():
        raise ValueError("Missing generated request")
    visible = {
        "context": copy.deepcopy(item["context"]),
        "history": copy.deepcopy(item["history"]),
        "request": request,
    }
    return [
        {"role": "system", "content": SOLVER_SYSTEM},
        {"role": "user", "content": canonical(visible)},
    ]


def parse_calls(text):
    matches = list(re.finditer(r"<tool_call>\s*(.*?)\s*</tool_call>", text, re.DOTALL))
    if not matches:
        if text.lstrip().startswith(("{", "[", "```")):
            raise ValueError("Unwrapped structured completion")
        if any(
            tag in text
            for tag in ("<tool_call", "</tool_call", "<function=", "<parameter=")
        ):
            raise ValueError("Malformed or non-JSON tool protocol")
        if not text.strip():
            raise ValueError("Absent completion")
        return []
    remainder = re.sub(
        r"<tool_call>\s*.*?\s*</tool_call>", "", text, flags=re.DOTALL
    ).strip()
    if remainder:
        raise ValueError("Mixed tool calls and unsupported prose")
    calls = []
    for match in matches:
        call = json.loads(match.group(1))
        if (
            not isinstance(call, dict)
            or set(call) != {"name", "arguments"}
            or not isinstance(call["name"], str)
            or not isinstance(call["arguments"], dict)
        ):
            raise ValueError("Invalid JSON tool-call shape")
        canonical(call)
        calls.append(call)
    return calls


def parse_tasks(text):
    tasks = json.loads(text)
    if not isinstance(tasks, list) or len(tasks) != 2:
        raise ValueError("Builder must return exactly two slots")
    for task in tasks:
        if (
            not isinstance(task, dict)
            or set(task) != {"request", "rationale"}
            or any(not isinstance(v, str) or not v.strip() for v in task.values())
        ):
            raise ValueError("Invalid builder task shape")
    if tasks[0]["request"].strip() == tasks[1]["request"].strip():
        raise ValueError("Duplicate generated requests")
    return tasks


def initial_read_observations(steps, catalog):
    result = []
    for step in steps:
        if catalog.get(step["action"]["name"], {}).get("kind") != "read":
            break
        if step["result"].get("ok") is not False:
            result.append(copy.deepcopy(step))
    return result


class TeacherBackend:
    def __init__(self):
        from mlx_lm.sample_utils import make_sampler

        from lifemate.backends import MLXBackend

        self.backend = MLXBackend(
            str(MODEL), context_limit=16384, use_prefix_cache=False
        )
        self.backend.sampler = make_sampler(
            temp=RECIPE["temperature"], top_p=RECIPE["top_p"], top_k=RECIPE["top_k"]
        )

    def reset(self, seed):
        import mlx.core as mx

        self.backend.start_sample()
        mx.random.seed(seed)

    def complete(self, messages, tools, max_tokens):
        text = self.backend.complete(
            messages, tools=tools, max_tokens=max_tokens, deadline=float("inf")
        )
        if self.backend.last_finish_reason != "stop":
            raise ValueError("Truncated generation")
        return text

    def memory(self):
        return self.backend.memory_stats()


def solve(item, request, catalog, backend, env, seed):
    messages = solver_messages(item, request)
    specs = allowed_specs(item, catalog)
    tools = [{"type": "function", "function": spec} for spec in specs]
    allowed = {spec["name"] for spec in specs}
    backend.reset(seed)
    observations, generations = [], []
    started = time.monotonic()
    failure, final = None, None
    try:
        for turn in range(RECIPE["max_turns"]):
            text = backend.complete(messages, tools, RECIPE["solver_tokens"])
            generations.append(text)
            calls = parse_calls(text)
            if not calls:
                final = text
                break
            if len(env.get_tool_calls()) + len(calls) > RECIPE["max_calls"]:
                raise ValueError("Actual call budget exhausted")
            proposals = [
                {"id": f"call_{turn}_{i}", "type": "function", "function": call}
                for i, call in enumerate(calls)
            ]
            messages.append(
                {"role": "assistant", "content": "", "tool_calls": proposals}
            )
            for proposal in proposals:
                call = proposal["function"]
                if call["name"] not in allowed:
                    raise ValueError("Tool is not installed")
                validation = env.validate(call["name"], call["arguments"])
                if not validation["ok"]:
                    raise ValueError("Tool schema rejected")
                result = env.call(call["name"], call["arguments"])
                observations.append(
                    {"action": copy.deepcopy(call), "result": copy.deepcopy(result)}
                )
                if result.get("ok") is False:
                    raise ValueError("Tool execution rejected")
                messages.append(
                    {
                        "role": "tool",
                        "name": call["name"],
                        "tool_call_id": proposal["id"],
                        "content": canonical(result),
                    }
                )
        else:
            raise ValueError("Generation-turn budget exhausted")
    except (ValueError, TypeError, KeyError, RuntimeError) as error:
        failure = {"type": type(error).__name__, "message": str(error)[:300]}
    return {
        "ok": failure is None and final is not None,
        "failure": failure,
        "seed": seed,
        "actual_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash(),
        "observations": observations,
        "generations": generations,
        "final": final,
        "elapsed_seconds": time.monotonic() - started,
    }


def verify_solutions(a, b, env_factory):
    """Each replay is a separate, explicitly labelled training-only attempt."""
    reasons, replays = [], []
    for name, solution in (("A", a), ("B", b)):
        if not solution["ok"]:
            reasons.append("solver_" + name + "_failed")
            continue
        env = env_factory()
        results = [
            env.call(c["name"], c["arguments"]) for c in solution["actual_calls"]
        ]
        valid = (
            env.get_tool_calls() == solution["actual_calls"]
            and env.get_state_hash() == solution["state_hash"]
            and results == [o["result"] for o in solution["observations"]]
            and all(r.get("ok") is not False for r in results)
        )
        replays.append(
            {
                "role": "train-only-replay-" + name,
                "valid": valid,
                "actual_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            }
        )
        if not valid:
            reasons.append("replay_" + name + "_mismatch")
    if (
        canonical(a["actual_calls"]) != canonical(b["actual_calls"])
        or a["state_hash"] != b["state_hash"]
    ):
        reasons.append("independent_solvers_disagree")
    return {
        "self_consistency_pass": not reasons,
        "reasons": reasons,
        "replays": replays,
        "correctness": "pending independent ARCH audit; agreement is not correctness",
    }


def prepare(root, output):
    if output.exists() or output.is_absolute():
        raise ValueError("Use a new relative pilot directory")
    selection = json.loads((READINESS / "selection.json").read_text())
    ids = [r["source_id"] for r in selection["selection"]]
    if len(ids) != 50 or len(set(ids)) != 50 or selection["attempts_total"] != 100:
        raise ValueError("Fixed source/attempt definition differs")
    for path, value in selection["source_sha256"].items():
        if digest(path) != value:
            raise ValueError("Selection provenance changed")
    original = json.loads(Path("outputs/splits.json").read_text())
    heldout = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )["ids"]
    loss = json.loads(
        Path("outputs/p4-training-partition-01/manifest.json").read_text()
    )["partitions"]["train-heldout"]
    eligible = set(original["partitions"]["train"]) - set(heldout) - set(loss)
    if len(eligible) != 911 or not set(ids) <= eligible:
        raise ValueError("Teacher source leaks into a heldout or non-train partition")
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Dataset changed")
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    rows = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    inputs = []
    for entry in selection["selection"]:
        row = rows[entry["source_id"]]
        trajectory = replay(
            row, catalog, lambda sid: runtime.ToolEnv("train", sid, root=root)
        )
        inputs.append(
            {
                "id": row["id"],
                "stratum": entry["stratum"],
                "item": make_input(row, "train"),
                "builder_only_original_trajectory": trajectory["steps"],
            }
        )
    output.mkdir(parents=True)
    inputs_path = output / "inputs.jsonl"
    inputs_path.write_text("".join(canonical(x) + "\n" for x in inputs))
    atomic_json(
        output / "recipe.json",
        {
            "config": RECIPE,
            "builder_system": BUILDER_SYSTEM,
            "solver_system": SOLVER_SYSTEM,
        },
    )
    paths = sorted(Path("src/lifemate").glob("*.py")) + sorted(
        Path("scripts").glob("*.py")
    )
    for source in paths:
        target = output / "code" / source
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    pins = [
        READINESS / "selection.json",
        READINESS / "provenance.json",
        Path("outputs/handoff/v13/T-005-EXECUTION.md"),
        inputs_path,
        output / "recipe.json",
    ]
    pins += [p for p in MODEL.iterdir() if p.is_file() and p.suffix != ".safetensors"]
    atomic_json(
        output / "plan.json",
        {
            "ticket": "T-005",
            "created_at": timestamp(),
            "sources": 50,
            "slots": 100,
            "inputs_sha256": {str(p): digest(p) for p in pins},
            "dataset_sha256": original["dataset_sha256"],
            "catalog_sha256": digest(root / "train/train_tools_catalog.json"),
            "source_sha256": {str(output / "code" / p): digest(p) for p in paths},
            "teacher": json.loads((READINESS / "provenance.json").read_text()),
            "config": RECIPE,
        },
    )


def run(root, output):
    plan = json.loads((output / "plan.json").read_text())
    ticket = json.loads(Path("outputs/handoff/v13/tickets/T-005.json").read_text())
    if ticket["stage"] not in {"approved", "running"} or ticket["decided_by"] != "ARCH":
        raise ValueError("ARCH approval required")
    for p, expected in {**plan["inputs_sha256"], **plan["source_sha256"]}.items():
        if digest(p) != expected:
            raise ValueError("Frozen execution provenance changed")
    if (
        digest(root / "train/train.jsonl") != plan["dataset_sha256"]
        or digest(root / "train/train_tools_catalog.json") != plan["catalog_sha256"]
    ):
        raise ValueError("Source data/catalog changed")
    for shard in plan["teacher"]["derivative_weight_shards"]:
        if digest(MODEL / shard["path"]) != shard["sha256"]:
            raise ValueError("Teacher weights changed")
    cpu = json.loads((output / "cpu2.json").read_text())
    if (
        plan["config"] != RECIPE
        or cpu.get("passed") is not True
        or cpu.get("plan_sha256") != digest(output / "plan.json")
    ):
        raise ValueError("Frozen recipe or CPU2 prerequisite missing")
    if (output / "journal.jsonl").exists():
        raise ValueError("Never silently rerun pilot attempts")
    if shutil.disk_usage(".").free < 60 * 2**30:
        raise RuntimeError("Disk floor reached")
    lock = Path("outputs/handoff/mac-model.lockdir")
    lock.mkdir()
    owner = {
        "session": "ENG",
        "job": "T-005",
        "pid": os.getpid(),
        "started_at": timestamp(),
    }
    atomic_json(lock / "owner.json", owner)
    state = {
        **owner,
        "status": "starting",
        "completed_slots": 0,
        "plan_sha256": digest(output / "plan.json"),
    }
    try:
        atomic_json(output / "run.json", state)
        backend = TeacherBackend()
        backend.reset(seed_for("synthetic-warmup", 0, "warmup"))
        backend.complete([{"role": "user", "content": "Reply OK."}], None, 16)
        state.update(status="running", memory_after_load=backend.memory())
        atomic_json(output / "run.json", state)
        runtime, catalog = (
            load_runtime(root, "train"),
            tools_from_catalog(root, "train"),
        )
        for row in read_jsonl(output / "inputs.jsonl"):
            if shutil.disk_usage(".").free < 60 * 2**30:
                raise RuntimeError("Disk floor reached")
            ident, item = row["id"], row["item"]
            builder = {"source_id": ident, "seed": seed_for(ident, 0, "builder")}
            try:
                backend.reset(builder["seed"])
                content = {
                    "stratum": row["stratum"],
                    "original_input": item,
                    "installed_tools": allowed_specs(item, catalog),
                    "initial_read_observations": initial_read_observations(
                        row["builder_only_original_trajectory"], catalog
                    ),
                }
                builder["raw"] = backend.complete(
                    [
                        {"role": "system", "content": BUILDER_SYSTEM},
                        {"role": "user", "content": canonical(content)},
                    ],
                    None,
                    RECIPE["builder_tokens"],
                )
                builder["tasks"] = parse_tasks(builder["raw"])
            except (ValueError, TypeError, KeyError, RuntimeError) as error:
                builder["failure"] = {
                    "type": type(error).__name__,
                    "message": str(error)[:300],
                }
            atomic_json(output / "builders" / (ident + ".json"), builder)
            for variant in range(2):
                record = {
                    "id": f"{ident}:{variant}",
                    "source_id": ident,
                    "variant": variant,
                    "stratum": row["stratum"],
                    "started_at": timestamp(),
                }
                if "tasks" not in builder:
                    record.update(
                        self_consistency_pass=False,
                        reasons=["builder_failed"],
                        builder_failure=builder["failure"],
                    )
                else:
                    request = builder["tasks"][variant]["request"]
                    record["request"] = request
                    env_factory = lambda sid=ident: runtime.ToolEnv(
                        "train", sid, root=root
                    )
                    a = solve(
                        item,
                        request,
                        catalog,
                        backend,
                        env_factory(),
                        seed_for(ident, variant, "A"),
                    )
                    b = solve(
                        item,
                        request,
                        catalog,
                        backend,
                        env_factory(),
                        seed_for(ident, variant, "B"),
                    )
                    record.update(
                        solver_a=a, solver_b=b, **verify_solutions(a, b, env_factory)
                    )
                record.update(finished_at=timestamp(), memory=backend.memory())
                with (output / "journal.jsonl").open("a") as handle:
                    handle.write(canonical(record) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                state["completed_slots"] += 1
                atomic_json(output / "run.json", state)
        if state["completed_slots"] != 100:
            raise ValueError("Fixed pilot denominator differs")
        state.update(
            status="complete", finished_at=timestamp(), memory=backend.memory()
        )
        atomic_json(output / "run.json", state)
    except BaseException as error:
        state.update(
            status="failed", error_type=type(error).__name__, finished_at=timestamp()
        )
        atomic_json(output / "run.json", state)
        raise
    finally:
        actual = json.loads((lock / "owner.json").read_text())
        if actual != owner:
            raise RuntimeError("Mac lock ownership changed")
        atomic_json(
            Path("outputs/handoff/mac-model.json"),
            {**owner, "status": "released", "finished_at": timestamp()},
        )
        (lock / "owner.json").unlink()
        lock.rmdir()


def cpu2(root, output):
    """Two canned solvers exercise real ToolEnv; no model or quality claim."""
    if (output / "cpu2.json").exists():
        raise ValueError("Preserve the prior CPU2 receipt")
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    results = []
    for row in read_jsonl(output / "inputs.jsonl")[:2]:

        class CannedBackend:
            def __init__(self, steps):
                self.steps = steps

            def reset(self, seed):
                self.position = 0

            def complete(self, messages, tools, max_tokens):
                if self.position == len(self.steps):
                    return "Đã hoàn tất."
                action = self.steps[self.position]["action"]
                self.position += 1
                return "<tool_call>" + canonical(action) + "</tool_call>"

        ident, backend = (
            row["id"],
            CannedBackend(row["builder_only_original_trajectory"]),
        )
        env_factory = lambda sid=ident: runtime.ToolEnv("train", sid, root=root)
        a = solve(
            row["item"], row["item"]["request"], catalog, backend, env_factory(), 1
        )
        b = solve(
            row["item"], row["item"]["request"], catalog, backend, env_factory(), 2
        )
        result = verify_solutions(a, b, env_factory)
        if not result["self_consistency_pass"]:
            raise ValueError("CPU2 canned execution failed")
        results.append({"id": ident, "passed": True, "calls": len(a["actual_calls"])})
    atomic_json(
        output / "cpu2.json",
        {
            "passed": len(results) == 2,
            "mode": "CPU no model; canned original actions; contract only",
            "results": results,
            "plan_sha256": digest(output / "plan.json"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "cpu2", "run"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    if args.action == "prepare":
        prepare(args.root, args.output)
    elif args.action == "cpu2":
        cpu2(args.root, args.output)
    else:
        run(args.root, args.output)
