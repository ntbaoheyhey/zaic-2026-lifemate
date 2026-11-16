"""Prepare exact G1 continuations after locally verified first-checkpoint gates."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
import os
import shutil
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_continue import continuation
from v22_jobs import seal
from v26a_kaggle import current_review, sealed
from v26a_score import checked_collection, pilot_gate
from v26a_training_plan import load, sha
from v26a_training_worker import validate

from lifemate.run_io import atomic_json


def cpu_offload_runtime(plan, source):
    """Replace only the trainer source; retain exact resume and data bindings."""
    result = copy.deepcopy(plan)
    name = "scripts/v22_training.py"
    previous = result["pins"][name]
    path = Path(source) / name
    result["files"][name] = base64.b64encode(path.read_bytes()).decode()
    result["pins"][name] = sha(path)
    result["config"]["activation_cpu_offload"] = True
    result["training_memory_repair"] = {
        "kind": "autograd_saved_tensors_on_cpu",
        "source": name,
        "previous_source_sha256": previous,
        "source_sha256": result["pins"][name],
    }
    return result


def resume_plan(parent, collected, job, pilot, baseline, mode, cap_hours, *, timecap_recovery=False):
    """Preserve data order, optimizer/RNG position and the cumulative wall cap."""
    gate = pilot_gate(pilot, baseline)
    if (
        gate["verdict"] != "PASS"
        or gate != pilot.get("pilot_gate")
        or gate["training_sha256"] != parent["config"]["pool_pins"]["G1_MIX"]
        or mode not in {"mid", "continuation"}
        or not math.isfinite(cap_hours)
        or not 0 < cap_hours <= 14
    ):
        raise ValueError("Require the exact passing pilot and a bounded continuation")
    if parent["mode"] == "pilot":
        if gate["job"] != parent["job"]:
            raise ValueError("The passing pilot belongs to a different job")
    elif parent.get("pilot_gate") != gate:
        raise ValueError("The original pilot gate changed across segments")
    collected = Path(collected)
    wall = load(collected / "wall-result.json")
    finished = load(collected / "fit/training-finished.json")
    recovery = None
    if timecap_recovery:
        from v27a_timecap import timecap_evidence

        if job != "v26a-g1e-final-02" or mode != "continuation":
            raise ValueError("Require the authorized G1e recovery job")
        recovery = timecap_evidence(parent, collected)
    if (
        (wall["exit_code"] != 0 and recovery is None)
        or not math.isfinite(wall["elapsed_seconds"])
        or wall["elapsed_seconds"] < 0
        or finished["state"].get("nonfinite_loss")
        or finished["state"].get("nonfinite_gradient")
    ):
        raise ValueError("A failed or nonfinite training segment cannot continue")
    plan = continuation(parent, collected, job, segment_seconds=int(cap_hours * 3600))
    plan.update(
        mode=mode,
        pilot_gate=gate,
    )
    plan.pop("stop_at_sources", None)
    if mode == "mid":
        plan["stop_at_sources"] = 1440
    if recovery is not None:
        plan.update(v27_timecap_recovery=recovery, defer_a152=True)
    return plan


def prepare(
    repo,
    parent_launch,
    pilot_score,
    parent_score,
    output,
    mode="continuation",
    cap_hours=11,
    source=None,
    timecap_recovery=False,
):
    repo, parent_launch, pilot_score, parent_score, output = map(
        Path, (repo, parent_launch, pilot_score, parent_score, output)
    )
    if output.exists() or shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve existing segments and the 80 GiB reserve")
    parent, prior, _ = sealed(parent_launch)
    if parent["training"] is not True:
        raise ValueError("Only a G1 training job can supply an exact resume")
    current_review(repo, parent)
    collected = parent_launch.parent / "collected"
    if timecap_recovery:
        from v27a_timecap import timecap_evidence

        timecap_evidence(parent, collected)
        collection = load(collected / "collection.json")
    else:
        collection = checked_collection(collected, parent["job"])
    pilot, baseline = load(pilot_score), load(parent_score)
    pilot_root = repo / "outputs/kaggle" / pilot["job"]
    pilot_collection = pilot_root / "collected"
    checked_collection(pilot_collection, pilot["job"])
    baseline_root = repo / "outputs/kaggle" / baseline["job"]
    checked_collection(baseline_root / "collected", baseline["job"])
    if (
        sha(pilot_root / "launch/plan.local.json") != pilot["plan_sha256"]
        or sha(pilot_collection / "collection.json") != pilot["collection_sha256"]
        or sha(parent_score) != pilot["parent_score_sha256"]
        or sha(baseline_root / "launch/plan.local.json") != baseline["plan_sha256"]
        or sha(baseline_root / "collected/collection.json")
        != baseline["collection_sha256"]
    ):
        raise ValueError("Pilot/parent score evidence changed after local measurement")
    latest = load(collected / "fit/latest.json")
    checkpoint = latest["checkpoint"]
    if checkpoint != f"c{latest['sources_seen']:08d}":
        raise ValueError("Latest checkpoint differs from the source cursor")
    required = {
        "fit/latest.json",
        "fit/training-finished.json",
        "wall-result.json",
        f"fit/checkpoints/{checkpoint}/training.json",
        f"fit/checkpoints/{checkpoint}/resume-receipt.json",
    }
    if not required <= collection["files_sha256"].keys():
        raise ValueError("Exact-resume evidence is absent from the collection")
    if parent["mode"] == "pilot" and pilot["plan_sha256"] != prior["plan_sha256"]:
        raise ValueError("The first checkpoint gate belongs to a different plan")
    plan = resume_plan(
        parent, collected, output.parent.name, pilot, baseline, mode, cap_hours,
        timecap_recovery=timecap_recovery,
    )
    expanded = expand_assets(plan, parent_launch.parent / "shared-assets")
    assets = output.parent / "shared-assets"
    worker = (parent_launch / "input/v22-worker.py").read_bytes()
    if timecap_recovery:
        if source is None:
            raise ValueError("Recovery requires the tested worker source")
        worker_path = Path(source) / "scripts/v26a_training_worker.py"
        worker = worker_path.read_bytes()
        name = "scripts/v26a_training_worker.py"
        expanded["files"][name] = base64.b64encode(worker).decode()
        expanded["pins"][name] = sha(worker_path)
        validate(expanded)
        plan = externalize(expanded, assets)
    elif source is not None:
        expanded = cpu_offload_runtime(expanded, source)
        validate(expanded)
        plan = externalize(expanded, assets)
    else:
        validate(expanded)
        assets.mkdir(parents=True, exist_ok=False)
        for asset in plan.get("external_assets", []):
            os.link(
                parent_launch.parent / "shared-assets" / asset["name"],
                assets / asset["name"],
            )
    pre = seal(plan, worker, output)
    pre.update(
        passed=True,
        panel="G1_TRAIN",
        variant=prior["variant"],
        checkpoint_spec=prior["checkpoint_spec"],
        g1_review=plan["g1_review"],
        parent_plan_sha256=prior["parent_plan_sha256"],
        previous_plan_sha256=prior["plan_sha256"],
        pilot_score_sha256=sha(pilot_score),
        parent_score_sha256=sha(parent_score),
        resume=plan["resume"],
        charged_seconds=plan["config"]["charged_seconds"],
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        weights_downloaded=False,
    )
    atomic_json(output / "cpu-preflight.json", pre)
    return {
        k: pre[k]
        for k in ("job", "variant", "estimate_hours", "charged_seconds", "resume")
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "parent-launch", "pilot-score", "parent-score", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--mode", choices=("mid", "continuation"), default="continuation")
    p.add_argument("--cap-hours", type=float, default=11)
    p.add_argument("--source", type=Path, help="Trainer source for CPU tensor offload")
    p.add_argument("--timecap-recovery", action="store_true")
    print(json.dumps(prepare(**vars(p.parse_args()))))


if __name__ == "__main__":
    main()
