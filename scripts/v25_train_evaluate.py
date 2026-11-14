"""Label-free card checkpoint panels; score their trajectories on the Mac."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def panel_rows(config, panel):
    from v20_g1_evaluate import evaluation_rows, sha, verify_files
    from v22_evaluate import selected_ids

    from lifemate.data import read_jsonl

    if panel == "SYNTH_HOLD":
        bundle = Path(config["synth_hold_bundle"])
        if sha(bundle / "manifest.json") != config["synth_hold_manifest_sha256"]:
            raise ValueError("SYNTH_HOLD manifest changed")
        manifest = json.loads((bundle / "manifest.json").read_text())
        verify_files(bundle, manifest["files_sha256"])
        rows = read_jsonl(bundle / "gold.jsonl")
        ids = manifest["ids"]
        if not manifest.get("invented_fixtures_only") or len(ids) != 100:
            raise ValueError("Require the fixed invented hold panel")
    else:
        bundle = Path(config["evaluation_bundle"])
        mode = "audio" if panel == "A152" else "gold"
        rows, manifest = evaluation_rows(bundle, mode, config["evaluation_spec"])
        ids = selected_ids(config, panel, manifest)
    if (bundle / "scoring.jsonl").exists() or any(
        "scoring" in name for name in manifest["files_sha256"]
    ):
        raise ValueError("Evaluation labels must remain on the Mac")
    allowed = {"id", "context", "history", "audio" if panel == "A152" else "audio_text"}
    if any(set(row) - allowed for row in rows):
        raise ValueError("Nonvisible field in inference inputs")
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows) or len(set(ids)) != len(ids):
        raise ValueError("Duplicate evaluation source")
    return bundle, [indexed[sid] for sid in ids], manifest


def evaluate(config, checkpoint, panel, cards, destination):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import G1GoldSample
    from v21_offline_guard import install
    from v22_asr_task_eval import PairedASRSample
    from v22_evaluate import checkpoint_spec

    from lifemate.run_io import RunStore

    install()
    bundle, rows, manifest = panel_rows(config, panel)
    spec = config.get("fixed_fit_spec") or checkpoint_spec(config, checkpoint)
    runtime = runtime_config(
        {**spec["controller"], "timeout": 50}, measurement_budget=True
    )
    if cards == "on":
        runtime["tool_cards"] = config["tool_cards"]
    settings = {
        "root": str(bundle / "data"),
        "split": "train",
        "model": config["base"],
        "training": str(checkpoint),
        "fit_spec": spec,
        "config": runtime,
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
    }
    if panel == "A152":
        settings.update(asr_model=config["asr_model"], asr_kind=config["asr_kind"])
    watchdog = HardWatchdog(
        PairedASRSample if panel == "A152" else G1GoldSample,
        settings,
        startup=600,
        seconds=50,
        measurement_budget=True,
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with RunStore(
        destination,
        {
            "panel": panel,
            "cards": cards,
            "status": "running",
            "watchdog_seconds": 50,
            "evaluation_labels_uploaded": False,
            "checkpoint": checkpoint.name,
        },
        [row["id"] for row in rows],
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, destination.with_suffix(".attempts"))
        store.update_metadata({"status": "complete"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("config", "checkpoint", "destination"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--panel", choices=("A152", "H20", "SYNTH_HOLD"), required=True)
    parser.add_argument("--cards", choices=("on", "off"), required=True)
    args = vars(parser.parse_args())
    args["config"] = json.loads(args["config"].read_text())
    evaluate(**args)


if __name__ == "__main__":
    main()
