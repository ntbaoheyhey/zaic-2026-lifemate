"""Small train-only best-of-N screen; never an inference/submission policy.

The caller must own the shared Mac model lock. Each rollout is an independent
train experiment with one ToolEnv; scoring happens outside the model context.
No labels, hidden state, or scorer decisions are passed to the backend.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
from pathlib import Path

from lifemate.data import load_runtime, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp


def choose_rows(rows, limit):
    """Prespecified 1:1:2 empty/ask/action pilot, not prevalence estimation."""
    if limit < 4 or limit % 4:
        raise ValueError("limit must be a positive multiple of four")
    groups = {"empty": [], "ask": [], "action": []}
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
    selected = []
    counts = {"empty": limit // 4, "ask": limit // 4, "action": limit // 2}
    for kind, count in counts.items():
        ranked = sorted(
            groups[kind],
            key=lambda r: hashlib.sha256(f"L10-BoN:{r['id']}".encode()).hexdigest(),
        )
        if len(ranked) < count:
            raise ValueError(f"Insufficient train rows for {kind}")
        selected.extend(ranked[:count])
    return selected, counts


def summarize(records, identifiers, n):
    details = []
    for sample_id in identifiers:
        trials = {r["trial"]: r for r in records if r["id"] == sample_id}
        if set(trials) != set(range(n + 1)):
            raise ValueError("Do not present an incomplete BoN pilot as complete")
        scores = [
            trials[t]["metrics"]["score_with_recorded_timeouts"] for t in range(n + 1)
        ]
        details.append(
            {
                "id": sample_id,
                "greedy": scores[0],
                "sample1": scores[1],
                "oracle_sample_n": max(scores[1:]),
                "oracle_greedy_plus_n": max(scores),
                "all_scores": scores,
                "unique_trajectories": len(
                    {
                        json.dumps(t["prediction"]["tool_calls"], sort_keys=True)
                        for t in trials.values()
                    }
                ),
            }
        )
    keys = ("greedy", "sample1", "oracle_sample_n", "oracle_greedy_plus_n")
    result = {
        "kind": "TRAIN PILOT / ORACLE SELECTION — not deployable or heldout gain",
        "samples": len(details),
        "n_stochastic": n,
        "details": details,
        **{k: 100 * sum(r[k] for r in details) / len(details) for k in keys},
    }
    result["oracle_gain_over_greedy"] = (
        result["oracle_greedy_plus_n"] - result["greedy"]
    )
    result["oracle_gain_over_sample1"] = result["oracle_sample_n"] - result["sample1"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="data")
    parser.add_argument("--manifest", default="outputs/splits.json")
    parser.add_argument("--model", default="models/qwen3.5-4b-4bit")
    parser.add_argument("--fewshot-bank", default="outputs/e5-fewshot-bank-v4-02")
    parser.add_argument("--output", required=True)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--n", type=int, default=4)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    if not 1 <= args.n <= 4:
        parser.error("pilot supports N=1..4")
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if owner.get("session") != "L" or owner.get("job") != args.job:
        parser.error("Caller does not own the shared Mac model lock")
    root = Path(args.root)
    manifest = json.loads(Path(args.manifest).read_text())
    train_ids = set(manifest["partitions"]["train"])
    other_ids = {
        i for k, ids in manifest["partitions"].items() if k != "train" for i in ids
    }
    if train_ids & other_ids:
        raise ValueError("Train/heldout overlap")
    rows, strata = choose_rows(
        select_rows(root, "train", args.manifest, "train"), args.limit
    )
    identifiers = [r["id"] for r in rows]
    out = Path(args.output)
    if out.exists() or out.with_suffix(".metrics.json").exists():
        raise FileExistsError("Choose a new run ID; never replace old outputs")
    import mlx.core as mx
    import numpy as np
    from mlx_lm.sample_utils import make_sampler

    from lifemate.backends import MLXBackend
    from lifemate.fewshot import FewShotBank
    from lifemate.pipeline import run_sample

    backend = MLXBackend(args.model)
    bank = FewShotBank(args.fewshot_bank)
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    meta = {
        "job": args.job,
        "started_at": timestamp(),
        "status": "running",
        "config": vars(args),
        "strata": strata,
        "selection": identifiers,
        "manifest_sha256": hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest(),
        "source_sha256": {
            str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), *Path("src/lifemate").glob("*.py")]
        },
        "sampling": "greedy control; N samples temp0.7 top_p0.9, fixed per-trial seeds",
        "limits": "cooperative30s/sample; <=45min run; no ASR; no A30 claim",
        "fewshot": bank.pin,
    }
    # Keep portable provenance; __file__ may be absolute when invoked elsewhere.
    meta["source_sha256"] = {
        k.split("/scripts/")[-1] if "/scripts/" in k else k: v
        for k, v in meta["source_sha256"].items()
    }
    atomic_json(out.with_suffix(".run.json"), meta)
    started = time.monotonic()
    records = []
    with out.open("x") as journal:
        for row in rows:
            for trial in range(args.n + 1):
                if time.monotonic() - started >= 2600:
                    raise TimeoutError("Pilot wall budget exhausted")
                seed = int(
                    hashlib.sha256(f"L10:{row['id']}:{trial}".encode()).hexdigest()[:8],
                    16,
                )
                random.seed(seed)
                np.random.seed(seed)
                mx.random.seed(seed)
                backend.sampler = make_sampler(temp=0 if trial == 0 else 0.7, top_p=0.9)
                backend.start_sample()
                env = runtime.ToolEnv("train", row["id"], root=root)
                prediction, trace, _ = run_sample(
                    row,
                    "train",
                    root,
                    catalog,
                    env,
                    backend,
                    timeout=30,
                    max_steps=10,
                    max_tokens=256,
                    controller="native",
                    block_repeated_calls=True,
                    min_generation_seconds=3,
                    fewshot_bank=bank,
                    fewshot_token_budget=2048,
                )
                scored = evaluate_train(
                    [row],
                    [{"id": row["id"], **prediction}],
                    catalog,
                    runtime,
                    root,
                    traces={row["id"]: trace},
                )["details"][0]
                record = {
                    "id": row["id"],
                    "trial": trial,
                    "seed": seed,
                    "prediction": prediction,
                    "trace": trace,
                    "metrics": scored,
                }
                journal.write(json.dumps(record, ensure_ascii=False) + "\n")
                journal.flush()
                records.append(record)
                print(
                    f"{len(records)}/{len(rows) * (args.n + 1)} "
                    f"{row['id']} trial{trial}: "
                    f"score={scored['score_with_recorded_timeouts']:.4f}",
                    flush=True,
                )
    result = summarize(records, identifiers, args.n)
    result["elapsed_seconds"] = time.monotonic() - started
    result["strata"] = strata
    atomic_json(out.with_suffix(".metrics.json"), result)
    meta.update(status="complete", completed_at=timestamp())
    atomic_json(out.with_suffix(".run.json"), meta)


if __name__ == "__main__":
    main()
