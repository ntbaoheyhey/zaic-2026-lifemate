"""Verify original or continued B reports before scoring a frozen training gate."""

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from v15_train_core import advance, schedule, validate_epoch_gate, validate_progress


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(Path(path).read_text())


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def verify(job, reports, template=None, parent_progress=None):
    template = template or job
    cfg = load(template / "payload-config.json")
    manifest_path = template / "payload-research-manifest.json"
    manifest = load(manifest_path)
    bundle_sha = sha(manifest_path)
    require(
        sha(template / "payload-config.json")
        == manifest["files_sha256"]["config.json"],
        "Frozen config differs from launch manifest",
    )
    receipt = load(reports / "collection.json")
    require(
        receipt["job"] == job.name and receipt["notebook_version"] == 1,
        "Wrong job or notebook version",
    )
    require(receipt["observed_remote_status"] == "COMPLETE", "Notebook is not complete")
    index = {r["path"]: r for r in receipt["files"]}
    require(len(index) == len(receipt["files"]), "Duplicate collection entries")

    def checked(name, parse=True):
        require(name in index, "Missing collected file: " + name)
        path = reports / name
        require(path.resolve().is_relative_to(reports.resolve()), "Unsafe report path")
        require(
            path.stat().st_size == index[name]["bytes"]
            and sha(path) == index[name]["sha256"],
            "Collected bytes changed: " + name,
        )
        return load(path) if parse else path

    run = checked("training/run.json")
    provenance = run["provenance"]
    require(
        provenance["bundle_sha256"] == bundle_sha and provenance["config"] == cfg,
        "Training bundle/config provenance mismatch",
    )
    initial = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
    through_epoch = 1
    if template != job:
        require(parent_progress is not None, "Continuation requires parent progress")
        preflight = load(job / "preflight.json")
        parent = load(parent_progress)
        resume = checked("resume.json")
        require(
            preflight["job"] == job.name
            and preflight["bundle_sha256"] == bundle_sha
            and sha(job / "kernel/notebook.ipynb") == preflight["notebook_sha256"],
            "Continuation launch provenance mismatch",
        )
        require(
            sha(parent_progress) == preflight["parent_progress_sha256"]
            and parent["provenance"] == provenance
            and parent["progress"] == preflight["progress"]
            and parent["files_sha256"] == preflight["checkpoint_files_sha256"],
            "Parent checkpoint differs from launched continuation",
        )
        require(
            resume["parent_job"] == preflight["parent_job"]
            and resume["parent_version"] == preflight["parent_version"] == 1
            and resume["parent_progress_sha256"] == sha(parent_progress)
            and resume["progress"] == parent["progress"]
            and resume["remote_weights_verified"] is True,
            "Remote resume evidence mismatch",
        )
        initial = dict(parent["progress"])
        through_epoch = preflight["through_epoch"]
        require(through_epoch in (1, 2), "Unsupported training epoch")
        require(
            initial["epoch"] < through_epoch, "Parent already completed target epoch"
        )
        if through_epoch == 2:
            gate = preflight.get("epoch_gate") or {}
            validate_epoch_gate(gate, cfg, bundle_sha)
            require(initial["epoch"] == 1, "Epoch 1 must finish before epoch 2")
            if initial["cursor"] == 0:
                require(
                    gate["epoch_checkpoint_sha256"] == sha(parent_progress),
                    "Fit gate belongs to another epoch-one checkpoint",
                )
    else:
        require(parent_progress is None, "Unexpected parent for original job")
        require("resume.json" not in index, "Resume requires explicit template")
    validate_progress(
        initial, cfg["expected_pairs"], cfg["accumulation"], cfg["epochs"]
    )
    require(provenance["model"] == cfg["model"], "Base revision mismatch")
    require(
        all(
            provenance["versions"][k].split("+")[0] == v
            for k, v in cfg["versions"].items()
        ),
        "Training dependency drift",
    )
    require(
        provenance["base_sha256"]
        and all(valid_sha(s) for s in provenance["base_sha256"].values()),
        "Missing base-file hashes",
    )
    require(
        run["base_parameters"] == cfg["expected_base_parameters"]
        and run["adapter_parameters"] == cfg["expected_adapter_parameters"]
        and len(run["modules"]) == cfg["expected_modules"]
        and len(set(run["modules"])) == len(run["modules"]),
        "Training model size mismatch",
    )
    require(
        run["status"] in {"time-boundary", "epoch-complete"},
        "Training has no accepted completion/boundary",
    )
    name = run["checkpoint"]
    require(re.fullmatch(r"checkpoint-\d{6}-\d{6}", name), "Unsafe checkpoint name")
    checkpoint_name = "training/" + name + "/progress.json"
    checkpoint = checked(checkpoint_name)
    progress = checkpoint["progress"]
    require(
        name
        == f"checkpoint-{progress['optimizer_updates']:06d}-{progress['attempts']:06d}",
        "Checkpoint name and optimizer boundary disagree",
    )
    require(
        checkpoint["provenance"] == provenance and progress == run["progress"],
        "Run/checkpoint provenance or progress mismatch",
    )
    validate_progress(
        progress, cfg["expected_pairs"], cfg["accumulation"], cfg["epochs"]
    )
    require(
        progress["optimizer_updates"] > initial["optimizer_updates"]
        and initial["epoch"] <= progress["epoch"] <= through_epoch,
        "Expected successful work after the parent boundary",
    )
    require(
        set(checkpoint["files_sha256"])
        == {"adapter_config.json", "adapter_model.safetensors", "training.pt"}
        and all(valid_sha(s) for s in checkpoint["files_sha256"].values()),
        "Incomplete optimizer/adapter checkpoint manifest",
    )
    adapter = checked("training/" + name + "/adapter_config.json", parse=False)
    require(
        sha(adapter) == checkpoint["files_sha256"]["adapter_config.json"],
        "Adapter config mismatch",
    )
    smoke = checked("training/gradient-preflight.json")
    payload_report = load(template / "payload-report.json")
    require(
        smoke["finite_gradients"] is True
        and math.isfinite(smoke["loss"])
        and smoke["tokens"] == payload_report["max_tokens"]
        and smoke["adapter_tensors"] == 2 * cfg["expected_modules"],
        "Longest-sequence gradient smoke failed",
    )
    events_path = checked("training/updates.jsonl", parse=False)
    events = [json.loads(line) for line in events_path.read_text().splitlines()]
    state = dict(initial)
    times = []
    peaks = list(smoke["peak_gib"])
    total = math.ceil(cfg["expected_pairs"] / cfg["accumulation"]) * cfg["epochs"]
    for event in events:
        expected_lr = schedule(
            state["optimizer_updates"], total, cfg["learning_rate"], cfg["warmup_ratio"]
        )
        require(
            math.isclose(event["lr"], expected_lr, rel_tol=1e-10),
            "Global learning-rate schedule mismatch",
        )
        end = min(state["cursor"] + cfg["accumulation"], cfg["expected_pairs"])
        state = advance(state, end, cfg["expected_pairs"], event["skipped"])
        require(
            all(event[k] == v for k, v in state.items()), "Update progress mismatch"
        )
        require(
            math.isfinite(event["seconds"]) and event["seconds"] > 0,
            "Invalid measured update duration",
        )
        require(
            len(event["peak_gib"]) == 2
            and all(math.isfinite(x) and x > 0 for x in event["peak_gib"]),
            "Invalid allocated memory measurement",
        )
        times.append(event["seconds"])
        peaks = [max(a, b) for a, b in zip(peaks, event["peak_gib"])]
    require(state == progress and times, "Update history does not reach checkpoint")
    result = {
        "job": job.name,
        "train_id": cfg["id"],
        "bundle_sha256": bundle_sha,
        "training_status": run["status"],
        "initial_progress": initial,
        "through_epoch": through_epoch,
        "progress": progress,
        "epoch_checkpoint_sha256": sha(reports / checkpoint_name),
        "finite_gradient_preflight": True,
        "runtime": {
            "attempts": len(events),
            "overflows": sum(e["skipped"] for e in events),
            "update_seconds_sum": sum(times),
            "update_seconds_median": statistics.median(times),
            "peak_allocated_gib": peaks,
            "peak_reserved_gib": None,
            "run_elapsed_seconds": run["elapsed_seconds"],
        },
        "weights_downloaded": False,
        "limitation": "Local metadata/hash chain only; weight-byte validation ran on Kaggle.",
        "panels": {},
        "ready_to_score": False,
    }
    if run["status"] == "time-boundary":
        require(
            progress["epoch"] < through_epoch,
            "Unexpected completed epoch at time boundary",
        )
        result["decision"] = (
            f"Resume exact state through epoch {through_epoch}; no new quality decision yet"
        )
        return result
    require(
        progress["epoch"] == through_epoch and progress["cursor"] == 0,
        "Partial epoch cannot be scored for the fit gate",
    )
    exported = checked("epoch-fp16/run.json")
    require(
        exported["status"] == "export-complete"
        and exported["epoch"] == through_epoch
        and exported["train_id"] == cfg["id"]
        and exported["retrieval"] == cfg["retrieval"]
        and exported["bundle_sha256"] == bundle_sha
        and exported["epoch_checkpoint_sha256"] == result["epoch_checkpoint_sha256"]
        and exported["base_model"] == cfg["model"]["repo_id"]
        and exported["base_revision"] == cfg["model"]["revision"],
        "Export provenance mismatch",
    )
    require(
        exported["merged_layers_verified"] == cfg["expected_modules"]
        and len(exported["merged_layer_sha256"]) == cfg["expected_modules"],
        "Incomplete LoRA merge checks",
    )
    require(
        0 < exported["saved_tensor_elements"] < 5_000_000_000
        and exported["combined_with_declared_asr"]
        == exported["saved_tensor_elements"] + cfg["asr_declared_parameters"]
        and exported["combined_with_declared_asr"] < 6_000_000_000,
        "Export exceeds model-size limits",
    )
    for panel, ids in cfg["evaluation"]["panels"].items():
        meta = checked(panel + ".run.json")
        require(
            meta["status"] == "complete"
            and meta["panel"] == panel
            and meta["samples"] == len(ids)
            and meta["config"] == cfg["evaluation"]["runtime"]
            and meta["retrieval"] == cfg["retrieval"]
            and meta["epoch"] == through_epoch
            and meta["input_manifest_sha256"] == bundle_sha
            and meta["model_export_sha256"] == sha(reports / "epoch-fp16/run.json")
            and meta["mode"] == "Kaggle-T4-FP16-gold",
            "Panel metadata drift: " + panel,
        )
        hashes = {}
        for suffix in (".jsonl", ".traces.jsonl"):
            path = checked(panel + suffix, parse=False)
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            require(
                [r["id"] for r in rows] == ids, "Incomplete/reordered panel: " + panel
            )
            hashes[path.name] = sha(path)
        hashes[panel + ".run.json"] = sha(reports / (panel + ".run.json"))
        result["panels"][panel] = {"samples": len(ids), "hashes": hashes}
    result["ready_to_score"] = True
    result["decision"] = (
        "Score locally against frozen A0; no epoch-2 or BEST approval yet"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--template", type=Path)
    parser.add_argument("--parent-progress", type=Path)
    args = parser.parse_args()
    verified = verify(args.job, args.reports, args.template, args.parent_progress)
    destination = args.reports / "provenance-verification.json"
    text = json.dumps(verified, indent=2) + "\n"
    if destination.exists() and destination.read_text() != text:
        raise ValueError("Existing verification differs; preserve original evidence")
    destination.write_text(text)
    print(json.dumps(verified))
