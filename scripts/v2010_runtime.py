"""Run one guarded segment; all held-out scoring stays on the Mac."""

import argparse
import json
import sys
import time
from pathlib import Path

from v2010_stable import budget, evaluation_reserve, fingerprint, recipe, sha

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


def locate_parent(input_root, contract, config, *, flat_destination=None):
    if config.get("variant") == "G3" and contract["next_position"]["epoch"] >= 1:
        raise ValueError("The full G3 epoch must not run again")
    if contract["next_position"]["epoch"] >= 1 and (
        contract.get("epoch_one_gate") != "CONTINUE"
        or len(contract.get("epoch_gate_sha256", "")) != 64
    ):
        raise ValueError("Epoch two requires its full local held-out gate")
    if config["hard_wall_seconds"] > contract["remaining_seconds"] or config[
        "hard_wall_seconds"
    ] + contract["charged_seconds"] > budget(config) - evaluation_reserve(config):
        raise ValueError("Continuation exceeds the cumulative arm cap")
    matches = []
    for record in Path(input_root).rglob("resume-receipt.json"):
        if sha(record) == contract["receipt_sha256"]:
            matches.append(record.parent)
    if len(matches) != 1 or contract["guard_status"] != "CONTINUE":
        raise ValueError("Require one locally approved retained parent")
    parent = matches[0]
    receipt = json.loads((parent / "resume-receipt.json").read_text())
    if receipt["fingerprint"] != fingerprint(config):
        raise ValueError("Parent recipe or source coverage changed")
    if receipt["next_position"] != contract["next_position"]:
        raise ValueError("Parent training cursor changed")
    files = receipt["files_sha256"]
    flattened = any(not (parent / name).is_file() for name in files)
    if flattened and (
        flat_destination is None
        or len({Path(name).name for name in files}) != len(files)
        or "resume-receipt.json" in {Path(name).name for name in files}
    ):
        raise ValueError("Cannot safely restore flattened continuation files")
    sources = {}
    for name, expected in files.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Retained file escapes the checkpoint")
        path = (parent / name).resolve()
        if flattened and not path.is_file():
            path = (parent / Path(name).name).resolve()
        if not path.is_relative_to(parent.resolve()) or sha(path) != expected:
            raise ValueError("Retained optimizer or adapter changed")
        sources[name] = path
    if flattened:
        import shutil

        destination = Path(flat_destination).resolve()
        if destination.is_relative_to(Path(input_root).resolve()):
            raise ValueError("Restore outside immutable checkpoint inputs")
        destination.mkdir(parents=True, exist_ok=False)
        sources["resume-receipt.json"] = parent / "resume-receipt.json"
        for name, source in sources.items():
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            expected = files.get(name, contract["receipt_sha256"])
            if sha(target) != expected:
                raise ValueError("Checkpoint changed during restoration")
        return destination
    return parent


