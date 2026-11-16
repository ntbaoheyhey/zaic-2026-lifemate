"""R3 train64 x4: tool-set hints for generation only, stripped replay for SFT.

Prepare on CPU; run independent immutable parts only while owning the Mac lock.
This is training-data generation, never an inference/submission option.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import time
from pathlib import Path

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_model(model):
    """Pin converted checkpoint bytes, not just a mutable directory name."""
    manifest = model / "download-manifest.json"
    metadata = json.loads(manifest.read_text())
    expected = metadata.get("conversion", {}).get("output_sha256", {})
    required = {
        "model.safetensors",
        "config.json",
        "tokenizer.json",
        "tokenizer_config.json",
    }
    if not required <= expected.keys():
        raise ValueError("R3 requires the verified converted main checkpoint")
    for name, sha in expected.items():
        if Path(name).name != name or digest(model / name) != sha:
            raise ValueError("R3 model or tokenizer fingerprint changed")
    return {"manifest_sha256": digest(manifest), "files_sha256": expected}


def choose_rows(rows, limit=64):
    groups = collections.defaultdict(list)
    for row in rows:
        calls = row["label"]["tool_calls"]
        kind = (
            "empty"
            if not calls
            else "ask"
            if any(c["name"] == "sys.ask_missing_info" for c in calls)
            else "action"
        )
        groups[kind].append(row)
    exact = {k: limit * len(v) / len(rows) for k, v in groups.items()}
    counts = {k: int(v) for k, v in exact.items()}
    for key in sorted(groups, key=lambda k: (-(exact[k] - counts[k]), k))[
        : limit - sum(counts.values())
    ]:
        counts[key] += 1
    selected = [
        row
        for kind, group in sorted(groups.items())
        for row in sorted(
            group, key=lambda r: hashlib.sha256(f"R11-STaR:{r['id']}".encode()).digest()
        )[: counts[kind]]
    ]
    return sorted(
        selected, key=lambda r: hashlib.sha256(f"R11-order:{r['id']}".encode()).digest()
    ), counts


def prepare(root, output):
    paths = [
        Path(p)
        for p in [
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
        ]
    ]
    original, prepared, heldout = [json.loads(p.read_text()) for p in paths]
    allowed = set(prepared["partitions"]["train"]) - set(heldout["ids"])
    excluded = set(prepared["partitions"]["train-heldout"]) | set(heldout["ids"])
    if allowed & excluded or not allowed <= set(original["partitions"]["train"]):
        raise ValueError("Training sources include heldout or nontrain IDs")
    if original["dataset_sha256"] != digest(root / "train/train.jsonl"):
        raise ValueError("Dataset fingerprint changed")
    selected, strata = choose_rows(
        [r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in allowed]
    )
    if len(selected) != 64:
        raise ValueError("R3 pilot requires exactly64 samples")
    if output.exists() or output.is_absolute():
        raise ValueError("Choose a fresh relative plan path")
    atomic_json(
        output,
        {
            "created_at": timestamp(),
            "ids": [r["id"] for r in selected],
            "strata": strata,
            "fit_pool": len(allowed),
            "stochastic_rollouts": 4,
            "greedy_control": "same main checkpoint, native E5, unfiltered full schema",
            "hint": "train gold tool-name set plus safe ask, schema only; no gold arguments or final state",
            "gate": "new full-success hinted rollouts / (64*4) >=0.15; additionally report rescued source fraction and conditional fraction",
            "sampling": {"temperature": 0.7, "top_p": 0.9},
            "input_sha256": {str(p): digest(p) for p in paths},
            "dataset_sha256": original["dataset_sha256"],
        },
    )


class TrainingToolHint:
    def __init__(self, row):
        self.sid = row["id"]
        self.names = {c["name"] for c in row["label"]["tool_calls"]} | {
            "sys.ask_missing_info"
        }

    def predict_names(self, item, initial_environment, method, source_id):
        if source_id != self.sid or method != "oracle-training-only":
            raise ValueError("Training hint used for a different sample or mode")
        return self.names


def summarize(records, ids):
    indexed = {(r["id"], r["trial"]): r for r in records}
    if len(indexed) != len(records) or set(indexed) != {
        (sid, t) for sid in ids for t in range(5)
    }:
        raise ValueError("Cannot summarize incomplete or duplicate pilot rollouts")

    def correct(r):
        return (
            r["metrics"]["score_with_recorded_timeouts"] == 1
            and r["metrics"]["hash_valid"]
            and not r["metrics"]["schema_rejections"]
        )

    bad = {sid for sid in ids if not correct(indexed[sid, 0])}
    new = sum(correct(indexed[sid, t]) for sid in bad for t in range(1, 5))
    rescued = sum(any(correct(indexed[sid, t]) for t in range(1, 5)) for sid in bad)
    return {
        "samples": len(ids),
        "greedy_full_successes": len(ids) - len(bad),
        "greedy_failures": len(bad),
        "new_correct_rollouts": new,
        "new_correct_rollout_fraction": new / (len(ids) * 4),
        "rescued_sources": rescued,
        "rescued_source_fraction": rescued / len(ids),
        "rescue_fraction_among_greedy_failures": rescued / max(len(bad), 1),
        "hinted_full_successes": sum(
            correct(indexed[sid, t]) for sid in ids for t in range(1, 5)
        ),
        "expand_gate_met": len(ids) == 64 and new / (len(ids) * 4) >= 0.15,
        "scope": "TRAIN data-yield pilot; not heldout gain or deployable oracle inference",
    }


def run(args):
    plan = json.loads(args.plan.read_text())
    if plan["dataset_sha256"] != digest(args.root / "train/train.jsonl") or any(
        digest(p) != sha for p, sha in plan["input_sha256"].items()
    ):
        raise ValueError("Training pilot inputs changed")
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if owner.get("session") != "R" or owner.get("job") != args.job:
        raise ValueError("R does not own the shared Mac lock")
    if args.output.exists() or args.output.is_absolute() or not 0 <= args.part < 4:
        raise ValueError("Use a fresh relative output and part0..3")
    model_identity = verify_model(args.model)
    args.output.mkdir(parents=True)
    ids = plan["ids"][args.part * 16 : (args.part + 1) * 16]
    rows = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in ids
    }
    import mlx.core as mx
    import numpy as np
    from mlx_lm.sample_utils import make_sampler

    from lifemate.backends import MLXBackend
    from lifemate.fewshot import FewShotBank
    from lifemate.pipeline import run_sample

    backend = MLXBackend(str(args.model))
    bank = FewShotBank(args.fewshot_bank)
    runtime = load_runtime(args.root, "train")
    catalog = tools_from_catalog(args.root, "train")
    started = time.monotonic()
    records, kept = [], set()
    meta = {
        "job": args.job,
        "started_at": timestamp(),
        "status": "running",
        "part": args.part,
        "plan_sha256": digest(args.plan),
        "model": str(args.model),
        "model_identity": model_identity,
        "fewshot": bank.pin,
        "ids": ids,
        "timeout": 60,
        "limits": "Mac diagnostic60s; one ToolEnv per rollout; <=45min part; no A30/T4 latency claim",
        "source_sha256": {
            str(p): digest(p)
            for p in [
                Path("scripts/r11_rationalize.py"),
                *Path("src/lifemate").glob("*.py"),
            ]
        },
    }
    atomic_json(args.output / "run.json", meta)
    with (
        (args.output / "rollouts.jsonl").open("x") as out,
        (args.output / "stripped-trajectories.jsonl").open("x") as accepted,
    ):
        for sid in ids:
            row = rows[sid]
            for trial in range(5):
                if time.monotonic() - started > 2600:
                    raise TimeoutError("R3 part wall budget exhausted")
                seed = int(
                    hashlib.sha256(f"R11:{sid}:{trial}".encode()).hexdigest()[:8], 16
                )
                random.seed(seed)
                np.random.seed(seed)
                mx.random.seed(seed)
                backend.sampler = make_sampler(temp=0 if trial == 0 else 0.7, top_p=0.9)
                backend.start_sample()
                env = runtime.ToolEnv("train", sid, root=args.root)
                prediction, trace, _ = run_sample(
                    row,
                    "train",
                    args.root,
                    catalog,
                    env,
                    backend,
                    timeout=60,
                    max_steps=10,
                    max_tokens=256,
                    controller="native",
                    block_repeated_calls=True,
                    min_generation_seconds=3,
                    fewshot_bank=bank,
                    fewshot_token_budget=2048,
                    tool_filter=TrainingToolHint(row) if trial else None,
                    tool_filter_mode="oracle-training-only" if trial else None,
                )
                if (
                    prediction["tool_calls"] != env.get_tool_calls()
                    or prediction["state_hash"] != env.get_state_hash()
                ):
                    raise ValueError(
                        "Prediction differs from live actual call log/hash"
                    )
                scored = evaluate_train(
                    [row],
                    [{"id": sid, **prediction}],
                    catalog,
                    runtime,
                    args.root,
                    traces={sid: trace},
                )["details"][0]
                record = {
                    "id": sid,
                    "trial": trial,
                    "seed": seed,
                    "prediction": prediction,
                    "trace": trace,
                    "metrics": scored,
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                records.append(record)
                signature = (sid, json.dumps(prediction["tool_calls"], sort_keys=True))
                if (
                    trial
                    and scored["score_with_recorded_timeouts"] == 1
                    and scored["hash_valid"]
                    and scored["schema_rejections"] == 0
                    and signature not in kept
                ):
                    steps = [
                        {"action": e["executed"], "result": e["result"]}
                        for e in trace["trace"]
                        if isinstance(e.get("executed"), dict)
                    ]
                    if [s["action"] for s in steps] != prediction["tool_calls"]:
                        raise ValueError(
                            "Successful trace cannot reconstruct actual observations"
                        )
                    # Whitelist rebuild: no oracle hint, filtered tools, raw model output or gold state.
                    accepted.write(
                        json.dumps(
                            {
                                "id": f"{sid}:r3:{trial}",
                                "source_id": sid,
                                "item": make_input(row, "train"),
                                "steps": steps,
                                "replay_hash": prediction["state_hash"],
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    accepted.flush()
                    kept.add(signature)
                print(
                    f"{len(records)}/80 {sid} trial{trial} score={scored['score_with_recorded_timeouts']:.4f}",
                    flush=True,
                )
    result = summarize(records, ids)
    result.update(
        kept_unique_trajectories=len(kept),
        elapsed_seconds=time.monotonic() - started,
        files_sha256={
            str(args.output / name): digest(args.output / name)
            for name in ("rollouts.jsonl", "stripped-trajectories.jsonl")
        },
    )
    atomic_json(args.output / "report.json", result)
    meta.update(status="complete", completed_at=timestamp())
    atomic_json(args.output / "run.json", meta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument(
        "--plan", type=Path, default=Path("outputs/v11-r3-pilot-plan-01.json")
    )
    parser.add_argument("--model", type=Path, default=Path("models/v10-d-main-4bit"))
    parser.add_argument("--fewshot-bank", default="outputs/e5-fewshot-bank-v4-02")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.prepare_only:
        prepare(args.root, args.plan)
    elif args.output is None or args.job is None:
        parser.error("Generation requires --output and --job")
    else:
        run(args)


if __name__ == "__main__":
    main()
