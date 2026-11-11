"""Measure retained MMR demonstrations against the existing I13 H50 control."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from p11_mmr_quota import MMRQuotaBank
from v208_cache_probe import MergedCachedProbeSample

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


def validate_inputs(config, evaluation, rows, bank):
    ids = evaluation["panels"]["h50"]
    control = config["control_controller"]
    if (
        config.get("initiative") != "I19"
        or config.get("authorization") != "USER PRE-APPROVED v20.6"
        or config.get("training") is not False
        or len(ids) != 50
        or len(set(ids)) != 50
        or ids != config["sample_ids"]
        or [r["id"] for r in rows] != ids
        or not set(ids) <= set(config["excluded_ancestry"])
        or any(set(r) - {"id", "context", "history", "audio_text"} for r in rows)
    ):
        raise ValueError("I19 requires exactly the retained clean visible H50")
    if any(
        control.get(k) != v
        for k, v in {
            "controller": "native",
            "timeout": 30,
            "max_tokens": 256,
            "context_limit": 16384,
            "fewshot_token_budget": 0,
        }.items()
    ) or config["controller"] != {**control, "fewshot_token_budget": 2048}:
        raise ValueError("Only the retained demonstration budget may change")
    if (
        bank.pin != config["bank_pins"]
        or len(bank.examples) != 530
        or {r["id"] for r in bank.examples} & set(config["excluded_ancestry"])
    ):
        raise ValueError("Changed bank or held-out ancestry in demonstrations")
    return ids


class DemonstrationSample(MergedCachedProbeSample):
    def __init__(self, settings):
        super().__init__(settings)
        spec = settings["demonstrations"]
        bank = MMRQuotaBank(spec["directory"], spec["original_manifest"])
        if bank.pin != spec["pins"]:
            raise ValueError("The retained MMR bank changed during startup")
        self.config["fewshot_bank"] = bank


def evaluate(bundle, base, adapter, output):
    from submission_runtime import HardWatchdog, run_guarded_samples

    config = json.loads((bundle / "config.json").read_text())
    evaluation = json.loads((bundle / "evaluation/config.json").read_text())
    rows = read_jsonl(bundle / "evaluation/data/train/train.jsonl")
    bank = MMRQuotaBank(bundle / "fewshot", bundle / "train-membership.json")
    ids = validate_inputs(config, evaluation, rows, bank)
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(bundle / "evaluation/data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": config["controller"],
        "initial_state_hashes": evaluation["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "merge": True,
        "startup_receipt": str(output / "startup.jsonl"),
        "demonstrations": {
            "directory": str(bundle / "fewshot"),
            "original_manifest": str(bundle / "train-membership.json"),
            "pins": bank.pin,
        },
    }
    watchdog = HardWatchdog(DemonstrationSample, settings, startup=600)
    try:
        with RunStore(
            output / "h50.jsonl",
            {"panel": "h50", "initiative": "I19", "status": "running"},
            ids,
            resume=False,
        ) as store:
            run_guarded_samples(rows, store, watchdog, output / "h50-attempts")
            store.update_metadata({"status": "complete", "bank_pins": bank.pin})
    finally:
        watchdog.close()
    atomic_json(
        output / "report.json",
        {
            "status": "AWAIT_LOCAL_PAIRED_H50_SCORE",
            "samples": 50,
            "inference_transform": "untied-merge-cache-i10",
            "training": False,
            "promotion": False,
        },
    )


def verdict(candidate, control, hours, seconds):
    if not control["complete"] or control["execution_errors"]:
        raise ValueError("Require the complete retained no-demo control")
    if any(not math.isfinite(v) or v < 0 for v in (hours, seconds)):
        raise ValueError("Invalid measured charge")
    cap_pass = hours <= 1 and seconds <= 3600
    complete = candidate["complete"]
    passed = (
        complete
        and cap_pass
        and math.isfinite(candidate["score"])
        and candidate["score"] >= control["score"] + 3
        and candidate["execution_errors"] == 0
        and candidate["timeouts"] <= control["timeouts"]
    )
    keys = ("complete", "score", "timeouts", "execution_errors")
    return {
        "status": "PASS_I19_PILOT"
        if passed
        else "FAIL_I19_PILOT"
        if complete
        else "INCOMPLETE",
        "h50": {k: candidate[k] for k in keys},
        "control_h50": {k: control[k] for k in keys},
        "cap_pass": cap_pass,
        "gpu_hours_actual": hours,
        "wall_seconds": seconds,
        "full_heldout_evaluation_eligible": passed,
        "g1_pass": False,
        "g3_recipe_eligible": False,
        "promotion": False,
    }


def score(repo, plan_path, collected, root, output):
    from v20_score_g0 import collect_panel, encoded_json, rollout_metric, sha

    from lifemate.data import load_runtime, tools_from_catalog

    repo, plan_path, collected, root, output = map(
        Path, (repo, plan_path, collected, root, output)
    )
    if output.exists():
        raise ValueError("Never repeat or overwrite the measured I19 pilot")
    load = lambda p: json.loads(Path(p).read_text())
    plan = load(plan_path)
    config = encoded_json(plan, "bundle/config.json")
    provenance = load(collected / "input-provenance.json")
    if (
        plan.get("initiative") != "I19"
        or plan["hard_wall_seconds"] != 3600
        or provenance["plan_sha256"] != sha(plan_path)
        or provenance["job"] != plan["job"]
        or provenance["file_pins"] != plan["pins"]
        or provenance["base_pins"] != plan["base_pins"]
        or provenance["adapter_sha256"] != plan["adapter_sha256"]
        or provenance["optimizer_updates"] != 0
    ):
        raise ValueError("I19 output differs from the sealed inference plan")
    for name, pin in config["control_file_pins"].items():
        if sha(repo / name) != pin:
            raise ValueError("Retained control evidence changed")
    parent = load(repo / "outputs/handoff/v20/i13-lr-b-01-verdict/report.json")
    if parent["job"] != plan["parent_job"] or parent["status"] != "INCOMPLETE":
        raise ValueError("Do not reclassify the retained I13 pilot")
    ids = encoded_json(plan, "bundle/evaluation/config.json")["panels"]["h50"]
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    quality = rollout_metric(
        collect_panel([collected / "probe/h50.jsonl"], ids),
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    collection = load(collected / "collection.json")
    for name, pin in collection["files_sha256"].items():
        if sha(collected / name) != pin:
            raise ValueError("Collected evidence changed")
    wall = load(collected / "wall-result.json")
    if collection["job"] != plan["job"] or wall["hard_budget_seconds"] != 3600:
        raise ValueError("I19 collection or outer cap changed")
    report = verdict(
        quality, parent["h50"], collection["gpu_hours_actual"], wall["elapsed_seconds"]
    )
    report.update(job=plan["job"], plan_sha256=sha(plan_path), control_reused=True)
    output.mkdir(parents=True)
    atomic_json(output / "h50.json", quality)
    atomic_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
