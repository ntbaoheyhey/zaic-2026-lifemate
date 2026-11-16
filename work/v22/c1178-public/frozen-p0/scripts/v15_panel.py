"""Frozen v15 BEST gold controls and local-only scoring/journaling."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from kaggle_inputs import verify_files
from p11_mmr_quota import MMRQuotaBank
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples
from v13_dfit import CONFIG, EmptyBackend
from v13_evaluate import evaluate_artifact, source_pair

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import RunStore, atomic_json

RUNTIME = {**CONFIG, "context_limit": 16384}
SIZES = {"T100": 100, "H150": 150, "A152": 152}


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def frozen_panels():
    return {
        "T100": json.loads(Path("outputs/v13-eng/t001-dfit-01/plan.json").read_text())[
            "ids"
        ],
        "H150": json.loads(
            Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
        )["ids"],
        "A152": json.loads(Path("outputs/dev-ab.json").read_text())["partitions"][
            "dev-A"
        ],
    }


def validate_panel_membership(panels, original, rows):
    if list(panels) != ["T100", "H150"]:
        raise ValueError("Only frozen gold control panels are accepted")
    ids = [sid for name, group in panels.items() for sid in group]
    if any(len(group) != SIZES[name] for name, group in panels.items()):
        raise ValueError("Panel size changed")
    if len(ids) != len(set(ids)) or not set(ids) <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("Duplicate, overlapping or non-train source")
    if [r["id"] for r in rows] != ids:
        raise ValueError("Missing or reordered model-visible inputs")
    if any(
        set(row) != {"id", "audio", "audio_text", "context", "history"} for row in rows
    ):
        raise ValueError("Unexpected input field, including evaluation supervision")


def verify_input(bundle):
    bundle = Path(bundle)
    cfg = json.loads((bundle / "config.json").read_text())
    original = json.loads((bundle / "original.json").read_text())
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    validate_panel_membership(cfg["panels"], original, rows)
    if cfg["runtime"] != RUNTIME or cfg["retrieval"] != "mmr_quota":
        raise ValueError("BEST controller/retrieval changed")
    bank = MMRQuotaBank(bundle / "fewshot", bundle / "original.json")
    if set(cfg["panels"]["H150"]) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout demonstration leakage")
    best = json.loads((bundle / "best.json").read_text())
    exported = json.loads((bundle / "model-export.json").read_text())
    if digest(bundle / "model-export.json") != best["llm"]["export_run_sha256"]:
        raise ValueError("Selected checkpoint export differs from BEST")
    if exported["checkpoint"] != "checkpoint-000200":
        raise ValueError("Control must use the frozen selected checkpoint")
    if cfg["bank_pin"] != bank.pin:
        raise ValueError("Demo source/configuration drift")
    return cfg


class PanelSample(CudaSubmissionSample):
    def __init__(self, settings):
        if settings.get("cpu2"):
            self.root = Path(settings["root"])
            self.catalog = tools_from_catalog(self.root, "train")
            self.runtime = load_runtime(self.root, "train")
            self.config = dict(settings["config"])
            self.backend = EmptyBackend(settings["model"])
            self.initial_state_hashes = settings["initial_state_hashes"]
            self.tensor_count = 0
        else:
            super().__init__(settings)
            from lifemate.cuda_cache import CudaPrefixCache

            self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
            for count in (64, 1024, 4096):
                self.backend.complete(
                    [{"role": "user", "content": "0 " * count}],
                    max_tokens=2,
                    deadline=time.monotonic() + 240,
                )
            self.backend.start_sample()
        bank = settings["fewshot"]
        if bank is not None:
            self.config["fewshot_bank"] = MMRQuotaBank(
                bank["directory"], bank["original_manifest"]
            )

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        if any(
            row["id"] in turn["source_ids"]
            for turn in result["trace"].get("fewshot", {}).get("turns", [])
        ):
            raise ValueError("Self demonstration leakage")
        result["trace"]["retrieval_pin"] = (
            self.config["fewshot_bank"].pin if self.config.get("fewshot_bank") else None
        )
        return result


def infer(bundle, model, panel, output, *, cpu2=False):
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    if panel not in cfg["panels"] or output.exists():
        raise ValueError("Use a fresh output and a frozen gold panel")
    if not cpu2:
        import importlib.metadata

        import torch

        if not torch.cuda.is_available() or torch.cuda.get_device_name(0) != "Tesla T4":
            raise ValueError("This control requires a Kaggle T4")
        if importlib.metadata.version("transformers") != "5.13.0":
            raise ValueError("Frozen Transformers version changed")
        exported = json.loads((bundle / "model-export.json").read_text())
        for name, expected in exported["files_sha256"].items():
            if digest(model / name) != expected:
                raise ValueError("Selected model/tokenizer export bytes changed")
    selected = cfg["panels"][panel][:2] if cpu2 else cfg["panels"][panel]
    indexed = {r["id"]: r for r in read_jsonl(bundle / "data/train/train.jsonl")}
    rows = [indexed[sid] for sid in selected]
    settings = {
        "root": str(bundle / "data"),
        "model": str(model),
        "config": cfg["runtime"],
        "cuda_dtype": "float16",
        "cuda_attention": "memory-efficient",
        "initial_state_hashes": cfg["initial_state_hashes"],
        "cpu2": cpu2,
        "fewshot": {
            "directory": str(bundle / "fewshot"),
            "original_manifest": str(bundle / "original.json"),
        },
    }
    meta = {
        "id": cfg["id"] + "-" + panel,
        "panel": panel,
        "samples": len(rows),
        "config": cfg["runtime"],
        "retrieval": cfg["retrieval"],
        "status": "running",
        "input_manifest_sha256": digest(bundle / "research-manifest.json"),
        "best_sha256": digest(bundle / "best.json"),
        "model_export_sha256": digest(bundle / "model-export.json"),
        "mode": "CPU2-no-model" if cpu2 else "Kaggle-T4-FP16-gold",
    }
    watchdog = HardWatchdog(PanelSample, settings)
    with RunStore(output, meta, selected, resume=False) as store:
        run_guarded_samples(
            rows, store, watchdog, output.with_suffix(".watchdog"), check_first=2
        )
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def append_result(path, record):
    """Idempotent run identity; never silently overwrite an earlier measurement."""
    path = Path(path)
    lock = path.parent / ".lockdir"
    lock.mkdir()
    try:
        previous = (
            [json.loads(line) for line in path.read_text().splitlines()]
            if path.exists()
            else []
        )
        matches = [row for row in previous if row["id"] == record["id"]]
        if matches:
            if len(matches) != 1 or matches[0] != record:
                raise ValueError("Run ID already has different evidence")
            return
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(
            "".join(
                json.dumps(row, ensure_ascii=False) + "\n"
                for row in [*previous, record]
            )
        )
        tmp.replace(path)
    finally:
        lock.rmdir()


def score(root, path, panel, ident, journal, *, control=None, reuse_best=False):
    ids = frozen_panels()[panel]
    by_id = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    rows = [by_id[sid] for sid in ids]
    if reuse_best:
        if panel != "A152":
            raise ValueError("Only the frozen A152 BEST artifact may be reused")
        best = json.loads(Path("research/lifemate/BEST.json").read_text())
        if path.with_suffix(".run.json") != Path(best["evidence"]["reference_run"]):
            raise ValueError("Not the selected BEST run")
        for name, expected in best["scores_kaggle"]["artifacts_sha256"].items():
            if digest(path.parent / name) != expected:
                raise ValueError("BEST artifact drift")
    metrics, summary = evaluate_artifact(root, rows, path)
    import numpy as np

    values = np.array([d["score_with_recorded_timeouts"] for d in metrics["details"]])
    rng = np.random.default_rng(15001)
    means = (
        rng.choice(values, size=(10000, len(values)), replace=True).mean(axis=1) * 100
    )
    paired = None
    if control is not None:
        baseline, _ = evaluate_artifact(root, rows, control)
        paired = source_pair(baseline, metrics)
    run = json.loads(path.with_suffix(".run.json").read_text())
    record = {
        "id": ident,
        "panel": panel,
        "config": run["config"],
        "hashes": {
            p.name: digest(p)
            for p in [
                path,
                path.with_suffix(".traces.jsonl"),
                path.with_suffix(".run.json"),
            ]
        },
        "score": summary["score"],
        "CI95": [float(v) for v in np.quantile(means, [0.025, 0.975])],
        "delta": paired,
        "empty": summary["empty"],
        "timeouts": summary["timeouts"],
        "P95": summary["p95_seconds"],
        "decision": "exact BEST reference reused"
        if reuse_best
        else "control measurement; no selection",
    }
    atomic_json(
        path.with_suffix(".v15-score.json"),
        {"summary": summary, "metrics": metrics, "journal": record},
    )
    append_result(journal, record)
    print(
        json.dumps(
            {
                k: record[k]
                for k in [
                    "id",
                    "panel",
                    "score",
                    "CI95",
                    "empty",
                    "timeouts",
                    "P95",
                    "decision",
                ]
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["infer", "cpu2", "score", "reuse-best"])
    parser.add_argument("--panel", choices=SIZES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--id")
    parser.add_argument(
        "--journal", type=Path, default=Path("outputs/handoff/v15/RESULTS.jsonl")
    )
    parser.add_argument("--control", type=Path)
    args = parser.parse_args()
    if args.action in ["infer", "cpu2"]:
        infer(
            args.bundle, args.model, args.panel, args.output, cpu2=args.action == "cpu2"
        )
    else:
        score(
            args.root,
            args.output,
            args.panel,
            args.id,
            args.journal,
            control=args.control,
            reuse_best=args.action == "reuse-best",
        )


if __name__ == "__main__":
    main()
