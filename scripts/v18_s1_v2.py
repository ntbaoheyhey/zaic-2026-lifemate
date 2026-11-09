"""Score complete gold trajectories in one causal forward pass, without generation."""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

from v18_s1_score import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def prepare_records(pairs, tokenizer, context_limit=16384):
    """Reuse every exact S1 prefix inside the final, untruncated transcript."""
    groups = defaultdict(list)
    seen = set()
    for row in pairs:
        if row["panel"] not in ("ORIG", "RN"):
            continue
        if row["id"] in seen:
            raise ValueError("Duplicate S1 decision")
        seen.add(row["id"])
        groups[row["source_id"], row["panel"]].append(row)
    records = []
    for (source, panel), rows in sorted(groups.items()):
        rows.sort(key=lambda r: r["step"])
        if [r["step"] for r in rows] != list(range(len(rows))):
            raise ValueError("Missing trajectory decision")
        full = rows[-1]["prompt"] + rows[-1]["completion"]
        encoded = tokenizer(full, add_special_tokens=False, return_offsets_mapping=True)
        ids, offsets = encoded["input_ids"], encoded["offset_mapping"]
        if not ids or len(ids) > context_limit:
            raise ValueError("Complete trajectory exceeds context; never truncate")
        calls = []
        for row in rows:
            if (
                row["terminal"] != (not row["expected_calls"])
                or len(row["expected_calls"]) > 1
            ):
                raise ValueError("Require one gold call per decision or terminal EOS")
            if any(row[k] != rows[0][k] for k in ("gold_empty", "source_panel")):
                raise ValueError("Inconsistent trajectory metadata")
            text = row["prompt"] + row["completion"]
            prefix = tokenizer.encode(row["prompt"], add_special_tokens=False)
            tokens = tokenizer.encode(text, add_special_tokens=False)
            if not full.startswith(text) or ids[: len(tokens)] != tokens:
                raise ValueError("Gold prefixes cannot share one causal transcript")
            if tokens[: len(prefix)] != prefix or len(prefix) != row["prompt_tokens"]:
                raise ValueError("Frozen prompt token boundary changed")
            if not prefix or len(tokens) <= len(prefix):
                raise ValueError("Missing causal predecessor or target")
            names = []
            cursor = len(row["prompt"])
            for call in row["expected_calls"]:
                needle = "<function=" + call["name"] + ">"
                start = text.find(needle, cursor)
                if start < 0:
                    raise ValueError("Target lacks its declared tool name")
                start += len("<function=")
                index = next(
                    (i for i, (a, b) in enumerate(offsets) if a <= start < b), None
                )
                if index is None or not len(prefix) <= index < len(tokens):
                    raise ValueError("Tool-name token crosses the target boundary")
                names.append(index)
                cursor = start + len(call["name"])
            calls.append(
                {
                    "id": row["id"],
                    "step": row["step"],
                    "terminal": row["terminal"],
                    "start": len(prefix),
                    "end": len(tokens),
                    "name_positions": names,
                }
            )
        records.append(
            {
                "source_id": source,
                "source_panel": rows[0]["source_panel"],
                "panel": panel,
                "gold_empty": rows[0]["gold_empty"],
                "input_ids": ids,
                "calls": calls,
            }
        )
    return records


def validate_authorization(auth):
    if (
        not auth["gold_prefixes_authorized"]
        or auth["public_allowed"]
        or auth["training_allowed"]
        or auth["final_state_files_allowed"]
        or auth["source_count"] != 302
        or auth["purpose"] != "S1 evaluation only"
    ):
        raise ValueError("Private evaluation authorization changed")


