"""Bind the one approved G1d middle checkpoint from its completed final run."""
from __future__ import annotations

import copy
import math
from pathlib import Path

from v26a_training_plan import load, sha


def retained_contract(checkpoint):
    return (
        checkpoint.get("mode") == "retained"
        and checkpoint.get("arm") == "G1d"
        and checkpoint.get("sources_seen") == 1440
        and checkpoint.get("prefix") == "fit/checkpoints/c00001440"
        and checkpoint.get("retained_from_complete_sources") == 2600
    )


def select_record(final_spec, final_binding, plan, record, provenance, record_sha, provenance_sha):
    """Require a finite middle record from the same completed training lineage."""
    state = record["state"]
    if (
        final_binding.get("arm") != "G1d"
        or final_binding.get("mode") != "continuation"
        or final_binding.get("sources_seen") != 2600
        or plan["config"]["arm_name"] != "G1d"
        or plan["mode"] != "continuation"
        or final_spec["job"] != plan["job"]
        or provenance["job"] != plan["job"]
        or provenance["file_pins"] != plan["pins"]
        or provenance["g1_review"] != plan["g1_review"]
        or provenance["base_pins"] != final_spec["base_sha256"]
        or state["sources_seen"] != 1440 or state["cursor"] != 1440
        or state["epoch"] != 0 or state["updates"] != 360
        or state["attempted_updates"] != 360 or state["skips"] != 0
        or state["nonfinite_loss"] or state["nonfinite_gradient"]
        or not math.isfinite(state["training_seconds"]) or state["training_seconds"] <= 0
        or record["epoch_end"] is not False or record["final_all_data"] is not True
        or not {"adapter_model.safetensors", "adapter_config.json"} <= record["adapter_sha256"].keys()
    ):
        raise ValueError("Require the finite retained G1d c1440 from a complete final")
    spec = copy.deepcopy(final_spec)
    spec.update(adapter_sha256=record["adapter_sha256"],
                checkpoint_record_sha256=record_sha,
                training_provenance_sha256=provenance_sha)
    binding = copy.deepcopy(final_binding)
    binding.update(mode="retained", sources_seen=1440, prefix="fit/checkpoints/c00001440",
                   checkpoint_record_sha256=record_sha, training_provenance_sha256=provenance_sha,
                   retained_from_complete_sources=2600)
    # This spec is derived from the retained record, not the terminal g1-spec file.
    binding.pop("spec_sha256")
    return spec, binding


def retained_evidence(repo, job):
    from v26a_kaggle import current_review, sealed
    from v26a_public import checkpoint_evidence
    from v26a_score import checked_collection

    repo = Path(repo)
    directory = repo / "outputs/kaggle" / job
    plan, pre, _ = sealed(directory / "launch")
    current_review(repo, plan)
    raw = directory / "collected"
    receipt = checked_collection(raw, job)
    final_spec, final_binding = checkpoint_evidence(plan, raw, receipt)
    checkpoint = raw / "fit/checkpoints/c00001440"
    names = ["fit/checkpoints/c00001440/" + n for n in ("training.json", "input-provenance.json")]
    if not set(names) <= receipt["files_sha256"].keys():
        raise ValueError("Middle checkpoint records were not retained")
    record = load(checkpoint / "training.json")
    finished = load(raw / "fit/training-finished.json")["state"]
    if (record["state"]["fingerprint"] != finished["fingerprint"]
            or record["state"]["training_seconds"] > finished["training_seconds"]):
        raise ValueError("Middle checkpoint differs from the completed trajectory")
    spec, binding = select_record(final_spec, final_binding, plan, record,
        load(checkpoint / "input-provenance.json"),
        sha(checkpoint / "training.json"), sha(checkpoint / "input-provenance.json"))
    binding["source_plan_sha256"] = pre["plan_sha256"]
    return spec, binding
