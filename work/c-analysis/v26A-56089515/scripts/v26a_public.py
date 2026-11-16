"""Bind a measured G1 pilot, final or G1a mid checkpoint to public inputs."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import shutil
from pathlib import Path

from v26a_kaggle import checkpoint_reads, current_review, sealed
from v26a_measure import FLAGS, bind_public_inputs, digest, revised_public
from v26a_score import checked_collection, pilot_gate
from v26a_training_plan import load, sha
from v26a_training_worker import segment_eligible
from v208_prepare_public import seal as seal_public
from v208_public import fit_receipt
from v208_public_worker import validate_plan

from lifemate.run_io import atomic_json


def passed_pilot_checkpoint(repo, plan, pilot_score, parent_score):
    """Recheck the retained first-checkpoint score and its exact dated parent."""
    if pilot_score is None or parent_score is None:
        raise ValueError("First-checkpoint public requires pilot and parent scores")
    repo, pilot_score, parent_score = map(Path, (repo, pilot_score, parent_score))
    pilot, parent = load(pilot_score), load(parent_score)
    gate = pilot_gate(pilot, parent)
    if (
        gate["verdict"] != "PASS"
        or gate != pilot.get("pilot_gate")
        or gate["job"] != plan["job"]
        or gate["training_sha256"] != plan["config"]["pool_pins"]["G1_MIX"]
        or sha(parent_score) != pilot["parent_score_sha256"]
    ):
        raise ValueError("First-checkpoint public requires its exact passing gate")
    for score in (pilot, parent):
        directory = repo / "outputs/kaggle" / score["job"]
        checked_collection(directory / "collected", score["job"])
        if (
            sha(directory / "launch/plan.local.json") != score["plan_sha256"]
            or sha(directory / "collected/collection.json")
            != score["collection_sha256"]
        ):
            raise ValueError("Pilot/parent evidence changed after measurement")
    return gate


def checkpoint_evidence(plan, collected, receipt, *, verified_gate=None):
    """Require a passed pilot, a valid stop and the exact collected adapter pins."""
    collected = Path(collected)
    arm, mode = plan["config"]["arm_name"], plan["mode"]
    gate = verified_gate if mode == "pilot" else plan.get("pilot_gate", {})
    if (
        not plan["training"]
        or mode not in {"pilot", "mid", "continuation"}
        or (mode == "mid" and arm != "G1a")
        or not isinstance(gate, dict)
        or gate.get("verdict") != "PASS"
        or gate.get("training_sha256") != plan["config"]["pool_pins"]["G1_MIX"]
    ):
        raise ValueError("Public requires a verified passing G1 checkpoint")
    required = {
        "g1-spec.json",
        "fit/latest.json",
        "fit/training-finished.json",
        "wall-result.json",
    }
    if not required <= receipt["files_sha256"].keys():
        raise ValueError("Missing collected checkpoint evidence")
    latest = load(collected / "fit/latest.json")
    finished = load(collected / "fit/training-finished.json")
    wall = load(collected / "wall-result.json")
    spec = load(collected / "g1-spec.json")
    count = finished["state"]["sources_seen"]
    prefix = f"fit/checkpoints/c{count:08d}"
    names = {prefix + "/training.json", prefix + "/input-provenance.json"}
    if not names <= receipt["files_sha256"].keys():
        raise ValueError("Checkpoint record and provenance are not collected")
    record = load(collected / prefix / "training.json")
    provenance = load(collected / prefix / "input-provenance.json")
    if (
        wall["exit_code"] != 0
        or not segment_eligible(finished, mode)
        or latest["sources_seen"] != count
        or latest["checkpoint"] != f"c{count:08d}"
        or {k: v for k, v in record["state"].items() if k != "training_seconds"}
        != {k: v for k, v in finished["state"].items() if k != "training_seconds"}
        or (mode == "continuation" and count != 2600)
        or (
            mode == "pilot"
            and (gate.get("job") != plan["job"] or gate.get("sources_seen") != count)
        )
        or provenance["job"] != plan["job"]
        or provenance["file_pins"] != plan["pins"]
        or provenance["g1_review"] != plan["g1_review"]
        or spec["job"] != plan["job"]
        or spec["alpha"] != 1
        or spec["adapter_directory"] != "adapter"
        or spec["checkpoint_record"] != "training.json"
        or sha(collected / prefix / "training.json") != spec["checkpoint_record_sha256"]
        or sha(collected / prefix / "input-provenance.json")
        != spec["training_provenance_sha256"]
        or record["adapter_sha256"] != spec["adapter_sha256"]
    ):
        raise ValueError(
            "Collected G1 checkpoint differs from the completed training segment"
        )
    for key in (
        "controller",
        "asr_sha256",
        "base_sha256",
        "evaluation_manifest_sha256",
    ):
        if spec[key] != plan["config"]["evaluation_spec"][key]:
            raise ValueError("G1 checkpoint changed the matched inference contract")
    evidence = {
        "job": plan["job"],
        "arm": arm,
        "mode": mode,
        "sources_seen": count,
        "prefix": prefix,
        "checkpoint_record_sha256": spec["checkpoint_record_sha256"],
        "training_provenance_sha256": spec["training_provenance_sha256"],
        "collection_sha256": sha(collected / "collection.json"),
        "spec_sha256": sha(collected / "g1-spec.json"),
        "pilot_gate": gate,
    }
    checkpoint_reads({"g1_checkpoint": evidence}, spec)
    return spec, evidence


def frozen_controller(freeze):
    """Consume D's explicit flags; a missing freeze is not implicit approval."""
    if not isinstance(freeze, dict):
        raise ValueError("D has not published controller_freeze")  # noqa: TRY004
    flags = freeze.get("flags", freeze.get("controller_flags", {}))
    if (
        any(type(flags.get(k)) is not bool for k in FLAGS)
        or flags["date_table"] is not True
        or freeze.get("status") in {"FAIL", "NO-GO", "PENDING"}
    ):
        raise ValueError("Require D's explicit frozen G1 flags with date_table on")
    selected = {k: flags[k] for k in FLAGS}
    cap = flags.get("max_recovery_calls", freeze.get("max_recovery_calls", 3))
    if type(cap) is not int or not 1 <= cap <= 3:
        raise ValueError("Invalid frozen recovery call budget")
    # revised_public supplies code and the common settings. The full flag set
    # below also supports D selecting recovery+date without untranslated fallback.
    return selected, cap


