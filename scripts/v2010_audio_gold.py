"""Match A152 gold inference to retained audio without changing gate verdicts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def prepare_rows(audio_rows, raw, spec):
    """Export only visible gold inputs; preserve the audio run's exact context."""
    ids = [row["id"] for row in audio_rows]
    if len(ids) != len(set(ids)) or len(ids) != 152:
        raise ValueError("Require the complete original A152 order")
    rows = []
    for audio in audio_rows:
        sid = audio["id"]
        if not sid.startswith("train_") or sid not in raw:
            raise ValueError("Gold inputs must come from local training held-outs")
        source = raw[sid]
        for key in ("context", "history", "audio"):
            if audio[key] != source[key]:
                raise ValueError("Matched context, history or audio identity changed")
        if not isinstance(source["audio_text"], str) or not source["audio_text"]:
            raise ValueError("Missing gold transcript")
        rows.append({k: source[k] for k in ("id", "context", "history", "audio_text")})
    return rows, {
        "ids": ids,
        "fit_receipt": digest(spec),
        "gold_rows_sha256": digest(rows),
        "audio_rows_sha256": digest(audio_rows),
        "inference_only": True,
        "promotion": False,
        "g3_recipe_eligible": False,
    }


def validate_rows(rows, audio_rows, spec, contract):
    if (
        contract.get("fit_receipt") != digest(spec)
        or contract.get("gold_rows_sha256") != digest(rows)
        or contract.get("audio_rows_sha256") != digest(audio_rows)
        or contract.get("inference_only") is not True
        or contract.get("promotion") is not False
        or contract.get("g3_recipe_eligible") is not False
        or len(rows) != 152
        or len(contract.get("ids", [])) != len(set(contract.get("ids", [])))
        or [r["id"] for r in rows] != contract["ids"]
        or [r["id"] for r in audio_rows] != contract["ids"]
    ):
        raise ValueError("Matched gold diagnostic identity changed")
    for gold, audio in zip(rows, audio_rows, strict=True):
        if (
            set(gold) != {"id", "context", "history", "audio_text"}
            or not gold["id"].startswith("train_")
            or not isinstance(gold["audio_text"], str)
            or not gold["audio_text"]
            or gold["context"] != audio["context"]
            or gold["history"] != audio["history"]
        ):
            raise ValueError("Gold substitution altered non-transcript inputs")


def compare(gold, audio):
    """Use scored panels once; this is a direction diagnostic, never promotion."""
    for panel in (gold, audio):
        if (
            panel.get("complete") is not True
            or panel.get("expected") != 152
            or panel.get("execution_errors") != 0
            or not math.isfinite(panel.get("score", float("nan")))
            or not 0 <= panel["score"] <= 100
        ):
            raise ValueError("Require complete, error-free matched panels")
    left, right = gold["details"], audio["details"]
    if (
        len(left) != 152
        or len(right) != 152
        or len({r["id"] for r in left}) != 152
        or [r["id"] for r in left] != [r["id"] for r in right]
    ):
        raise ValueError("Paired scores have different IDs or order")
    gap = gold["score"] - audio["score"]
    return {
        "samples": 152,
        "gold_score": gold["score"],
        "audio_score": audio["score"],
        "gold_minus_audio_points": gap,
        "timeouts": {"gold": gold["timeouts"], "audio": audio["timeouts"]},
        "direction": "eligible_ASR_pilot" if gap >= 10 else "agent_fitting",
        "interpretation": "Recognition plus ASR time-budget gap; not a pure ASR effect.",
        "public_candidate": False,
        "g1_pass": False,
        "g3_recipe_eligible": False,
        "promotion": False,
    }


def run(bundle, training, base, spec_path, pairs, output):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import (
        G1GoldSample,
        evaluation_rows,
        inference_stack,
        sha,
        verify_fit_checkpoint,
    )

    from lifemate.data import read_jsonl
    from lifemate.run_io import RunStore

    if output.exists():
        raise ValueError("Never repeat a paired gold run")
    spec = json.loads(spec_path.read_text())
    audio_rows, manifest = evaluation_rows(bundle, "audio", spec)
    rows = read_jsonl(pairs / "gold.jsonl")
    contract = json.loads((pairs / "contract.json").read_text())
    validate_rows(rows, audio_rows, spec, contract)
    verify_fit_checkpoint(training, base, spec)
    settings = {
        "root": str(bundle / "data"),
        "split": "train",
        "model": str(base),
        "config": runtime_config(spec["controller"]),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "training": str(training),
        "fit_spec": spec,
    }
    metadata = {
        "panel": "A152-gold",
        "mode": "gold",
        "samples": 152,
        "spec_sha256": sha(spec_path),
        "bundle_sha256": sha(bundle / "manifest.json"),
        "pair_contract_sha256": sha(pairs / "contract.json"),
        "fit_receipt": digest(spec),
        "alpha": spec["alpha"],
        "stack": inference_stack(spec),
        "status": "running",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    watchdog = HardWatchdog(G1GoldSample, settings, startup=1200)
    with RunStore(output, metadata, contract["ids"], resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "base", "spec-path", "pairs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