def prepare(parent, tokenizer_path, reference, output):
    """Freeze the authorized v1 gold prefixes as complete tokenized transcripts."""
    from transformers import AutoTokenizer

    manifest = json.loads(reference.read_text())
    validate_authorization(manifest["authorization"])
    report = json.loads((parent / "report.json").read_text())
    if (
        digest(parent / "report.json") != manifest["parent_report_sha256"]
        or digest(parent / "plan.json") != manifest["source_plan_sha256"]
        or digest(parent / "pairs.jsonl") != report["pairs_sha256"]
    ):
        raise ValueError("Frozen v1 source provenance changed")
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    call = tokenizer.encode("<tool_call>", add_special_tokens=False)
    if len(call) != 1:
        raise ValueError("Call marker must be one token")
    records = prepare_records(read_jsonl(parent / "pairs.jsonl"), tokenizer)
    plan = json.loads((parent / "plan.json").read_text())
    for panel in ("ORIG", "RN"):
        selected = [r for r in records if r["panel"] == panel]
        if sum(len(r["calls"]) for r in selected) != 1027:
            raise ValueError("Frozen decision count changed")
        for source_panel in ("H150", "A152"):
            actual = {
                r["source_id"] for r in selected if r["source_panel"] == source_panel
            }
            if actual != set(plan["panels"][source_panel]):
                raise ValueError("Frozen source membership changed")
    if len(records) != 604:
        raise ValueError("Require both full source panels")
    output.mkdir(parents=True, exist_ok=False)
    with (output / "trajectories.jsonl").open("x") as handle:
        for row in records:
            handle.write(json.dumps(row) + "\n")
    atomic_json(
        output / "manifest.json",
        {
            **manifest,
            "scorer_version": 2,
            "call_token": call[0],
            "trajectories_sha256": digest(output / "trajectories.jsonl"),
            "preparer_sha256": digest(__file__),
            "context_limit": 16384,
            "trajectory_count": len(records),
            "max_transcript_tokens": max(len(r["input_ids"]) for r in records),
            "reference_manifest_sha256": digest(reference),
            "prefix_tokens_verified": True,
        },
    )


def batches(records, max_batch_tokens=16384, max_batch_size=2):
    """Right-pad similarly sized trajectories within a fixed memory budget."""
    if max_batch_tokens < 1 or max_batch_size < 1:
        raise ValueError("Positive batch bounds required")
    batch = []
    for record in sorted(records, key=lambda r: len(r["input_ids"])):
        size = len(record["input_ids"])
        if size > max_batch_tokens:
            raise ValueError("A trajectory exceeds the batch token budget")
        if batch and (
            len(batch) >= max_batch_size or size * (len(batch) + 1) > max_batch_tokens
        ):
            yield batch
            batch = []
        batch.append(record)
    if batch:
        yield batch


def read_trajectories(path):
    """Read transcript records keyed by source and panel, not dataset row ID."""
    records = [
        json.loads(line) for line in path.read_text().splitlines() if line.strip()
    ]
    keys = []
    for record in records:
        source, panel = record.get("source_id"), record.get("panel")
        if not isinstance(source, str) or not source or panel not in ("ORIG", "RN"):
            raise ValueError("Invalid trajectory source or panel")
        keys.append((source, panel))
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate trajectory source and panel")
    panels = [{source for source, p in keys if p == panel} for panel in ("ORIG", "RN")]
    if not panels[0] or panels[0] != panels[1]:
        raise ValueError("Require matching ORIG/RN trajectory sources")
    return records