def bind_checkpoint(plan, spec, checkpoint, review, flags, cap):
    """Replace the measured parent identity and keep the exact input byte pins."""
    plan = copy.deepcopy(plan)
    old = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    for key in ("base_sha256", "asr_sha256", "evaluation_manifest_sha256"):
        if spec[key] != old[key]:
            raise ValueError("G1 and public parent have different base, ASR or panel")
    spec = copy.deepcopy(spec)
    spec["controller"] = {**old["controller"], **flags, "max_recovery_calls": cap}
    raw = (json.dumps(spec) + "\n").encode()
    plan["files"]["spec.json"] = base64.b64encode(raw).decode()
    plan["pins"]["spec.json"] = digest(raw)
    reference = json.loads(base64.b64decode(plan["files"]["reference.json"]))
    reference.update(spec_sha256=digest(raw), fit_receipt=fit_receipt(spec))
    raw = (json.dumps(reference) + "\n").encode()
    plan["files"]["reference.json"] = base64.b64encode(raw).decode()
    plan["pins"]["reference.json"] = digest(raw)
    plan.update(
        v26_authorization="USER-APPROVED v26-A A4",
        v26_flags=flags,
        g1_checkpoint=checkpoint,
        g1_review=review,
        finish_by="2026-11-16T08:00:00+07:00",
    )
    if "paired_shard" in plan:
        for key in (
            "files",
            "pins",
            "v26_authorization",
            "v26_flags",
            "g1_checkpoint",
            "g1_review",
            "finish_by",
        ):
            plan["paired_shard"][key] = copy.deepcopy(plan[key])
    validate_plan(plan)
    return plan, spec


def prepare(
    repo,
    source,
    training_launch,
    original_path,
    input_manifests,
    output,
    pilot_score=None,
    parent_score=None,
):
    repo, source, training_launch, output = map(
        Path, (repo, source, training_launch, output)
    )
    if output.exists() or shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve existing public jobs and the 80 GiB reserve")
    parent, pre, _ = sealed(training_launch)
    current_review(repo, parent)
    collected = training_launch.parent / "collected"
    receipt = checked_collection(collected, parent["job"])
    gate = (
        passed_pilot_checkpoint(repo, parent, pilot_score, parent_score)
        if parent["mode"] == "pilot"
        else None
    )
    spec, checkpoint = checkpoint_evidence(
        parent, collected, receipt, verified_gate=gate
    )
    if parent["mode"] == "pilot":
        checkpoint.update(
            pilot_score_sha256=sha(pilot_score),
            parent_score_sha256=sha(parent_score),
        )
    checkpoint["source_plan_sha256"] = pre["plan_sha256"]
    freeze = load(repo / "outputs/handoff/v22/D2B.json").get("controller_freeze")
    flags, cap = frozen_controller(freeze)
    original = load(original_path)
    plan = revised_public(original, source, "date", output.parent.name, cap)
    # Use the exact D formatting code that was present in the G1 training rows.
    if (
        plan["pins"]["src/lifemate/grounding_controller.py"]
        != parent["pins"]["src/lifemate/grounding_controller.py"]
    ):
        raise ValueError("Public controller differs from the G1 training format")
    plan, spec = bind_checkpoint(
        plan, spec, checkpoint, parent["g1_review"], flags, cap
    )
    plan["controller_freeze_sha256"] = digest(
        json.dumps(freeze, sort_keys=True).encode()
    )
    if "paired_shard" in plan:
        plan["paired_shard"]["controller_freeze_sha256"] = plan[
            "controller_freeze_sha256"
        ]
    bindings = bind_public_inputs(plan, input_manifests)
    preflight = seal_public(
        plan, (source / "scripts/v208_public_worker.py").read_bytes(), output
    )
    preflight.update(
        passed=True,
        panel="public",
        variant=checkpoint["arm"],
        samples=634,
        flags=flags,
        checkpoint_spec=spec,
        g1_checkpoint=checkpoint,
        input_bindings=bindings,
        controller_freeze=freeze,
        original_plan_sha256=sha(original_path),
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
    )
    atomic_json(output / "cpu-preflight.json", preflight)
    return {
        k: preflight[k] for k in ("job", "panel", "variant", "samples", "plan_sha256")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "source", "training-launch", "original-path", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--input-manifests", type=Path, nargs=2, required=True)
    parser.add_argument("--pilot-score", type=Path)
    parser.add_argument("--parent-score", type=Path)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
