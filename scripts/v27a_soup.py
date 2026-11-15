"""Bind the approved uniform G1 soups to two separately checked final models."""
from __future__ import annotations

import base64
import copy
import json
from pathlib import Path

from v23_soup import second_spec
from v26a_training_plan import load, sha


def combine(first, second):
    for key in ("base_sha256", "asr_sha256", "evaluation_manifest_sha256", "controller",
                "alpha", "inference_transform"):
        if first.get(key) != second.get(key):
            raise ValueError("Soup parents differ in model, ASR, panel or controller")
    if first.get("job") == second.get("job") or "soup" in first or "soup" in second:
        raise ValueError("Require two distinct unsouped G1 checkpoints")
    result = copy.deepcopy(first)
    result["soup"] = {"method": "uniform-merged-weights", "coefficients": [0.5, 0.5],
                      "second": copy.deepcopy(second)}
    second_spec(result)
    return result


def checked_soup(repo, plan):
    from v22_assets import expand_assets
    from v26a_kaggle import current_review, sealed

    repo = Path(repo)
    binding = plan["g1_soup"]
    if set(binding) != {"parents"} or len(binding["parents"]) != 2:
        raise ValueError("Require exactly two checked soup parents")
    parents, specs, inits = [], [], []
    for record in binding["parents"]:
        launch = repo / "outputs/kaggle" / record["job"] / "launch"
        parent, pre, _ = sealed(launch)
        if "g1_soup" in parent or pre["panel"] != "public" or sha(launch / "plan.local.json") != record["plan_sha256"]:
            raise ValueError("Soup parent plan changed or is not an unsouped public stack")
        current_review(repo, parent)
        checkpoint = parent["g1_checkpoint"]
        check_path = repo / record["checker"]
        check = load(check_path)
        if (sha(check_path) != record["checker_sha256"] or check["verdict"] != "GO"
                or check["binding"] != checkpoint or checkpoint["mode"] != "continuation"
                or checkpoint["sources_seen"] != 2600):
            raise ValueError("Soup checkpoint lost its independent final binding GO")
        training, _, _ = sealed(repo / "outputs/kaggle" / checkpoint["job"] / "launch")
        inits.append(training["init_spec"])
        parents.append(parent)
        specs.append(json.loads(base64.b64decode(parent["files"]["spec.json"])))
    if inits[0] != inits[1]:
        raise ValueError("Soup requires the exact same initialization")
    expected = combine(*specs)
    expanded = expand_assets(plan, repo / "outputs/kaggle" / plan["job"] / "shared-assets")
    actual = json.loads(base64.b64decode(expanded["files"]["spec.json"]))
    if actual != expected or plan["g1_checkpoint"] != parents[0]["g1_checkpoint"]:
        raise ValueError("Soup spec differs from the two checked parent weights")
    for key in ("model", "packages", "g1_review", "controller_freeze_sha256", "v26_flags"):
        if plan[key] != parents[0][key]:
            raise ValueError("Soup changed the first parent's frozen inference contract")
    for name, encoded in parents[0]["files"].items():
        if name not in {"spec.json", "reference.json"} and expanded["files"].get(name) != encoded:
            raise ValueError("Soup changed the pinned public inference source")
    return parents[1], specs[1]