def score_batch(model, records, *, eos_ids, call_token, pad_token, head_chunk=64):
    """One transformer pass; chunk the vocabulary projection to bound memory."""
    import torch

    if head_chunk < 1 or not records or not eos_ids or call_token in eos_ids:
        raise ValueError("Nonempty batch and positive head chunk required")
    device = model.get_input_embeddings().weight.device
    length = max(len(r["input_ids"]) for r in records)
    ids = torch.full((len(records), length), pad_token, dtype=torch.long, device=device)
    mask = torch.zeros_like(ids)
    for index, record in enumerate(records):
        n = len(record["input_ids"])
        ids[index, :n] = torch.tensor(record["input_ids"], device=device)
        mask[index, :n] = 1
    results = []
    with torch.inference_mode():
        # This is the official Qwen causal forward: decoder, then lm_head.
        # All gold prefixes share the hidden states of this one transcript pass.
        hidden = model.model(
            input_ids=ids, attention_mask=mask, use_cache=False, return_dict=True
        ).last_hidden_state
        head = model.get_output_embeddings()
        for index, record in enumerate(records):
            positions = sorted(
                {p for c in record["calls"] for p in range(c["start"], c["end"])}
            )
            predictions, losses, first = {}, {}, None
            first_position = record["calls"][0]["start"]
            for start in range(0, len(positions), head_chunk):
                part = positions[start : start + head_chunk]
                selected = hidden[
                    index, torch.tensor([p - 1 for p in part], device=hidden.device)
                ]
                logits = head(selected.to(head.weight.device)).float()
                if not torch.isfinite(logits).all():
                    raise ValueError("Nonfinite teacher-forced logits")
                targets = torch.tensor(
                    [record["input_ids"][p] for p in part], device=logits.device
                )
                nll = torch.nn.functional.cross_entropy(
                    logits, targets, reduction="none"
                )
                predictions.update(zip(part, logits.argmax(-1).tolist(), strict=True))
                losses.update(zip(part, nll.tolist(), strict=True))
                if first_position in part:
                    scores = logits[part.index(first_position)]
                    probs = scores.softmax(-1)
                    p_eos = float(probs[list(eos_ids)].sum())
                    p_call = float(probs[call_token])
                    first = {
                        "p_eos": p_eos,
                        "p_call": p_call,
                        "first_is_eos": int(scores.argmax()) in eos_ids,
                        "eos_vs_call_is_eos": p_eos > p_call,
                    }
            calls = []
            for call in record["calls"]:
                target_positions = range(call["start"], call["end"])
                calls.append(
                    {
                        "id": call["id"],
                        "step": call["step"],
                        "terminal": call["terminal"],
                        "target_tokens": call["end"] - call["start"],
                        "teacher_forced_exact": all(
                            predictions[p] == record["input_ids"][p]
                            for p in target_positions
                        ),
                        "name_tokens": len(call["name_positions"]),
                        "name_tokens_correct": sum(
                            predictions[p] == record["input_ids"][p]
                            for p in call["name_positions"]
                        ),
                        "nll_sum": sum(losses[p] for p in target_positions),
                    }
                )
            results.append(
                {
                    k: record[k]
                    for k in ("source_id", "source_panel", "panel", "gold_empty")
                }
                | {
                    "calls": calls,
                    "first": first,
                    "transcript_tokens": len(record["input_ids"]),
                }
            )
    return results


def summarize(records):
    result = {}
    for panel in ("ORIG", "RN"):
        rows = [r for r in records if r["panel"] == panel]
        calls = [c for r in rows for c in r["calls"] if not c["terminal"]]
        if not rows or not calls:
            raise ValueError("Both complete panels require actionable targets")
        tokens = sum(c["target_tokens"] for c in calls)
        names = sum(c["name_tokens"] for c in calls)
        result[panel] = {
            "sources": len(rows),
            "call_steps": len(calls),
            "call_tokens": tokens,
            "tool_name_first_token_accuracy": 100
            * sum(c["name_tokens_correct"] for c in calls)
            / names,
            "teacher_forced_exact_call_accuracy": 100
            * sum(c["teacher_forced_exact"] for c in calls)
            / len(calls),
            "mean_call_token_nll": sum(c["nll_sum"] for c in calls) / tokens,
            "first_token_eos_correct": sum(
                r["first"]["first_is_eos"] == r["gold_empty"] for r in rows
            ),
            "eos_vs_call_correct": sum(
                r["first"]["eos_vs_call_is_eos"] == r["gold_empty"] for r in rows
            ),
        }
    return result


def linear_runtime(model, requested):
    """Record actual layer kernels and refuse a silently degraded FLA request."""
    layers = []
    for module in model.modules():
        if type(module).__name__ != "Qwen3_5GatedDeltaNet":
            continue
        kernels = {
            name: getattr(getattr(module, name, None), "__module__", None)
            for name in ("causal_conv1d_fn", "chunk_gated_delta_rule")
        }
        layers.append(kernels)
    if requested == "fla" and (
        not layers
        or any(
            row["causal_conv1d_fn"] != "fla_conv_runtime"
            or not (row["chunk_gated_delta_rule"] or "").startswith("fla.")
            for row in layers
        )
    ):
        raise ValueError("Requested FLA scoring kernels are not active on every layer")
    return {"requested": requested, "layers": layers}


