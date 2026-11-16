"""Score local-only gold prefixes, one greedy call per independent gold step."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import time
from collections import defaultdict
from pathlib import Path

from v18_gate_funnel import calibrate_eos

from lifemate.data import read_jsonl
from lifemate.native_agent import parse_native_plan
from lifemate.run_io import atomic_json, timestamp


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def first_token_probabilities(logprobs, eos, call_token):
    """Renormalize in FP32; the generator may return rounded FP16 logprobs."""
    import mlx.core as mx

    probabilities = mx.softmax(logprobs.astype(mx.float32))
    return (
        float(mx.sum(probabilities[mx.array(sorted(set(eos)))]).item()),
        float(probabilities[call_token].item()),
    )


def assess(row, reply, *, complete, timed_out):
    expected = row["expected_calls"]
    names = re.findall(r"<function=([^>\s]+)>", reply)
    error = None
    try:
        calls, _ = parse_native_plan(reply, row["catalog"])
    except (ValueError, TypeError) as exc:
        calls, error = None, type(exc).__name__
    valid = complete and not timed_out
    return {
        "tool_correct": names == [c["name"] for c in expected] and valid,
        "exact_call": calls == expected and valid,
        "parser_error": error,
    }


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["panel"]].append(row)
    summary = {}
    for panel, group in groups.items():
        calls = [r for r in group if not r["terminal"]]
        summary[panel] = {
            "steps": len(group),
            "call_steps": len(calls),
            "timeouts": sum(r["timed_out"] for r in group),
        }
        if panel != "CAL" and calls:
            summary[panel].update(
                tool_accuracy=100 * sum(r["tool_correct"] for r in calls) / len(calls),
                exact_call_accuracy=100
                * sum(r["exact_call"] for r in calls)
                / len(calls),
            )
    return summary


def ordered_records(records, first_decisions=False):
    if first_decisions:
        records = [r for r in records if r["step"] == 0 and r["panel"] != "RN"]
        if len(records) != 402 or len({r["source_id"] for r in records}) != 402:
            raise ValueError("Incomplete first-decision panel")
    else:
        records = [r for r in records if r["panel"] != "CAL"]
    return sorted(
        records,
        key=lambda r: (r["step"] != 0, r["panel"] == "RN", r["source_id"], r["step"]),
    )


def select_chunk(records, index, count):
    if not 1 <= count <= len(records) or not 0 <= index < count:
        raise ValueError("Invalid fixed S1 chunk")
    return records[index::count]


def combine(prepared, directories, output):
    """Combine all disjoint local chunks without accepting missing/duplicate rows."""
    if output.exists():
        raise ValueError("Preserve the previous S1 aggregate")
    prepared_report = json.loads((prepared / "report.json").read_text())
    if digest(prepared / "pairs.jsonl") != prepared_report["pairs_sha256"]:
        raise ValueError("S1 input provenance changed")
    expected = ordered_records(read_jsonl(prepared / "pairs.jsonl"))
    records, plans, seen_chunks = {}, [], set()
    for folder in directories:
        plan = json.loads((folder / "plan.json").read_text())
        report = json.loads((folder / "report.json").read_text())
        if (
            report["scope"] != "full-chunk"
            or plan["prepared_report_sha256"] != digest(prepared / "report.json")
            or report["plan_sha256"] != digest(folder / "plan.json")
            or report["steps_sha256"] != digest(folder / "steps.jsonl")
        ):
            raise ValueError("Incomplete or mismatched S1 chunk provenance")
        if plans and any(
            plan[k] != plans[0][k]
            for k in (
                "model_export_sha256",
                "source_sha256",
                "precision",
                "chunk_count",
                "context_limit",
                "step_seconds",
                "max_tokens",
            )
        ):
            raise ValueError("S1 chunks changed model, scorer or runtime")
        if plans and plan.get("weight_receipt") != plans[0].get("weight_receipt"):
            raise ValueError("S1 chunks changed candidate weight provenance")
        chunk = plan["chunk_index"]
        if chunk in seen_chunks:
            raise ValueError("Duplicate S1 chunk")
        seen_chunks.add(chunk)
        rows = read_jsonl(folder / "steps.jsonl")
        wanted = select_chunk(expected, chunk, plan["chunk_count"])
        if [r["id"] for r in rows] != [r["id"] for r in wanted]:
            raise ValueError("Missing, repeated or reordered S1 chunk decisions")
        for row, original in zip(rows, wanted, strict=True):
            if any(
                row[k] != original[k]
                for k in (
                    "source_id",
                    "source_panel",
                    "panel",
                    "step",
                    "terminal",
                    "gold_empty",
                )
            ):
                raise ValueError("S1 decision metadata changed")
            records[row["id"]] = row
        plans.append(plan)
    if not plans or seen_chunks != set(range(plans[0]["chunk_count"])):
        raise ValueError("All fixed S1 chunks are required")
    if set(records) != {r["id"] for r in expected}:
        raise ValueError("S1 aggregate does not cover both complete panels")
    result = {
        "created_at": timestamp(),
        "scope": "full",
        "local_only": True,
        "upload_allowed": False,
        "model_export_sha256": plans[0]["model_export_sha256"],
        "weight_receipt": plans[0].get("weight_receipt"),
        "prepared_report_sha256": digest(prepared / "report.json"),
        "summary": summarize(list(records.values())),
        "chunks": [
            {"path": str(p), "report_sha256": digest(p / "report.json")}
            for p in directories
        ],
    }
    atomic_json(output, result)
    return result


def measure(
    prepared,
    model_path,
    output,
    limit=None,
    first_decisions=False,
    chunk_index=0,
    chunk_count=1,
    weight_plan=None,
):
    """The caller must hold the shared Mac model lock for this worker PID."""
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.generate import generate_step

    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if os.getpid() not in {owner.get("pid"), owner.get("worker_pid")}:
        raise ValueError("S1 worker does not own the Mac model lock")
    report = json.loads((prepared / "report.json").read_text())
    plan = json.loads((prepared / "plan.json").read_text())
    if (
        not report["local_only"]
        or report["upload_allowed"]
        or digest(prepared / "pairs.jsonl") != report["pairs_sha256"]
    ):
        raise ValueError("S1 input provenance changed")
    if digest(prepared / "plan.json") != report["plan_sha256"]:
        raise ValueError("S1 plan changed")
    if output.exists():
        raise ValueError("Use a fresh S1 output directory")
    if first_decisions and (chunk_index != 0 or chunk_count != 1):
        raise ValueError("EOS calibration must remain one complete panel")
    records = ordered_records(
        read_jsonl(prepared / "pairs.jsonl"),
        first_decisions,
    )
    records = select_chunk(records, chunk_index, chunk_count)
    if limit:
        records = records[:limit]
    scope = (
        "smoke"
        if limit
        else "first-decisions"
        if first_decisions
        else "full-chunk"
        if chunk_count > 1
        else "full"
    )
    exported = json.loads((model_path / "run.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if digest(model_path / "run.json") != best["llm"]["export_run_sha256"]:
        raise ValueError("This baseline must use the selected main200 export")
    for name, sha in exported["files_sha256"].items():
        if digest(model_path / name) != sha:
            raise ValueError("Selected model file hash changed: " + name)
    model, tokenizer = load(str(model_path))
    weight_receipt = None
    if weight_plan is not None:
        from v18_s1_weights import apply_weights

        weight_receipt = apply_weights(model, model_path, weight_plan)
    output.mkdir(parents=True)
    atomic_json(
        output / "plan.json",
        {
            "created_at": timestamp(),
            "local_only": True,
            "upload_allowed": False,
            "model_export_sha256": digest(model_path / "run.json"),
            "weight_receipt": weight_receipt,
            "prepared_report_sha256": digest(prepared / "report.json"),
            "precision": "MLX FP16, unquantized main200 tensors",
            "probability_normalization": "FP32 softmax over generator logprobs",
            "source_sha256": digest(__file__),
            "context_limit": 16384,
            "step_seconds": 30,
            "max_tokens": 256,
            "toolenv_calls": 0,
            "scope": scope,
            "chunk_index": chunk_index,
            "chunk_count": chunk_count,
            "expected_rows": len(records),
            "limitations": "Apple MLX backend; E1 still requires the CUDA S2 and S3 gates",
        },
    )
    from mlx.utils import tree_flatten

    dtypes = {str(v.dtype) for _, v in tree_flatten(model.parameters())}
    if str(mx.float16) not in dtypes or any("uint" in d for d in dtypes):
        raise ValueError("Require unquantized FP16 model")
    eos = set(plan["eos_ids"])
    call_tokens = tokenizer.encode("<tool_call>", add_special_tokens=False)
    if len(call_tokens) != 1:
        raise ValueError("E1 requires a single native tool-call start token")
    mx.random.seed(2026)
    results = []
    with (output / "steps.jsonl").open("x") as handle:
        for record in records:
            ids = tokenizer.encode(record["prompt"], add_special_tokens=False)
            if len(ids) != record["prompt_tokens"] or len(ids) + 256 > 16384:
                raise ValueError("Tokenizer or context contract drift")
            tokens, p_eos, p_call = [], None, None
            started = time.monotonic()
            complete = timed_out = False

            def deadline(*_, started=started):
                if time.monotonic() - started >= 30:
                    raise TimeoutError("S1 step deadline")

            stream = generate_step(
                mx.array(ids),
                model,
                max_tokens=1 if first_decisions or record["panel"] == "CAL" else 256,
                prefill_step_size=2048,
                prompt_progress_callback=deadline,
            )
            try:
                for token, logprobs in stream:
                    deadline()
                    if not tokens:
                        p_eos, p_call = first_token_probabilities(
                            logprobs, eos, call_tokens[0]
                        )
                        if not all(
                            math.isfinite(p) and 0 <= p <= 1.00001
                            for p in (p_eos, p_call)
                        ):
                            raise ValueError("Nonfinite first-token probabilities")
                        p_eos, p_call = min(1.0, p_eos), min(1.0, p_call)
                    tokens.append(int(token))
                    if (
                        first_decisions
                        or record["panel"] == "CAL"
                        or token in eos
                        or "</tool_call>" in tokenizer.decode(tokens)
                    ):
                        complete = True
                        break
            except TimeoutError:
                timed_out = True
            finally:
                stream.close()
            reply = tokenizer.decode([t for t in tokens if t not in eos])
            row = {
                k: record[k]
                for k in (
                    "id",
                    "source_id",
                    "source_panel",
                    "panel",
                    "step",
                    "terminal",
                    "gold_empty",
                )
            }
            row.update(
                p_eos=p_eos,
                p_call=p_call,
                first_token=tokens[0] if tokens else None,
                first_is_eos=bool(tokens and tokens[0] in eos),
                generated_tokens=tokens,
                reply=reply,
                complete=complete,
                timed_out=timed_out,
                elapsed_seconds=time.monotonic() - started,
                **assess(record, reply, complete=complete, timed_out=timed_out),
            )
            if first_decisions:
                row.update(tool_correct=None, exact_call=None)
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            results.append(row)
            mx.clear_cache()
            print(
                json.dumps(
                    {
                        "steps": len(results),
                        "total": len(records),
                        "panel": row["panel"],
                        "seconds": round(row["elapsed_seconds"], 2),
                        "timed_out": timed_out,
                    }
                ),
                flush=True,
            )
            first = [r for r in results if r["step"] == 0 and r["panel"] != "RN"]
            if len(first) == 402 and not (output / "calibration.json").exists():
                if any(r["timed_out"] or r["p_eos"] is None for r in first):
                    atomic_json(
                        output / "calibration.json",
                        {"status": "blocked-incomplete-first-decisions"},
                    )
                else:
                    atomic_json(
                        output / "calibration.json",
                        {
                            "status": "local-calibration-candidate-needs-S2-S3",
                            **calibrate_eos(first),
                        },
                    )
    atomic_json(
        output / "report.json",
        {
            "created_at": timestamp(),
            "summary": {
                "first_decisions": len(results),
                "timeouts": sum(r["timed_out"] for r in results),
            }
            if first_decisions
            else summarize(results),
            "steps_sha256": digest(output / "steps.jsonl"),
            "plan_sha256": digest(output / "plan.json"),
            "scope": scope,
            "local_only": True,
            "peak_memory_bytes": mx.get_peak_memory(),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--first-decisions", action="store_true")
    parser.add_argument("--chunk-index", type=int, default=0)
    parser.add_argument("--chunk-count", type=int, default=1)
    parser.add_argument("--weight-plan", type=Path)
    parser.add_argument("--combine", type=Path, nargs="+")
    args = parser.parse_args()
    if args.combine:
        combine(args.prepared, args.combine, args.output)
    elif args.model:
        measure(
            args.prepared,
            args.model,
            args.output,
            args.limit,
            args.first_decisions,
            args.chunk_index,
            args.chunk_count,
            args.weight_plan,
        )
    else:
        parser.error("Measurement requires --model")
