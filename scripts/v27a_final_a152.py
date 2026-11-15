"""Prepare the exact final-public G1 stack on the original train A152 panel."""

import argparse
import base64
import copy
import json
import math
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import seal
from v26a_a152_worker import validate
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS, digest, evaluation_asset
from v26a_training_plan import load, sha
from v27a_retained import retained_contract

from lifemate.run_io import atomic_json


def matched_spec(plan, public, public_sha256, assets=None):
    """Require the same complete adapter and controller as the paired public."""
    if assets is not None:
        plan = expand_assets(plan, assets)
    if plan.get("g1_soup") != public.get("g1_soup"):
        raise ValueError("Matched A152 soup parents differ from public")
    binding = plan.get("g1_matched_public", {})
    if (
        binding.get("job") != public["job"]
        or binding.get("plan_sha256") != public_sha256
        or public.get("training") is not False
        or public.get("mode") != "public-audio"
        or not (
            (public.get("g1_checkpoint", {}).get("mode") == "continuation"
             and public["g1_checkpoint"].get("sources_seen") == 2600)
            or retained_contract(public.get("g1_checkpoint", {}))
        )
        or any(plan.get(k) != public.get(k) for k in (
            "g1_checkpoint", "g1_review", "controller_freeze_sha256", "v26_flags",
            "model", "packages",
        ))
        or not plan.get("controller_freeze_sha256")
        or plan["v26_flags"] != {
            "recover_empty_search": True, "date_table": True,
            "untranslated_fallback": False,
        }
    ):
        raise ValueError("Matched A152 differs from its completed final-public stack")
    extras = set(plan["files"]) - set(public["files"])
    if any(n != "scripts/v26a_a152_worker.py" and not n.startswith("g1-evaluation/")
           for n in extras):
        raise ValueError("Matched A152 contains an unreviewed source addition")
    for name, encoded in public["files"].items():
        if name not in plan["files"] or name not in plan["pins"]:
            raise ValueError("Matched A152 is missing a public-stack file")
        raw = base64.b64decode(plan["files"][name], validate=True)
        if (
            plan["files"][name] != encoded
            or digest(raw) != plan["pins"][name]
            or plan["pins"][name] != public["pins"][name]
        ):
            raise ValueError("Matched A152 source, model or reference bytes changed")
    return json.loads(base64.b64decode(public["files"]["spec.json"]))


def parent_reference(init_job):
    parents = {
        "v22a-f4-seg02-r02": "v26d-f4-a152-recovery-date-01",
        "v22a-f5-seg02-r02": "v26d-f5-a152-recovery-date-v27-01",
    }
    if init_job not in parents:
        raise ValueError("Unregistered G1 initializer for matched A152")
    return parents[init_job]


def checked_public(repo, plan):
    """Rehydrate sealed A152 source and verify its public and initializer binds."""
    repo = Path(repo)
    public, pre, _ = sealed(
        repo / "outputs/kaggle" / plan["g1_matched_public"]["job"] / "launch"
    )
    current_review(repo, public)
    if public["g1_checkpoint"]["mode"] == "retained":
        from v27a_retained import retained_evidence

        raw_spec, raw_binding = retained_evidence(repo, public["g1_checkpoint"]["job"])
        measured = pre["checkpoint_spec"]
        if (raw_binding != public["g1_checkpoint"]
                or {k: v for k, v in raw_spec.items() if k != "controller"}
                != {k: v for k, v in measured.items() if k != "controller"}):
            raise ValueError("Matched middle checkpoint changed from its raw source")
    training, _, _ = sealed(
        repo / "outputs/kaggle" / public["g1_checkpoint"]["job"] / "launch"
    )
    if plan["g1_matched_parent_job"] != parent_reference(training["init_spec"]["job"]):
        raise ValueError("Matched A152 parent differs from the actual G1 initializer")
    return matched_spec(
        plan, public, pre["plan_sha256"],
        repo / "outputs/kaggle" / plan["job"] / "shared-assets",
    )


def matched_parent_gate(child, parent, expected_parent_job):
    """The delivery delta is unrounded and uses exactly the same flags policy."""
    if (
        parent.get("job") != expected_parent_job
        or any(r.get("status") != "MEASURED" or r.get("samples") != 152
               or not math.isfinite(r["value"]) for r in (child, parent))
        or child["stack"] != parent["stack"]
    ):
        raise ValueError("Require the exact matched parent A152 stack")
    delta = child["value"] - parent["value"]
    return {"verdict": "PASS" if delta >= -1.0 else "FAIL",
            "delta": delta, "value": child["value"], "parent_value": parent["value"],
            "parent_job": parent["job"], "samples": 152}


