"""Reuse a measured final H20 checkpoint in its complete local H150 gate."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def selected_gold_ids(spec, full_ids):
    reuse = spec["epoch_guard_reuse"]
    ids = reuse["ids"]
    if (
        len(full_ids) != 150
        or len(set(full_ids)) != 150
        or len(ids) != len(set(ids))
        or len(ids) != 20
        or not set(ids) <= set(full_ids)
        or reuse.get("source_job") != spec.get("job")
        or reuse.get("adapter_sha256") != spec.get("adapter_sha256")
        or spec.get("checkpoint_complete") is not True
        or spec.get("adapter_directory") != "fit/adapter"
        or spec.get("checkpoint_record") != "fit/training.json"
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or any(
            re.fullmatch(r"[0-9a-f]{64}", reuse.get(key, "")) is None
            for key in (
                "predictions_sha256",
                "traces_sha256",
                "run_sha256",
                "plan_sha256",
                "guard_sha256",
            )
        )
    ):
        raise ValueError("Require twenty exact final-epoch guard outcomes")
    return [sid for sid in full_ids if sid not in set(ids)]


def contract(parent_plan, collected, guard, bundle, spec):
    """Bind visible inputs, adapter, source and saved predictions before sealing."""
    from v20_score_g0 import collect_panel, encoded_json
    from v2010_g3 import checked_collection

    parent_plan, collected, guard, bundle = map(
        Path, (parent_plan, collected, guard, bundle)
    )
    plan, boundary = load(parent_plan), load(guard / "report.json")
    checked_collection(collected)
    provenance = load(collected / "input-provenance.json")
    cfg = encoded_json(plan, "bundle/config.json")
    ec = encoded_json(plan, "bundle/evaluation/config.json")
    manifest = load(bundle / "manifest.json")
    ids = ec["panels"]["h20"]
    if (
        boundary.get("guard_status") != "CONTINUE"
        or boundary.get("epoch_complete") is not True
        or boundary.get("probe_scope") != "clean_heldout"
        or boundary["plan_sha256"] != sha(parent_plan)
        or boundary["quality_sha256"] != sha(guard / "h20.json")
        or boundary["receipt_sha256"] != sha(collected / "fit/resume-receipt.json")
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != plan["pins"]
        or provenance["base_pins"] != spec["base_sha256"]
        or cfg["controller"] != spec["controller"]
        or load(collected / "fit/training.json")["adapter_sha256"]
        != spec["adapter_sha256"]
    ):
        raise ValueError("Guard checkpoint or inference contract changed")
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
        or ec["initial_state_hashes"][sid] != manifest["initial_state_hashes"][sid]
        for sid in ids
    ):
        raise ValueError("Guard and H150 visible inputs differ")
    predictions = collected / "probe/h20.jsonl"
    panel = collect_panel([predictions], ids)
    if set(panel["predictions"]) != set(ids) or set(panel["traces"]) != set(ids):
        raise ValueError("Incomplete retained guard outputs")
    reuse = {
        "source_job": plan["job"],
        "ids": ids,
        "adapter_sha256": spec["adapter_sha256"],
        "predictions_sha256": sha(predictions),
        "traces_sha256": sha(predictions.with_suffix(".traces.jsonl")),
        "run_sha256": sha(predictions.with_suffix(".run.json")),
        "plan_sha256": sha(parent_plan),
        "guard_sha256": sha(guard / "report.json"),
    }
    selected_gold_ids(spec | {"epoch_guard_reuse": reuse}, manifest["panels"]["H150"])
    return reuse


def score(collected, parent_collected, bundle, root, spec_path, output):
    """Score all 150 gold rows once locally, retaining the two input receipts."""
    from v20_score_g0 import collect_panel, rollout_metric
    from v20_score_g1 import gate, measure_panels
    from v2010_g3 import checked_collection

    from lifemate.data import load_runtime, tools_from_catalog

    collected, parent_collected, bundle, root, spec_path, output = map(
        Path, (collected, parent_collected, bundle, root, spec_path, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a complete epoch verdict")
    spec = load(spec_path)
    ids = load(bundle / "manifest.json")["panels"]["H150"]
    fresh_ids = selected_gold_ids(spec, ids)
    reuse = spec["epoch_guard_reuse"]
    checked_collection(parent_collected)
    checked_collection(collected)
    old = parent_collected / "probe/h20.jsonl"
    provenance = load(parent_collected / "input-provenance.json")
    if (
        provenance["job"] != spec["job"]
        or provenance["plan_sha256"] != reuse["plan_sha256"]
        or sha(parent_collected / "input-provenance.json")
        != spec["training_provenance_sha256"]
        or load(parent_collected / "fit/training.json")["adapter_sha256"]
        != spec["adapter_sha256"]
        or sha(old) != reuse["predictions_sha256"]
        or sha(old.with_suffix(".traces.jsonl")) != reuse["traces_sha256"]
        or sha(old.with_suffix(".run.json")) != reuse["run_sha256"]
    ):
        raise ValueError("Retained epoch predictions or checkpoint changed")
    fresh = collect_panel([collected / "H150.jsonl"], fresh_ids)
    receipt = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    if fresh["predictions"] or fresh["traces"]:
        meta = load(collected / "H150.run.json")
        if (
            meta.get("samples") != 130
            or meta.get("spec_sha256") != sha(spec_path)
            or meta.get("fit_receipt") != receipt
            or any(
                row.get("fit_receipt") != receipt
                and not (row.get("execution_error") or row.get("timed_out"))
                for row in fresh["traces"].values()
            )
        ):
            raise ValueError("New epoch gold outputs differ from their checkpoint")
    result = measure_panels(collected, bundle, root, spec_path, ("A152",))
    raw = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    result["panels"]["H150"] = rollout_metric(
        collect_panel([old, collected / "H150.jsonl"], ids),
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    result["status"] = gate(result["panels"]["H150"], result["panels"]["A152"])
    result.update(
        g3_recipe_eligible=result["status"] == "PASS",
        public_candidate=result["status"] in {"PASS", "FALLBACK_PUBLIC"},
        promotion=False,
        epoch_guard_reuse=reuse,
    )
    atomic_json(output / "report.json", result)
    return result