def run(stage, work, plan, deadline, env):
    from v208_fit import bounded

    bundle = stage / "bundle"
    cfg = json.loads((bundle / "config.json").read_text())
    recipe(cfg, read_jsonl(bundle / "training.jsonl"))
    if plan.get("probe_recovery"):
        from v21_probe_recovery import run

        return run(stage, work, plan, deadline, env)
    if "continuation" in plan:
        cfg["resume_directory"] = str(
            locate_parent(
                "/kaggle/input",
                plan["continuation"],
                cfg,
                flat_destination=stage / "resumed-training",
            )
        )
    elif cfg.get("variant") == "G3" and cfg.get("authorization") != "USER-APPROVED v21":
        from v208_g1_eval_worker import locate_training

        spec = cfg["g1_support"]["spec"]
        training = locate_training(
            "/kaggle/input", spec, flat_destination=stage / "warm-start"
        )
        cfg["warm_start_directory"] = str(training / spec["adapter_directory"])
    elif cfg.get("authorization") == "USER-APPROVED v21":
        from v208_g1_eval_worker import locate_training

        spec = cfg["warm_start_spec"]
        training = locate_training(
            "/kaggle/input", spec, flat_destination=stage / "warm-start"
        )
        cfg["warm_start_directory"] = str(training / spec["adapter_directory"])
    elif cfg.get("initiative") == "I18":
        from v208_g1_eval_worker import locate_training
        from v2010_tail import validate_parent

        spec = cfg["warm_start_spec"]
        training = locate_training(
            "/kaggle/input", spec, flat_destination=stage / "warm-start"
        )
        validate_parent(
            cfg, json.loads((training / spec["checkpoint_record"]).read_text())
        )
        cfg["warm_start_directory"] = str(training / spec["adapter_directory"])
    (bundle / "config.json").write_text(json.dumps(cfg))
    env = dict(
        env,
        CUDA_VISIBLE_DEVICES="0",
        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
    )
    probe_reserve = 2100 if cfg.get("fit_arm") == "R1" else 1500
    seconds = min(plan["training_seconds"], deadline - time.monotonic() - probe_reserve)
    if seconds < 180:
        raise TimeoutError("Setup consumed the segment budget")
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v20_g0_cuda.py"),
            "train",
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--output",
            str(work / "fit"),
            "--seconds",
            str(seconds),
        ],
        work / "training.log",
        env,
        deadline - probe_reserve + 300,
    )
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v2010_runtime.py"),
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--adapter",
            str(work / "fit/adapter"),
            "--output",
            str(work / "probe"),
        ],
        work / "probe.log",
        env,
        deadline,
    )
    atomic_json(
        work / "await-local-guard.json",
        {
            "status": "AWAIT_LOCAL_GUARD",
            "sources_maximum": 800,
            "probe_samples": 20,
            "labels_uploaded": False,
            "automatic_continuation": False,
        },
    )


def evaluate(bundle, base, adapter, output):
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v208_cache_probe import MergedCachedProbeSample

    config = json.loads((bundle / "config.json").read_text())
    recipe(config, read_jsonl(bundle / "training.jsonl"))
    evaluation = bundle / "evaluation"
    ec = json.loads((evaluation / "config.json").read_text())
    ids = ec["panels"]["h20"]
    probe_scope = (
        config["probe_ids"]
        if config.get("variant") == "G3"
        else config["excluded_ancestry"]
    )
    if len(ids) != len(set(ids)) or len(ids) != 20 or not set(ids) <= set(probe_scope):
        raise ValueError("Require20 fixed H50 probe sources in the registered scope")
    indexed = {r["id"]: r for r in read_jsonl(evaluation / "data/train/train.jsonl")}
    recovery = bundle / "probe-recovery.json"
    if recovery.exists():
        from v21_probe_recovery import pending_ids

        ids = pending_ids(json.loads(recovery.read_text()), ids)
    rows = [indexed[sid] for sid in ids]
    if any(set(r) - {"id", "context", "history", "audio_text"} for r in rows):
        raise ValueError("Probe contains nonvisible fields")
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(evaluation / "data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": config["controller"],
        "initial_state_hashes": ec["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "merge": True,
        "startup_receipt": str(output / "startup.jsonl"),
    }
    if config.get("authorization") == "USER-APPROVED v21":
        from v21_probe_recovery import ReapingProbeWatchdog

        watchdog = ReapingProbeWatchdog(MergedCachedProbeSample, settings, startup=600)
    else:
        watchdog = HardWatchdog(MergedCachedProbeSample, settings, startup=600)
    try:
        panels = [("h20", rows, ids)]
        if "asr20" in ec["panels"]:
            asr_ids = ec["panels"]["asr20"]
            asr_rows = read_jsonl(evaluation / "asr20.jsonl")
            if (
                config.get("fit_arm") != "R1"
                or len(asr_ids) != 20
                or len(set(asr_ids)) != 20
                or not set(asr_ids) <= set(config["heldout_panels"]["A152"])
                or [row["id"] for row in asr_rows] != asr_ids
                or any(
                    set(row) != {"id", "context", "history", "audio_text"}
                    for row in asr_rows
                )
            ):
                raise ValueError("Invalid fixed cached ASR2 probe")
            panels.append(("asr20", asr_rows, asr_ids))
        for name, panel_rows, panel_ids in panels:
            with RunStore(
                output / (name + ".jsonl"),
                {"panel": name, "status": "running"},
                panel_ids,
                resume=False,
            ) as store:
                run_guarded_samples(
                    panel_rows, store, watchdog, output / (name + "-attempts")
                )
                store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
