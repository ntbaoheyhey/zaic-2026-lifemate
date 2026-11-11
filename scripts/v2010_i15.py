"""Evaluate the retained I13 checkpoint without repeating its fifty gold runs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from lifemate.run_io import atomic_json

DIAGNOSTIC = "I15-I13"
PARENT = "v20-i13-lr-b-01"


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def selected_gold_ids(spec, full_ids):
    reuse = spec["gold_reuse"]
    ids = reuse["ids"]
    if (
        spec.get("diagnostic") != DIAGNOSTIC
        or spec.get("job") != PARENT
        or spec.get("checkpoint_complete") is not False
        or spec.get("adapter_directory") != "fit/adapter"
        or spec.get("checkpoint_record") != "fit/training.json"
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or reuse.get("source_job") != PARENT
        or not len(ids) == len(set(ids)) == 50
        or len(full_ids) != len(set(full_ids))
        or len(full_ids) != 150
        or not set(ids) <= set(full_ids)
        or any(
            re.fullmatch(r"[0-9a-f]{64}", reuse.get(key, "")) is None
            for key in ("predictions_sha256", "traces_sha256", "plan_sha256")
        )
    ):
        raise ValueError("I15 must reuse exactly fifty retained I13 gold predictions")
    return [sid for sid in full_ids if sid not in set(ids)]


def require_diagnostic(quality, spec):
    panels = quality["panels"]
    support = quality["pilot_support"]
    selected_gold_ids(spec, support["h150_ids"])
    if (
        quality.get("diagnostic") != DIAGNOSTIC
        or quality.get("status") != "I15_PASS"
        or quality.get("public_candidate") is not True
        or quality.get("g1_pass") is not False
        or quality.get("g3_recipe_eligible") is not False
        or quality.get("cap_pass") is not True
        or support.get("pilot_status") != "INCOMPLETE"
        or support.get("training_sources") != 1546
        or support.get("adapter_sha256") != spec["adapter_sha256"]
        or support.get("reuse") != spec["gold_reuse"]
        or set(panels) != {"H150", "A152"}
        or any(
            panel.get("complete") is not True
            or panel.get("execution_errors") != 0
            or not math.isfinite(panel["score"])
            or not minimum <= panel["score"] <= 100
            for panel, minimum in ((panels["H150"], 60), (panels["A152"], 34.393463))
        )
    ):
        raise ValueError(
            "I15 public requires full clean H150/A152 and no training pass"
        )


def score(plan_path, collected, parent_collected, bundle, root, output):
    from v20_score_g0 import collect_panel, rollout_metric
    from v20_score_g1 import measure_panels
    from v2010_g3 import checked_collection

    from lifemate.data import load_runtime, read_jsonl, tools_from_catalog

    plan_path, collected, parent_collected, bundle, root, output = map(
        Path, (plan_path, collected, parent_collected, bundle, root, output)
    )
    if output.exists():
        raise ValueError("Never repeat or overwrite an I15 verdict")
    plan = load(plan_path)
    spec_path = collected / "g1-spec.json"
    spec, provenance = load(spec_path), load(collected / "input-provenance.json")
    manifest = load(bundle / "manifest.json")
    ids = manifest["panels"]["H150"]
    new_ids = selected_gold_ids(spec, ids)
    collection = checked_collection(collected)
    checked_collection(parent_collected)
    old_predictions = parent_collected / "probe/h50.jsonl"
    reuse = spec["gold_reuse"]
    if (
        plan.get("diagnostic") != DIAGNOSTIC
        or plan.get("training") is not False
        or plan.get("parent_job") != PARENT
        or provenance["job"] != plan["job"]
        or provenance["parent_job"] != PARENT
        or provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
        or provenance["spec_sha256"] != sha(spec_path)
        or load(parent_collected / "input-provenance.json")["plan_sha256"]
        != reuse["plan_sha256"]
        or sha(old_predictions) != reuse["predictions_sha256"]
        or sha(old_predictions.with_suffix(".traces.jsonl")) != reuse["traces_sha256"]
        or load(parent_collected / "fit/training.json")["adapter_sha256"]
        != spec["adapter_sha256"]
    ):
        raise ValueError("I15 checkpoint, retained predictions or provenance changed")
    fresh = collect_panel([collected / "H150.jsonl"], new_ids)
    receipt = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    sidecar = load(collected / "H150.run.json")
    if (
        sidecar.get("spec_sha256") != sha(spec_path)
        or sidecar.get("fit_receipt") != receipt
        or sidecar.get("samples") != 100
        or any(
            row.get("fit_receipt") != receipt
            and not (row.get("execution_error") or row.get("timed_out"))
            for row in fresh["traces"].values()
        )
    ):
        raise ValueError("New I15 gold inference differs from the retained checkpoint")
    result = measure_panels(collected, bundle, root, spec_path, ("A152",))
    raw = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    result["panels"]["H150"] = rollout_metric(
        collect_panel([old_predictions, collected / "H150.jsonl"], ids),
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    wall = load(collected / "wall-result.json")
    costs = (collection["gpu_hours_actual"] * 3600, wall["elapsed_seconds"])
    if (
        collection["job"] != plan["job"]
        or wall["hard_budget_seconds"] != plan["hard_wall_seconds"]
        or any(not math.isfinite(v) or v < 0 for v in costs)
    ):
        raise ValueError("I15 collection or measured budget changed")
    cap_pass = max(costs) <= min(10800, plan["hard_wall_seconds"])
    result.update(
        job=plan["job"],
        diagnostic=DIAGNOSTIC,
        status="I15_PASS",
        public_candidate=True,
        g1_pass=False,
        g3_recipe_eligible=False,
        promotion=False,
        training=False,
        cap_pass=cap_pass,
        gpu_hours_actual=collection["gpu_hours_actual"],
        plan_sha256=sha(plan_path),
        pilot_support={
            "pilot_status": "INCOMPLETE",
            "training_sources": 1546,
            "adapter_sha256": spec["adapter_sha256"],
            "reuse": reuse,
            "h150_ids": ids,
        },
    )
    try:
        require_diagnostic(result, spec)
    except ValueError:
        result.update(status="I15_FAIL", public_candidate=False)
    if not cap_pass:
        result.update(status="BUDGET_STOP", public_candidate=False)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "plan-path",
        "collected",
        "parent-collected",
        "bundle",
        "root",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    result = score(**vars(parser.parse_args()))
    print(json.dumps({k: result[k] for k in ("job", "status", "public_candidate")}))


if __name__ == "__main__":
    main()
