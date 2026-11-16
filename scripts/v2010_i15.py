"""Evaluate registered retained checkpoints without repeating their gold runs."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
from pathlib import Path

from lifemate.run_io import atomic_json

DIAGNOSTIC = "I15-I13"
PARENT = "v20-i13-lr-b-01"
REGISTRATIONS = {
    DIAGNOSTIC: {
        "parent": PARENT,
        "count": 50,
        "probe": "h50",
        "cap": 10800,
        "sources": 1546,
        "pilot_status": "INCOMPLETE",
        "pass": "I15_PASS",
        "fail": "I15_FAIL",
    },
    "I22-I18": {
        "parent": "v20-i18-seg01",
        "count": 20,
        "probe": "h20",
        "cap": 9000,
        "sources": 240,
        "pilot_status": "STOP",
        "pass": "I22_PASS",
        "fail": "I22_FAIL",
    },
}


def registration(spec):
    if spec.get("diagnostic") not in REGISTRATIONS:
        raise ValueError("Unknown retained-checkpoint diagnostic")
    return REGISTRATIONS[spec["diagnostic"]]


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def selected_gold_ids(spec, full_ids):
    registered = registration(spec)
    reuse = spec["gold_reuse"]
    ids = reuse["ids"]
    if (
        spec.get("job") != registered["parent"]
        or spec.get("checkpoint_complete") is not False
        or spec.get("adapter_directory") != "fit/adapter"
        or spec.get("checkpoint_record") != "fit/training.json"
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or reuse.get("source_job") != registered["parent"]
        or not len(ids) == len(set(ids)) == registered["count"]
        or len(full_ids) != len(set(full_ids))
        or len(full_ids) != 150
        or not set(ids) <= set(full_ids)
        or any(
            re.fullmatch(r"[0-9a-f]{64}", reuse.get(key, "")) is None
            for key in ("predictions_sha256", "traces_sha256", "plan_sha256")
        )
    ):
        raise ValueError("Require the registered retained gold predictions")
    if spec["diagnostic"] == "I22-I18" and (
        spec.get("training_guard_status") != "STOP"
        or spec.get("training_continuation_eligible") is not False
        or reuse.get("adapter_sha256") != spec.get("adapter_sha256")
        or any(
            re.fullmatch(r"[0-9a-f]{64}", reuse.get(key, "")) is None
            for key in ("run_sha256", "guard_sha256", "receipt_sha256")
        )
    ):
        raise ValueError("I22 must preserve the stopped training boundary")
    return [sid for sid in full_ids if sid not in set(ids)]


def require_diagnostic(quality, spec):
    registered = registration(spec)
    panels = quality["panels"]
    support = quality["pilot_support"]
    selected_gold_ids(spec, support["h150_ids"])
    if (
        quality.get("diagnostic") != spec["diagnostic"]
        or quality.get("status") != registered["pass"]
        or quality.get("public_candidate") is not True
        or quality.get("g1_pass") is not False
        or quality.get("g3_recipe_eligible") is not False
        or quality.get("cap_pass") is not True
        or support.get("pilot_status") != registered["pilot_status"]
        or support.get("training_sources") != registered["sources"]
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
            "Retained public requires full clean H150/A152 and no training pass"
        )


def stopped_guard_contract(parent_plan, collected, guard, bundle, spec):
    """Bind I22 to the measured STOP; this never authorizes a training resume."""
    from v20_score_g0 import collect_panel, encoded_json
    from v2010_g3 import checked_collection

    from lifemate.data import read_jsonl

    parent_plan, collected, guard, bundle = map(
        Path, (parent_plan, collected, guard, bundle)
    )
    plan, boundary = load(parent_plan), load(guard / "report.json")
    checked_collection(collected)
    provenance = load(collected / "input-provenance.json")
    config = encoded_json(plan, "bundle/config.json")
    evaluation = encoded_json(plan, "bundle/evaluation/config.json")
    manifest = load(bundle / "manifest.json")
    ids = evaluation["panels"]["h20"]
    if (
        spec.get("diagnostic") != "I22-I18"
        or plan["job"] != REGISTRATIONS["I22-I18"]["parent"]
        or boundary.get("job") != plan["job"]
        or boundary.get("arm") != "I18"
        or boundary.get("guard_status") != "STOP"
        or boundary.get("epoch_complete") is not False
        or boundary.get("continuation_eligible") is not False
        or boundary.get("g1_pass") is not False
        or boundary.get("sources_seen") != 240
        or boundary.get("probe_scope") != "clean_heldout"
        or boundary["plan_sha256"] != sha(parent_plan)
        or boundary["quality_sha256"] != sha(guard / "h20.json")
        or boundary["receipt_sha256"] != sha(collected / "fit/resume-receipt.json")
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != plan["pins"]
        or provenance["base_pins"] != spec["base_sha256"]
        or config["controller"] != spec["controller"]
        or load(collected / "fit/training.json")["adapter_sha256"]
        != spec["adapter_sha256"]
    ):
        raise ValueError("I22 stopped checkpoint or inference contract changed")
    old = {
        row["id"]: row
        for row in map(
            json.loads,
            base64.b64decode(
                plan["files"]["bundle/evaluation/data/train/train.jsonl"]
            ).splitlines(),
        )
    }
    new = {row["id"]: row for row in read_jsonl(bundle / "gold.jsonl")}
    if any(
        old[sid] != new[sid]
        or evaluation["initial_state_hashes"][sid]
        != manifest["initial_state_hashes"][sid]
        for sid in ids
    ):
        raise ValueError("Retained I22 and H150 visible inputs differ")
    predictions = collected / "probe/h20.jsonl"
    panel = collect_panel([predictions], ids)
    if set(panel["predictions"]) != set(ids) or set(panel["traces"]) != set(ids):
        raise ValueError("Incomplete retained I22 outputs")
    reuse = {
        "source_job": plan["job"],
        "ids": ids,
        "adapter_sha256": spec["adapter_sha256"],
        "predictions_sha256": sha(predictions),
        "traces_sha256": sha(predictions.with_suffix(".traces.jsonl")),
        "run_sha256": sha(predictions.with_suffix(".run.json")),
        "plan_sha256": sha(parent_plan),
        "guard_sha256": sha(guard / "report.json"),
        "receipt_sha256": sha(collected / "fit/resume-receipt.json"),
    }
    selected_gold_ids(spec | {"gold_reuse": reuse}, manifest["panels"]["H150"])
    return reuse


def score(
    plan_path,
    collected,
    parent_collected,
    bundle,
    root,
    output,
    guard=None,
    parent_plan=None,
):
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
    registered = registration(spec)
    manifest = load(bundle / "manifest.json")
    ids = manifest["panels"]["H150"]
    new_ids = selected_gold_ids(spec, ids)
    collection = checked_collection(collected)
    checked_collection(parent_collected)
    old_predictions = parent_collected / ("probe/" + registered["probe"] + ".jsonl")
    reuse = spec["gold_reuse"]
    if spec["diagnostic"] == "I22-I18":
        if guard is None or parent_plan is None:
            raise ValueError("I22 requires its actual retained STOP verdict")
        if (
            stopped_guard_contract(parent_plan, parent_collected, guard, bundle, spec)
            != reuse
        ):
            raise ValueError("I22 retained STOP evidence changed")
    if (
        plan.get("diagnostic") != spec["diagnostic"]
        or plan.get("training") is not False
        or plan.get("parent_job") != registered["parent"]
        or provenance["job"] != plan["job"]
        or provenance["parent_job"] != registered["parent"]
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
        or sidecar.get("samples") != 150 - registered["count"]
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
    cap_pass = max(costs) <= min(registered["cap"], plan["hard_wall_seconds"])
    result.update(
        job=plan["job"],
        diagnostic=spec["diagnostic"],
        status=registered["pass"],
        public_candidate=True,
        g1_pass=False,
        g3_recipe_eligible=False,
        promotion=False,
        training=False,
        cap_pass=cap_pass,
        gpu_hours_actual=collection["gpu_hours_actual"],
        plan_sha256=sha(plan_path),
        pilot_support={
            "pilot_status": registered["pilot_status"],
            "training_sources": registered["sources"],
            "adapter_sha256": spec["adapter_sha256"],
            "reuse": reuse,
            "h150_ids": ids,
        },
    )
    try:
        require_diagnostic(result, spec)
    except ValueError:
        result.update(status=registered["fail"], public_candidate=False)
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
    parser.add_argument("--guard", type=Path)
    parser.add_argument("--parent-plan", type=Path)
    result = score(**vars(parser.parse_args()))
    print(json.dumps({k: result[k] for k in ("job", "status", "public_candidate")}))


if __name__ == "__main__":
    main()
