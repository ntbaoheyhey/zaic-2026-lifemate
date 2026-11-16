"""Score the frozen R argument-repair screen against unchanged main E5."""

import argparse
import json
from pathlib import Path

from diagnose_runs import paired_bootstrap
from score_mac_retrieval import (
    aggregate,
    digest,
    metadata,
    verify_rows,
    verify_supervisor,
)

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json

RULES_SHA256 = "f8d173bb3d0c6bd2319110be8d8c3f8ab852cd784eb43c4f21dd718087fc8343"


def verify_configs(control, candidate, mode, rules):
    """Only the frozen opt-in repair may differ from the E5 control."""
    if digest(rules) != RULES_SHA256:
        raise ValueError("Repair rules differ from the frozen R handoff")
    if control.get("repair_env_arguments") or control.get(
        "argument_repair_rules_sha256"
    ):
        raise ValueError("Control must have argument repair disabled")
    if (
        candidate.get("repair_env_arguments") != str(rules)
        or candidate.get("argument_repair_rules_sha256") != RULES_SHA256
    ):
        raise ValueError("Candidate must enable the exact frozen repair rules")
    excluded = {"output", "repair_env_arguments", "argument_repair_rules_sha256"}
    a = {k: v for k, v in control.items() if k not in excluded}
    b = {k: v for k, v in candidate.items() if k not in excluded}
    if a != b:
        raise ValueError("Additional paired inference configuration differs")
    pin = a.get("fewshot_provenance", {})
    if (
        mode not in {"gold", "audio"}
        or a.get("backend") != "mlx"
        or a.get("controller") != "native"
        or a.get("timeout") != 60
        or a.get("partition") != "dev-A"
        or a.get("split") != "train"
        or bool(a.get("asr_model")) != (mode == "audio")
        or a.get("transcripts") is not None
        or a.get("fewshot_token_budget") != 2048
        or not {"manifest_sha256", "examples_sha256", "original_manifest_sha256"}
        <= pin.keys()
        or "retrieval" in pin
        or "v11_policy" in pin
    ):
        raise ValueError("Require Mac main E5 dev-A with diagnostic60 and correct mode")


def verify_pair(control, candidate, mode, rules, root, manifest):
    a, ad = metadata(control)
    b, bd = metadata(candidate)
    keys = (
        "source_sha256",
        "models",
        "dataset_sha256",
        "manifest_sha256",
        "selection_sha256",
    )
    if ad != bd or any(a[key] != b[key] for key in keys):
        raise ValueError("Paired day, source, model or data differs")
    if (
        digest(root / "train/train.jsonl") != a["dataset_sha256"]
        or digest(manifest) != a["manifest_sha256"]
    ):
        raise ValueError("Local scoring data differs from recorded input")
    verify_configs(a["config"], b["config"], mode, rules)
    return a, b, ad


def score(candidate, control, root, manifest, mode, supervisor, rules):
    verify_supervisor(supervisor, candidate)
    a, b, dates = verify_pair(control, candidate, mode, rules, root, manifest)
    rows = select_rows(root, "train", manifest, "dev-A")
    ids = [r["id"] for r in rows]
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    scores, totals = {}, {}
    for label, path, run in (("control", control, a), ("candidate", candidate, b)):
        predictions = read_jsonl(path)
        traces = read_jsonl(path.with_suffix(".traces.jsonl"))
        verify_rows(
            predictions, traces, ids, run["config"]["fewshot_provenance"], "main-e5"
        )
        scores[label] = evaluate_train(
            rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
        )
        totals[label] = aggregate(scores[label], traces)
        totals[label]["repair_applied_events"] = sum(
            e.get("argument_repair_applied") is True
            for t in traces
            for e in t.get("trace", [])
        )
    pair = paired_bootstrap(
        scores["control"], scores["candidate"], repeats=10000, seed=2026
    )
    gold_pass = pair["delta_points"] >= 1
    audio_pass = (
        pair["delta_points"] > 0
        and pair["ci95"][0] > -0.5
        and totals["candidate"]["false_empty"] <= totals["control"]["false_empty"] + 2
    )
    return {
        "arm": "main-repair",
        "mode": mode,
        "same_day": sorted(dates),
        "source_verified": True,
        "rules_sha256": RULES_SHA256,
        "scorer_sha256": digest(__file__),
        "shared_scorer_sha256": digest(
            Path(__file__).with_name("score_mac_retrieval.py")
        ),
        "control": str(control),
        "candidate": str(candidate),
        "run_sha256": {
            "control": digest(control.with_suffix(".run.json")),
            "candidate": digest(candidate.with_suffix(".run.json")),
        },
        "prediction_sha256": {
            "control": digest(control),
            "candidate": digest(candidate),
        },
        "scores": totals,
        "paired": pair,
        "gold_to_audio_pass": gold_pass if mode == "gold" else None,
        "audio_to_kaggle_pass": audio_pass if mode == "audio" else None,
        "decision": (
            ("advance-audio" if gold_pass else "reject-gold")
            if mode == "gold"
            else ("qualifies-kaggle" if audio_pass else "reject-audio")
        ),
        "limitation": "MacMLX4bit/diagnostic60s only; no BEST promotion or CUDA latency.",
    }, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "candidate",
        "control",
        "root",
        "manifest",
        "supervisor",
        "rules",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("gold", "audio"), required=True)
    args = parser.parse_args()
    details_path = args.output.with_suffix(".details.json")
    if args.output.is_absolute() or args.output.exists() or details_path.exists():
        raise ValueError("Use fresh relative score output paths")
    result, details = score(
        args.candidate,
        args.control,
        args.root,
        args.manifest,
        args.mode,
        args.supervisor,
        args.rules,
    )
    atomic_json(args.output, result)
    atomic_json(details_path, details)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
