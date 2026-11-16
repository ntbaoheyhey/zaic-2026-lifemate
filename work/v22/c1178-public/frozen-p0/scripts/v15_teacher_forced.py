"""Measure greedy next actions from exact real-runner prefixes; no ToolEnv replay."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import time
from collections import defaultdict
from pathlib import Path

from lifemate.data import tools_from_catalog
from lifemate.native_agent import parse_native_plan
from lifemate.run_io import atomic_json, timestamp


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def measure(root, captures, model_path, output, arms):
    if output.exists():
        raise ValueError("Preserve every previous diagnostic")
    if shutil.disk_usage(".").free < 60 * 1024**3:
        raise RuntimeError("Mac disk floor60")
    records = [json.loads(line) for line in captures.read_text().splitlines()]
    records = [row for row in records if row["arm"] in arms]
    if not records or any(
        row["byte_first_difference"] is not None
        or row["token_first_difference"] is not None
        for row in records
    ):
        raise ValueError("Require byte/token-verified real inference prefixes")
    report = json.loads((captures.parent / "report.json").read_text())
    if report["steps_sha256"] != digest(captures):
        raise ValueError("Capture journal changed")
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    converted = json.loads((model_path / "run.json").read_text())
    if converted["source_run_sha256"] != best["llm"]["export_run_sha256"]:
        raise ValueError("Mac model is not the selected checkpoint conversion")
    lock = Path("outputs/handoff/mac-model.lockdir")
    lock.mkdir()
    try:
        atomic_json(
            lock / "owner.json",
            {
                "owner": "v15",
                "pid": os.getpid(),
                "job": "A2",
                "output": str(output),
                "started_at": timestamp(),
            },
        )
        output.mkdir(parents=True)
        atomic_json(
            output / "plan.json",
            {
                "id": "A2",
                "created_at": timestamp(),
                "arms": arms,
                "steps": len(records),
                "capture_sha256": digest(captures),
                "model_conversion_sha256": digest(model_path / "run.json"),
                "model": str(model_path),
                "precision": "MLX 4bit selected checkpoint; diagnostic only",
                "max_tokens": 256,
                "context_limit": 16384,
                "step_deadline_seconds": 30,
                "source_sha256": digest(Path(__file__)),
            },
        )
        import mlx.core as mx
        from mlx_lm import load, stream_generate
        from mlx_lm.sample_utils import make_sampler

        model, tokenizer = load(str(model_path))
        mx.random.seed(2026)
        sampler = make_sampler(temp=0)
        catalog = tools_from_catalog(root, "train")
        eos = set(tokenizer.eos_token_ids)
        results = []
        with (output / "steps.jsonl").open("x") as handle:
            for index, record in enumerate(records):
                prompt = record["inference_token_ids"]
                if (
                    tokenizer.encode(
                        record["inference_prompt"], add_special_tokens=False
                    )
                    != prompt
                ):
                    raise ValueError(
                        "Loaded model tokenizer differs from captured inference IDs"
                    )
                if len(prompt) + 256 > 16384:
                    raise ValueError("Inference context exceeded")
                target = record["target_ids"][: record["target_eos_index"] + 1]
                expected, _ = parse_native_plan(
                    tokenizer.decode([t for t in target if t not in eos]), catalog
                )
                generated, text = [], []
                started = time.monotonic()
                timed_out = False
                finish_reason = None

                def progress(processed, total, started=started):
                    if time.monotonic() - started >= 30:
                        raise TimeoutError("Teacher-forced prefill deadline")

                try:
                    for response in stream_generate(
                        model,
                        tokenizer,
                        prompt=prompt,
                        sampler=sampler,
                        max_tokens=256,
                        prompt_progress_callback=progress,
                    ):
                        generated.append(int(response.token))
                        text.append(response.text)
                        finish_reason = response.finish_reason
                        if time.monotonic() - started >= 30:
                            timed_out = True
                            break
                except TimeoutError:
                    timed_out = True
                elapsed = time.monotonic() - started
                reply = "".join(text)
                parser_error = None
                try:
                    proposed, _ = parse_native_plan(reply, catalog)
                except (ValueError, TypeError) as exc:
                    proposed = None
                    parser_error = type(exc).__name__
                row = {
                    "source_id": record["source_id"],
                    "step": record["step"],
                    "arm": record["arm"],
                    "terminal": record["terminal"],
                    "historical_pair_matches": record["historical_pair_matches"],
                    "prompt_tokens": len(prompt),
                    "target_tokens": target,
                    "generated_tokens": generated,
                    "first_token_correct": bool(
                        generated and generated[0] == target[0]
                    ),
                    "exact_tokens": generated == target and not timed_out,
                    "exact_call": proposed == expected
                    and not timed_out
                    and finish_reason == "stop",
                    "tool_names_correct": proposed is not None
                    and [p["name"] for p in proposed] == [p["name"] for p in expected]
                    and not timed_out,
                    "expected_calls": expected,
                    "proposed_calls": proposed,
                    "reply": reply,
                    "parser_error": parser_error,
                    "timed_out": timed_out,
                    "finish_reason": finish_reason,
                    "elapsed_seconds": elapsed,
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                results.append(row)
                mx.clear_cache()
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in [
                                "source_id",
                                "step",
                                "arm",
                                "first_token_correct",
                                "exact_call",
                                "timed_out",
                                "elapsed_seconds",
                            ]
                        }
                    ),
                    flush=True,
                )
        groups = defaultdict(list)
        for row in results:
            groups[row["arm"]].append(row)
            groups[row["arm"] + (":step0" if row["step"] == 0 else ":later")].append(
                row
            )
            groups[row["arm"] + (":terminal" if row["terminal"] else ":tool")].append(
                row
            )
        summary = {}
        for name, group in groups.items():
            summary[name] = {
                "steps": len(group),
                **{
                    metric: sum(row[metric] for row in group) / len(group)
                    for metric in [
                        "first_token_correct",
                        "exact_tokens",
                        "exact_call",
                        "tool_names_correct",
                        "timed_out",
                    ]
                },
            }
        atomic_json(
            output / "report.json",
            {
                "id": "A2",
                "created_at": timestamp(),
                "summary": summary,
                "steps_sha256": digest(output / "steps.jsonl"),
                "precision_caveat": "MLX4bit diagnostic; not an FP16/T4 or A30 measurement",
            },
        )
        print(json.dumps(summary), flush=True)
    finally:
        owner = lock / "owner.json"
        if owner.exists() and json.loads(owner.read_text()).get("pid") == os.getpid():
            owner.unlink()
            lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["root", "captures", "model", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--arm", action="append", choices=["none", "e5", "mmr"], required=True
    )
    args = parser.parse_args()
    measure(args.root, args.captures, args.model, args.output, args.arm)
