"""Locally compare the sealed I17 error-learning arm with matched positive SFT."""

from __future__ import annotations

import argparse
import base64
import json
import random
from pathlib import Path

from v20_score_g0 import collect_panel, encoded_json, rollout_metric
from v2010_preference import recipe
from v2010_stable import sha

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def comparison(preference, sft):
    if preference["arm"] != "I17-P" or sft["arm"] != "I17-S":
        raise ValueError("Require the registered preference and positive-only arms")
    for key in ("paired_contract", "parent_adapter"):
        if preference[key] != sft[key]:
            raise ValueError("The two arms differ beyond the registered objective")
    panels = [r["panels"][p] for r in (preference, sft) for p in ("train45", "h50")]
    complete = all(r["training_complete"] for r in (preference, sft)) and all(
        p["complete"] for p in panels
    )
    if complete and preference["positive_exposure"] != sft["positive_exposure"]:
        raise ValueError("The completed arms have different positive exposure")
    p, s = preference["panels"], sft["panels"]
    passed = (
        complete
        and p["h50"]["score"] >= 50
        and p["h50"]["score"] >= s["h50"]["score"] + 3
        and p["train45"]["score"] >= s["train45"]["score"] + 5
        and all(x["execution_errors"] == 0 for x in panels)
        and p["h50"]["timeouts"] <= s["h50"]["timeouts"]
        and all(r["within_cap"] for r in (preference, sft))
    )
    return {
        "status": "PASS" if passed else "FAIL" if complete else "INCOMPLETE",
        "h50_difference": p["h50"]["score"] - s["h50"]["score"]
        if all("score" in q["h50"] for q in (p, s))
        else None,
        "train45_difference": p["train45"]["score"] - s["train45"]["score"]
        if all("score" in q["train45"] for q in (p, s))
        else None,
        "preference": p,
        "positive_only": s,
        "g1_pass": False,
        "g3_eligible": False,
        "promotion": False,
    }


def score(plan_path, collected, root, output):
    plan_path, collected, root, output = map(Path, (plan_path, collected, root, output))
    if output.exists():
        raise ValueError("Never repeat or overwrite a completed arm verdict")
    plan = json.loads(plan_path.read_text())
    cfg = encoded_json(plan, "bundle/config.json")
    rows = [
        json.loads(l)
        for l in base64.b64decode(plan["files"]["bundle/messages.jsonl"]).splitlines()
    ]
    recipe(cfg, rows)
    receipt = json.loads((collected / "collection.json").read_text())
    required = {
        "input-provenance.json",
        "fit/training.json",
        "fit/steps.jsonl",
        "wall-result.json",
    }
    if receipt["job"] != plan["job"] or not required <= set(receipt["files_sha256"]):
        raise ValueError("Collection differs from the registered job")
    for name, expected in receipt["files_sha256"].items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != expected:
            raise ValueError("Collected evidence changed")
    provenance = json.loads((collected / "input-provenance.json").read_text())
    if (
        provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
    ):
        raise ValueError("Inference or training source differs from the sealed plan")
    training = json.loads((collected / "fit/training.json").read_text())
    saved = dict(training["source_config"])
    saved.pop("warm_start_directory", None)
    if saved != cfg or training["arm"] != cfg["fit_arm"]:
        raise ValueError("Actual objective or initialization differs from the plan")
    steps = [
        json.loads(l) for l in (collected / "fit/steps.jsonl").read_text().splitlines()
    ]
    order = list(range(88))
    random.Random(2026).shuffle(order)
    expected = [rows[i]["id"] for i in order]
    actual = [s["source"] for s in steps]
    if actual != expected[: len(actual)] or len(actual) != training["sources"]:
        raise ValueError("Pair exposure was repeated, omitted or reordered")
    ec = encoded_json(plan, "bundle/evaluation/config.json")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    panels = {}
    for name in ("train45", "h50"):
        ids = ec["panels"][name]
        panels[name] = rollout_metric(
            collect_panel([collected / "probe" / (name + ".jsonl")], ids),
            ids,
            root,
            raw,
            catalog,
            runtime,
        )
    contract = {
        k: v for k, v in cfg.items() if k not in {"job", "fit_arm", "preference_weight"}
    }
    wall = json.loads((collected / "wall-result.json").read_text())
    if wall["hard_budget_seconds"] != 7200:
        raise ValueError("The remote wall limit differs from the registered cap")
    report = {
        "job": plan["job"],
        "arm": cfg["fit_arm"],
        "training_complete": bool(
            training["complete"]
            and len(actual) == 88
            and training["updates"] + training["skipped_steps"] == 22
        ),
        "positive_exposure": actual,
        "paired_contract": contract,
        "parent_adapter": cfg["warm_start_spec"]["adapter_sha256"],
        "panels": panels,
        "gpu_hours_actual": receipt["gpu_hours_actual"],
        "within_cap": receipt["gpu_hours_actual"] <= 2
        and wall["elapsed_seconds"] <= 7200,
        "updates": training["updates"],
        "skips": training["skipped_steps"],
        "plan_sha256": sha(plan_path),
        "g1_pass": False,
        "promotion": False,
    }
    output.mkdir(parents=True)
    atomic_json(output / "report.json", report)
    return {
        k: report[k]
        for k in ("job", "arm", "training_complete", "gpu_hours_actual", "within_cap")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan-path", "collected", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(args.plan_path, args.collected, args.root, args.output)))


if __name__ == "__main__":
    main()
