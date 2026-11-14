"""Select a collected D checkpoint for inference without local tensor downloads."""

from __future__ import annotations

import json
from pathlib import Path

from v22_evaluate import checkpoint_spec
from v22_training import fingerprint, sha
from v25_collect import owned_claim
from v25_train_worker import nonfinite_alarm


def load(path):
    return json.loads(Path(path).read_text())


def select_checkpoint(repo, launch, collected, measurement, original, cards):
    repo, launch, collected, measurement = map(
        Path, (repo, launch, collected, measurement)
    )
    parent = load(launch / "plan.local.json")
    pre = load(launch / "cpu-preflight.json")
    config = parent["config"]
    arm = config["arm_name"]
    if (
        arm not in {"K1", "KB", "R1"}
        or parent["authorization"] != "USER-APPROVED v25-D " + arm
        or parent["training"] is not True
        or not pre.get("passed")
        or sha(launch / "plan.local.json") != pre["plan_sha256"]
        or config["job"] != parent["job"]
    ):
        raise ValueError("Require an unchanged authorized D training plan")
    claim = owned_claim(
        load(repo / "outputs/handoff/kaggle-claims.json"), parent["job"]
    )
    collection = load(collected / "collection.json")
    if (
        claim["status"] not in {"done", "failed"}
        or collection["remote_status"] not in {"COMPLETE", "ERROR"}
        or collection.get("weights_downloaded") is not False
        or any(
            collection[k] != claim[k]
            for k in ("job", "kernel_slug", "notebook_version")
        )
    ):
        raise ValueError("Collect the uniquely owned D job before public inference")

    def checked(name):
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != collection[
            "files_sha256"
        ].get(name):
            raise ValueError("Collected checkpoint evidence changed")
        return load(path)

    latest = checked("fit/training-finished.json")
    if latest != checked("fit/latest.json"):
        raise ValueError("Require the latest completed exact checkpoint")
    checkpoint = latest["checkpoint"]
    if Path(checkpoint).name != checkpoint:
        raise ValueError("Invalid checkpoint path")
    prefix = "fit/checkpoints/" + checkpoint + "/"
    record = checked(prefix + "training.json")
    receipt = checked(prefix + "resume-receipt.json")
    provenance = checked(prefix + "input-provenance.json")
    if provenance != checked("fit/input-provenance.json"):
        raise ValueError("Checkpoint provenance differs from its segment")
    for key, value in {
        "job": parent["job"],
        "arm": config["arm"],
        "pool_pins": config["pool_pins"],
        "file_pins": parent["pins"],
        "tool_cards": parent["tool_cards"],
        "base_pins": config["evaluation_spec"]["base_sha256"],
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
    }.items():
        if provenance.get(key) != value:
            raise ValueError("Checkpoint differs from its sealed training inputs")
    state = record["state"]
    position = {k: state[k] for k in ("epoch", "cursor", "sources_seen")}
    if (
        receipt["next_position"] != position
        or any(latest[k] != v for k, v in position.items())
        or state["fingerprint"] != fingerprint(config["arm"], config["pool_pins"])
        or receipt["fingerprint"] != state["fingerprint"]
        or state.get("nonfinite_loss")
        or any(
            receipt["files_sha256"].get("adapter/" + name) != pin
            for name, pin in record["adapter_sha256"].items()
        )
        or not {"optimizer.pt", "adapter/adapter_model.safetensors"}
        <= receipt["files_sha256"].keys()
    ):
        raise ValueError("Require finite exact state and matching adapter pins")
    for name in ("training.json", "input-provenance.json"):
        if sha(collected / prefix / name) != receipt["files_sha256"][name]:
            raise ValueError("Checkpoint metadata differs from its exact-state receipt")
    segments = list((collected / "fit").glob("segment-from-*.json"))
    for path in segments:
        checked(path.relative_to(collected).as_posix())
    if nonfinite_alarm(collected / "fit"):
        raise ValueError("Training raised a nonfinite loss alarm")
    score = load(measurement)
    if (
        score["job"] != parent["job"]
        or score["arm"] != arm
        or score["checkpoint"] != checkpoint
        or score["plan_sha256"] != pre["plan_sha256"]
        or score["sources_seen"] != state["sources_seen"]
        or score.get("cards_sha256")
        != (parent["tool_cards"]["sha256"] if parent["tool_cards"] else None)
    ):
        raise ValueError("Local measurement belongs to a different checkpoint")
    verdict = score["verdict"]
    pilot = verdict.get("status") == "COMPLETE" and verdict.get("value") == "pass"
    if arm in {"K1", "R1"} and not (
        pilot
        or (verdict.get("status") == "FINAL_MEASURED" and verdict.get("pilot_passed"))
    ):
        raise ValueError("K1/R1 public inference requires its passing pilot")
    if arm == "KB" and (
        parent.get("segment_kind") != "final"
        and state["sources_seen"] < config["arm"]["source_budget"]
    ):
        raise ValueError("KB public inference uses the final segment")
    # KB's A152/empty thresholds determine its portal slot, not whether to make
    # the requested final public measurement. No quality ranking selects weights.
    option = cards if parent["tool_cards"] else None
    if parent["tool_cards"] != option or (option is None and arm != "R1"):
        raise ValueError("Public cards must match the trained card decision")
    spec = checkpoint_spec(config, collected / prefix)
    for key in ("controller", "alpha", "base_sha256", "inference_transform"):
        if spec[key] != original[key]:
            raise ValueError(
                "Public inference contract changed beyond checkpoint/cards"
            )
    spec.update(
        adapter_directory=f"checkpoints/{checkpoint}/adapter",
        checkpoint_record=f"checkpoints/{checkpoint}/training.json",
    )
    source = {k: claim[k] for k in ("job", "kernel_slug", "notebook_version")}
    source.update(
        receipt_path=prefix + "resume-receipt.json",
        receipt_sha256=sha(collected / prefix / "resume-receipt.json"),
    )
    return {
        "arm": arm,
        "spec": spec,
        "source": source,
        "tool_cards": option,
        "evidence": {
            "checkpoint": checkpoint,
            "sources_seen": state["sources_seen"],
            "plan_sha256": pre["plan_sha256"],
            "collection_sha256": sha(collected / "collection.json"),
            "measurement_sha256": sha(measurement),
            "selection_rule": "First passing pilot"
            if pilot
            else "Exact final checkpoint",
            "weights_downloaded": False,
            "slot_eligible": False,
        },
    }
