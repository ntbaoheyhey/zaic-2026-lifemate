"""Read A's currently selected exact checkpoint without downloading tensors."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from v22_training import fingerprint, sha


def load(path):
    return json.loads(Path(path).read_text())


def selected_parent(repo):
    repo = Path(repo)
    top = load(repo / "outputs/handoff/v22/A2D.json").get("top_llm")
    if not top or top.get("checkpoint") == "F5-c1646":
        return None
    score = top.get("public_score", top.get("score"))
    job = top["source_job"]
    sources = top["sources_seen"]
    version = top["notebook_version"]
    if (
        top.get("source_type") != "private_kernel_output"
        or top.get("alpha") != 1
        or top.get("tool_cards") not in (None, False)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
        or not re.fullmatch(r"v[0-9]+a-[a-z0-9-]+", job)
        or type(sources) is not int
        or sources <= 0
        or type(version) is not int
        or version < 1
    ):
        raise ValueError("Require A's scored alpha1 exact-state kernel selection")
    root = repo / "outputs/kaggle" / job
    collected = root / "collected"
    prefix = f"fit/checkpoints/c{sources:08d}/"
    if top["exact_state_path"] != prefix.rstrip("/"):
        raise ValueError("Selected checkpoint path and source count differ")
    if sha(collected / "collection.json") != top["collection_sha256"]:
        raise ValueError("Selected parent collection changed")
    collection = load(collected / "collection.json")
    claims = load(repo / "outputs/handoff/kaggle-claims.json")["claims"]
    matches = [row for row in claims if row["job"] == job]
    if (
        len(matches) != 1
        or not re.fullmatch(r"V[0-9]+A", matches[0].get("session", ""))
        or matches[0]["status"] not in {"done", "failed"}
        or matches[0]["kernel_slug"] != top["kernel_slug"]
        or matches[0]["notebook_version"] != version
        or collection["job"] != job
        or collection["remote_status"] not in {"COMPLETE", "ERROR"}
        or collection.get("weights_downloaded") is not False
    ):
        raise ValueError("Require A's collected terminal source and pinned version")

    def checked(name):
        path = collected / prefix / name
        if sha(path) != collection["files_sha256"].get(prefix + name):
            raise ValueError("Selected parent artifact changed")
        return load(path)

    record = checked("training.json")
    receipt = checked("resume-receipt.json")
    provenance = checked("input-provenance.json")
    parent = load(root / "launch/plan.local.json")
    config, state = parent["config"], record["state"]
    signature = fingerprint(config["arm"], config["pool_pins"])
    if (
        parent["job"] != job
        or state["fingerprint"] != signature
        or receipt["fingerprint"] != signature
        or state.get("nonfinite_loss")
        or not config["arm"]["final_all_data"]
        or record.get("final_all_data") is not True
        or state["sources_seen"] != sources
        or receipt["next_position"]
        != {k: state[k] for k in ("epoch", "cursor", "sources_seen")}
        or not {"optimizer.pt", "adapter/adapter_model.safetensors"}
        <= receipt["files_sha256"].keys()
        or sha(collected / prefix / "training.json") != top["training_sha256"]
        or sha(collected / prefix / "resume-receipt.json")
        != top["resume_receipt_sha256"]
        or record["adapter_sha256"] != top["adapter_sha256"]
        or any(
            receipt["files_sha256"].get("adapter/" + name) != pin
            for name, pin in top["adapter_sha256"].items()
        )
        or config["evaluation_spec"]["base_sha256"] != top["base_sha256"]
        or any(
            provenance.get(key) != value
            for key, value in {
                "job": job,
                "arm": config["arm"],
                "pool_pins": config["pool_pins"],
                "base_pins": top["base_sha256"],
            }.items()
        )
        or any(
            receipt["files_sha256"].get(name) != sha(collected / prefix / name)
            for name in ("training.json", "input-provenance.json")
        )
    ):
        raise ValueError("Selected parent exact state, adapter or provenance differs")
    resume = {
        "parent_job": job,
        "receipt_sha256": top["resume_receipt_sha256"],
        "next_position": receipt["next_position"],
    }
    source = {
        "job": job,
        "kernel_slug": top["kernel_slug"],
        "notebook_version": version,
        "receipt_path": prefix + "resume-receipt.json",
        "receipt_sha256": top["resume_receipt_sha256"],
    }
    selection = {
        key: top[key]
        for key in (
            "checkpoint",
            "source_job",
            "sources_seen",
            "kernel_slug",
            "notebook_version",
            "adapter_sha256",
            "base_sha256",
            "collection_sha256",
            "training_sha256",
            "resume_receipt_sha256",
        )
    }
    return config, state, resume, source, selection


def verify_selection(repo, plan, preflight):
    """Recheck the selected model before its R1 pilot or matched control."""
    control = (
        plan.get("authorization") == "USER-APPROVED v25-D parent baseline"
        and plan.get("current_parent_control") is True
    )
    expected = preflight.get("r1_parent_selection")
    if expected is None:
        if (
            plan.get("authorization") == "USER-APPROVED v25-D R1"
            and plan.get("segment_kind") == "pilot"
            or control
        ) and selected_parent(repo) is not None:
            raise ValueError(
                "R1's selected parent changed; prepare from current exact state"
            )
        return None
    actual = selected_parent(repo)
    if (
        actual is None
        or actual[4] != expected
        or actual[2] != plan.get("resume")
        or plan.get("parent_checkpoint") != expected["checkpoint"]
        or preflight.get("required_private_kernels") != [actual[3]]
        or preflight.get("required_private_datasets")
        or (plan.get("authorization") != "USER-APPROVED v25-D R1" and not control)
    ):
        raise ValueError(
            "R1's selected parent changed; prepare from current exact state"
        )
    if control:
        spec = plan.get("config", {}).get("fixed_fit_spec", {})
        prefix = f"checkpoints/c{expected['sources_seen']:08d}/"
        if (
            plan.get("training") is not False
            or plan.get("variants") != ["off"]
            or plan.get("tool_cards") is not None
            or plan.get("config", {}).get("tool_cards") is not None
            or spec.get("alpha") != 1
            or spec.get("job") != expected["source_job"]
            or spec.get("adapter_directory") != prefix + "adapter"
            or spec.get("checkpoint_record") != prefix + "training.json"
            or spec.get("checkpoint_record_sha256") != expected["training_sha256"]
            or spec.get("adapter_sha256") != expected["adapter_sha256"]
            or spec.get("base_sha256") != expected["base_sha256"]
        ):
            raise ValueError("R1 parent control differs from its selected checkpoint")
    return actual[3]
