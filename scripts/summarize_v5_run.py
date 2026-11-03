"""Score a completed dev-A candidate once and emit one paired aggregate summary."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from check_gates import v4_assess, v5_assess
from diagnose_runs import paired_bootstrap, rare_ids, summarize_run

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def load_completed(prefix, ids, mode, dataset_hash):
    prefix = str(prefix).removesuffix(".jsonl")
    files = {
        key: Path(prefix + suffix)
        for key, suffix in {
            "run": ".run.json",
            "predictions": ".jsonl",
            "traces": ".traces.jsonl",
            "metrics": ".metrics.json",
        }.items()
    }
    meta = json.loads(files["run"].read_text())
    expected_selection = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    if (
        meta.get("status") != "complete"
        or meta.get("samples") != 152
        or meta.get("mode") != mode
        or meta.get("dataset_sha256") != dataset_hash
        or meta.get("selection_sha256") != expected_selection
        or meta.get("config", {}).get("partition") != "dev-A"
    ):
        raise ValueError("Requires completed full dev-A with the exact IDs/data/mode")
    predictions, traces = read_jsonl(files["predictions"]), read_jsonl(files["traces"])
    if [p["id"] for p in predictions] != ids or [t["id"] for t in traces] != ids:
        raise ValueError("Predictions and traces must exactly cover the selected order")
    if any(
        len(p["tool_calls"]) != t["executed_call_count"]
        for p, t in zip(predictions, traces, strict=True)
    ):
        raise ValueError("Actual-call accounting differs between prediction and trace")
    return meta, predictions, traces, files


def score_or_load(artifact, rows, catalog, runtime, root, trusted_hashes=None):
    _meta, predictions, traces, files = artifact
    provenance = {
        "run_sha256": digest(files["run"]),
        "predictions_sha256": digest(files["predictions"]),
        "traces_sha256": digest(files["traces"]),
        "scorer_sha256": digest("src/lifemate/evaluate.py"),
    }
    if files["metrics"].exists():
        metrics = json.loads(files["metrics"].read_text())
        known = (trusted_hashes or {}).get(str(files["metrics"]))
        verified = (known and digest(files["metrics"]) == known) or metrics.get(
            "evaluation_provenance"
        ) == provenance
        if not verified and trusted_hashes is not None and not known:
            # Some historical gold summaries predate artifact hashes. Verify the
            # existing scores by CPU replay; never rerun a model or rewrite them.
            reproduced = evaluate_train(
                rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
            )
            verified = reproduced == {
                k: v for k, v in metrics.items() if k != "evaluation_provenance"
            }
        if not verified:
            raise ValueError(
                "Existing metrics have no matching provenance; never overwrite"
            )
        if [d["id"] for d in metrics["details"]] != [r["id"] for r in rows]:
            raise ValueError("Metric IDs differ from the completed run")
        return metrics
    metrics = evaluate_train(
        rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
    )
    metrics["evaluation_provenance"] = provenance
    atomic_json(files["metrics"], metrics)
    return metrics


def paired_report(
    rows,
    catalog,
    training,
    control,
    candidate,
    control_metrics,
    candidate_metrics,
    mode,
):
    rare, _ = rare_ids(rows, training)
    runs = []
    for artifact, metrics in [
        (control, control_metrics),
        (candidate, candidate_metrics),
    ]:
        _meta, predictions, traces, files = artifact
        summary, _ = summarize_run(rows, predictions, traces, metrics, catalog, rare)
        runs.append({"run": files["predictions"].stem, "mode": mode, **summary})
    return {
        "partition": "dev-A",
        "runs": runs,
        "paired": paired_bootstrap(control_metrics, candidate_metrics),
    }


def checked_gold_report(summary, audio_meta, best):
    """A relaxed audio gate may use only this candidate's matching gold run."""
    gold_path = Path(summary["run_json"])
    control_path = Path(best["evidence"]["gold_run"])
    hashes = summary.get("artifacts_sha256", {})
    if any(hashes.get(str(path)) != digest(path) for path in [gold_path, control_path]):
        raise ValueError("Gold candidate/control provenance changed")
    gold_meta = json.loads(gold_path.read_text())
    if (
        gold_meta.get("mode") != "gold-transcript-train-diagnostic"
        or gold_meta.get("status") != "complete"
    ):
        raise ValueError("Gold filter must be a completed gold-transcript run")
    for key in (
        "dataset_sha256",
        "selection_sha256",
        "manifest_sha256",
        "source_sha256",
    ):
        if not gold_meta.get(key) or gold_meta[key] != audio_meta.get(key):
            raise ValueError("Gold/audio candidate data, IDs or code differ")
    input_keys = {
        "output",
        "transcripts",
        "asr_model",
        "asr_language",
        "asr_backend",
        "asr_max_tokens",
        "asr_context",
        "asr_context_budget_chars",
    }
    configs = [
        {k: v for k, v in meta["config"].items() if k not in input_keys}
        for meta in [gold_meta, audio_meta]
    ]
    if configs[0] != configs[1]:
        raise ValueError("Gold/audio candidate controller configurations differ")
    expected_control = control_path.name.removesuffix(".run.json")
    if summary["report"]["runs"][0]["run"] != expected_control:
        raise ValueError("Gold filter was not paired against the current gold best")
    return summary["report"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--manifest", default="outputs/dev-ab.json")
    p.add_argument("--best", default="research/lifemate/BEST.json")
    p.add_argument("--candidate", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--input-mode", choices=["audio", "gold"], default="audio")
    p.add_argument(
        "--gate", choices=["iteration", "latency", "controller"], default="iteration"
    )
    p.add_argument("--gold-summary")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    output = Path(args.output)
    if output.is_absolute() or output.exists():
        p.error("Use a fresh repository-relative summary path")
    best = json.loads(Path(args.best).read_text())
    mode = (
        "live-audio"
        if args.input_mode == "audio"
        else "gold-transcript-train-diagnostic"
    )
    evidence_key = "audio" if args.input_mode == "audio" else "gold"
    control_prefix = best["evidence"][evidence_key + "_run"].removesuffix(".run.json")
    if args.candidate.removesuffix(".jsonl") == control_prefix:
        raise ValueError("Candidate cannot be the current control itself")
    rows = select_rows(args.root, "train", args.manifest, "dev-A")
    if len(rows) != 152:
        raise ValueError("Full dev-A comparison needs 152 samples")
    ids = [r["id"] for r in rows]
    manifest = json.loads(Path(args.manifest).read_text())
    canonical = json.loads(Path("outputs/dev-ab.json").read_text())
    if ids != canonical["partitions"]["dev-A"]:
        raise ValueError("Scoring must use the fixed dev-A order")
    control = load_completed(control_prefix, ids, mode, manifest["dataset_sha256"])
    candidate = load_completed(args.candidate, ids, mode, manifest["dataset_sha256"])
    trusted = json.loads(
        Path(best["evidence"][evidence_key + "_summary"]).read_text()
    ).get("artifacts_sha256", {})
    catalog = tools_from_catalog(args.root, "train")
    runtime = load_runtime(args.root, "train")
    control_metrics = score_or_load(control, rows, catalog, runtime, args.root, trusted)
    candidate_metrics = score_or_load(candidate, rows, catalog, runtime, args.root)
    training = select_rows(args.root, "train", "outputs/splits.json", "train")
    report = paired_report(
        rows,
        catalog,
        training,
        control,
        candidate,
        control_metrics,
        candidate_metrics,
        mode,
    )
    if args.input_mode == "gold":
        if args.gate == "controller" or args.gold_summary:
            p.error("Gold reports use v4 iteration/latency, not audio confirmation")
        gate = v4_assess(report, args.gate)
        decision = "gold-filter-pass" if gate["passed"] else "gold-filter-fail"
    else:
        gold_report = (
            checked_gold_report(
                json.loads(Path(args.gold_summary).read_text()), candidate[0], best
            )
            if args.gold_summary
            else None
        )
        gate = v5_assess(report, args.gate, gold_report=gold_report)
        decision = "keep" if gate["passed"] else "discard"
    paths = [Path(args.best), Path(args.manifest)]
    for artifact in [control, candidate]:
        paths.extend(artifact[3].values())
    summary = {
        "id": args.run_id,
        "kind": "paired-agent-" + args.input_mode,
        "partition": "dev-A",
        "decision": decision,
        "candidate_commit": candidate[0]["commit"],
        "control_best_id": best["id"],
        "control_best_sha256": digest(args.best),
        "report": report,
        "gate": gate,
        "run_json": str(candidate[3]["run"]),
        "metrics": str(candidate[3]["metrics"]),
        "artifacts_sha256": {str(path): digest(path) for path in paths},
        "analysis_source_sha256": {
            path: digest(path)
            for path in (
                "scripts/summarize_v5_run.py",
                "scripts/check_gates.py",
                "scripts/diagnose_runs.py",
            )
        },
        "limitations": "Internal train proxy on fixed dev-A. Mac latency is observed, CUDA unmeasured. No held-out use or automatic BEST mutation.",
    }
    atomic_json(output, summary)
    print(
        json.dumps(
            {
                "id": args.run_id,
                "decision": decision,
                "candidate_score": report["runs"][1]["score"],
                "paired": report["paired"],
                "gate": gate,
                "summary": str(output),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