def parent_score_record(report):
    """Normalize D's retained score format without rounding or changing policy."""
    measured = report["at_50"]
    if (measured.get("samples") != 152 or measured.get("watchdog") != 50
            or not math.isfinite(measured["value"])
            or not 0 <= measured["value"] <= 100
            or report["score"] != measured["value"]):
        raise ValueError("Require the complete unchanged 50-second parent score")
    return {
        "job": report["job"], "status": "MEASURED", "samples": 152,
        "value": measured["value"],
        "stack": {k: report["spec"][k] for k in (
            "controller", "alpha", "asr_sha256", "base_sha256",
            "evaluation_manifest_sha256",
        )},
    }


def checked_parent_score(repo, plan, report):
    """Bind D's reference report to its complete raw collection and child source."""
    from v26a_score import checked_collection

    repo = Path(repo)
    if report["job"] != plan["g1_matched_parent_job"]:
        raise ValueError("Parent report names another reference job")
    directory = repo / "outputs/kaggle" / report["job"]
    checked_collection(directory / "collected", report["job"])
    pre = load(directory / "launch/cpu-preflight.json")
    parent = load(directory / "launch/plan.local.json")
    provenance = load(directory / "collected/input-provenance.json")
    overlays = report["source_overlay_sha256"]
    if (
        sha(directory / "launch/plan.local.json") != pre["plan_sha256"]
        or sha(directory / "collected/collection.json") != report["collection_sha256"]
        or report["spec"] != pre["checkpoint_spec"]
        or provenance["spec"] != report["spec"]
        or provenance["job"] != report["job"]
        or provenance["pins"] != parent["pins"]
        or load(directory / "collected/wall-result.json")["exit_code"] != 0
        or overlays != pre["source_overlay_sha256"]
        or set(overlays) != set(OVERLAYS)
        or any(plan["pins"].get(n) != pin or parent["pins"].get(n) != pin
               for n, pin in overlays.items())
    ):
        raise ValueError("Matched parent report differs from its raw stack binding")
    return parent_score_record(report)


def prepare(repo, public_launch, evaluation_plan, asset, output, parent_job):
    repo, public_launch, output = map(Path, (repo, public_launch, output))
    if output.exists():
        raise ValueError("Preserve an existing sealed A152 measurement")
    if parent_job not in {
        "v26d-f4-a152-recovery-date-01", "v26d-f5-a152-recovery-date-v27-01"
    }:
        raise ValueError("Require a registered matched F4 or F5 reference")
    public, public_pre, _ = sealed(public_launch)
    current_review(repo, public)
    training, _, _ = sealed(
        repo / "outputs/kaggle" / public["g1_checkpoint"]["job"] / "launch"
    )
    if parent_job != parent_reference(training["init_spec"]["job"]):
        raise ValueError("Matched parent must follow the actual G1 initializer")
    inputs = evaluation_asset(load(evaluation_plan), asset)
    files = {**copy.deepcopy(public["files"]), **inputs}
    worker = Path(__file__).with_name("v26a_a152_worker.py").read_bytes()
    files["scripts/v26a_a152_worker.py"] = base64.b64encode(worker).decode()
    plan = {
        "job": output.parent.name, "authorization": "USER-APPROVED v26-A A3",
        "training": False, "promotion": False, "hard_wall_seconds": 5400,
        "samples": 152, "model": public["model"], "packages": public["packages"],
        "evaluation_labels_uploaded": False, "final_states_uploaded": False,
        "files": files,
        "pins": {n: digest(base64.b64decode(v)) for n, v in files.items()},
        "g1_matched_public": {"job": public["job"],
                              "plan_sha256": public_pre["plan_sha256"]},
        "g1_matched_parent_job": parent_job,
        **{k: copy.deepcopy(public[k]) for k in (
            "g1_checkpoint", "g1_review", "controller_freeze_sha256", "v26_flags"
        )},
    }
    if "g1_soup" in public:
        plan["g1_soup"] = copy.deepcopy(public["g1_soup"])
    spec = matched_spec(plan, public, public_pre["plan_sha256"])
    if plan["pins"]["g1-evaluation/manifest.json"] != spec["evaluation_manifest_sha256"]:
        raise ValueError("Train A152 panel differs from the final model contract")
    validate(plan)
    plan = externalize(plan, output.parent / "shared-assets")
    pre = seal(plan, worker, output)
    pre.update(passed=True, panel="A152", variant=public_pre["variant"],
               samples=152, flags=public["v26_flags"], checkpoint_spec=spec,
               g1_matched_public=plan["g1_matched_public"],
               controller_freeze=public_pre["controller_freeze"],
               evaluation_labels_uploaded=False, final_states_uploaded=False)
    atomic_json(output / "cpu-preflight.json", pre)
    return {"job": plan["job"], "status": "SEALED", "plan_sha256": sha(output / "plan.local.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "public-launch", "evaluation-plan", "asset", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--parent-job", required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))