def measure(
    prepared,
    model_path,
    output,
    weights=None,
    batch_size=2,
    batch_tokens=16384,
    linear_kernels="reference",
):
    from lifemate.backends import TransformersBackend

    manifest = json.loads((prepared / "manifest.json").read_text())
    validate_authorization(manifest["authorization"])
    if (
        manifest["scorer_version"] != 2
        or digest(prepared / "trajectories.jsonl") != manifest["trajectories_sha256"]
    ):
        raise ValueError("Private evaluation authorization or trajectory hash changed")
    records = read_trajectories(prepared / "trajectories.jsonl")
    if len(records) != 604 or any(
        sum(r["panel"] == p for r in records) != 302 for p in ("ORIG", "RN")
    ):
        raise ValueError("Require the complete frozen ORIG/RN source panel")
    if digest(model_path / "run.json") != manifest["main_export_sha256"]:
        raise ValueError("Frozen reference export changed")
    export = json.loads((model_path / "run.json").read_text())
    for name, expected in export["files_sha256"].items():
        if digest(model_path / name) != expected:
            raise ValueError("Pinned model file changed")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    if linear_kernels not in ("reference", "fla"):
        raise ValueError("Unknown linear scoring runtime")
    if linear_kernels == "fla":
        from fla_conv_runtime import install_fla_convolution

        install_fla_convolution()
    backend = TransformersBackend(
        model_path, precision="float16", cuda_attention="memory-efficient"
    )
    runtime = linear_runtime(backend.model, linear_kernels)
    candidate = None
    if weights:
        from v18_s1_cuda_weights import apply_candidate, verified_plan

        candidate = verified_plan(weights, model_path)
        apply_candidate(backend, candidate)
    load_seconds = time.monotonic() - started
    call = backend.tokenizer.encode("<tool_call>", add_special_tokens=False)
    if (
        len(call) != 1
        or call[0] != manifest["call_token"]
        or set(backend.completion_eos_ids()) != set(manifest["eos_ids"])
    ):
        raise ValueError("Frozen call token changed")
    atomic_json(
        output / "plan.json",
        {
            "scorer_version": 2,
            "candidate": candidate,
            "manifest_sha256": digest(prepared / "manifest.json"),
            "model_export_sha256": digest(model_path / "run.json"),
            "scorer_sha256": digest(__file__),
            "batch_size": batch_size,
            "batch_tokens": batch_tokens,
            "context_limit": 16384,
            "linear_runtime": runtime,
        },
    )
    results = []
    inference_started = time.monotonic()
    with (output / "trajectories.jsonl").open("x") as handle:
        for batch in batches(records, batch_tokens, batch_size):
            measured = score_batch(
                backend.model,
                batch,
                eos_ids=set(manifest["eos_ids"]),
                call_token=call[0],
                pad_token=backend.tokenizer.pad_token_id,
            )
            for row in measured:
                handle.write(json.dumps(row) + "\n")
            handle.flush()
            results.extend(measured)
            print(
                json.dumps(
                    {
                        "trajectories": len(results),
                        "total": 604,
                        "seconds": time.monotonic() - inference_started,
                    }
                ),
                flush=True,
            )
    atomic_json(
        output / "report.json",
        {
            "summary": summarize(results),
            "load_seconds": load_seconds,
            "linear_runtime": runtime,
            "scoring_seconds": time.monotonic() - inference_started,
            "total_seconds": time.monotonic() - started,
            "generation_calls": 0,
            "toolenv_calls": 0,
            "watchdog": False,
            "context_limit": 16384,
            "evaluation_only": True,
            "scorer_sha256": digest(__file__),
            "manifest_sha256": digest(prepared / "manifest.json"),
            "plan_sha256": digest(output / "plan.json"),
            "candidate": candidate,
            "results_sha256": digest(output / "trajectories.jsonl"),
            "limitations": "Teacher-forced metrics are distinct from v1 greedy calls; ranking validation required.",
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    preparation = subparsers.add_parser("prepare")
    for name in ("parent", "tokenizer", "reference", "output"):
        preparation.add_argument("--" + name, type=Path, required=True)
    scoring = subparsers.add_parser("score")
    for name in ("prepared", "model", "output"):
        scoring.add_argument("--" + name, type=Path, required=True)
    scoring.add_argument("--weights", type=Path)
    scoring.add_argument("--batch-size", type=int, default=2)
    scoring.add_argument("--batch-tokens", type=int, default=16384)
    scoring.add_argument(
        "--linear-kernels", choices=("reference", "fla"), default="reference"
    )
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.parent, args.tokenizer, args.reference, args.output)
    else:
        measure(
            args.prepared,
            args.model,
            args.output,
            args.weights,
            args.batch_size,
            args.batch_tokens,
            args.linear_kernels,
        )
