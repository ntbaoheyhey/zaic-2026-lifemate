"""Apply the v20.9 F1 audio diagnostic rule without claiming a G1 pass."""

from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path

from v20_score_g1 import measure_panels
from v208_g1_eval_worker import evaluation_modes
from v2010_stable import sha

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def require_fit(fit, spec):
    teacher, train = fit["teacher_forced"], fit["panels"]["train100"]
    if (
        fit.get("status") != "PASS"
        or fit.get("parent_job") != "v20-f1-b-01"
        or fit.get("epoch") != 6
        or fit.get("inference_transform") != "untied-merge-cache-i10"
        or fit["checkpoint_adapter_sha256"] != spec["adapter_sha256"]
        or spec.get("job") != "v20-f1-b-01"
        or spec.get("adapter_directory") != "epoch-006/fit/adapter"
        or spec.get("checkpoint_record") != "epoch-006/fit/training.json"
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or teacher.get("complete_sources") is not True
        or train.get("complete") is not True
        or not 95 <= teacher["exact_action_percent"] <= 100
        or not 85 <= train["score"] <= 100
    ):
        raise ValueError("F1 diagnostic requires its retained epoch6 fit PASS")


def audio_pass(panel):
    return (
        panel.get("complete") is True
        and isinstance(panel.get("score"), (int, float))
        and math.isfinite(panel["score"])
        and 34.393463 <= panel["score"] <= 100
        and panel.get("execution_errors") == 0
    )


def require_diagnostic(quality, fit, spec):
    require_fit(fit, spec)
    if (
        quality.get("status") != "F1_AUDIO_PASS"
        or quality.get("public_candidate") is not True
        or quality.get("g1_pass") is not False
        or quality.get("g3_recipe_eligible") is not False
        or set(quality["panels"]) != {"A152"}
        or not audio_pass(quality["panels"]["A152"])
    ):
        raise ValueError("F1 public requires the complete zero-error A152 diagnostic")


def score(plan_path, collected, bundle, root, fit_verdict, output):
    plan_path, collected, bundle, root, fit_verdict, output = map(
        Path, (plan_path, collected, bundle, root, fit_verdict, output)
    )
    if output.exists():
        raise ValueError("Never repeat or overwrite an F1 audio verdict")
    plan, fit = load(plan_path), load(fit_verdict)
    spec_path = collected / "g1-spec.json"
    spec, provenance = load(spec_path), load(collected / "input-provenance.json")
    if (
        plan.get("audio_only") is not True
        or evaluation_modes(plan, spec) != (("audio", "A152"),)
        or plan["fit_verdict_sha256"] != sha(fit_verdict)
        or provenance["job"] != plan["job"]
        or provenance["parent_job"] != plan["parent_job"]
        or provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
        or provenance["spec_sha256"] != sha(spec_path)
        or base64.b64decode(plan["files"]["spec.json"], validate=True)
        != spec_path.read_bytes()
        or provenance.get("training") is not False
    ):
        raise ValueError("F1 audio differs from its measured fit or sealed plan")
    require_fit(fit, spec)
    collection, wall = (
        load(collected / "collection.json"),
        load(collected / "wall-result.json"),
    )
    if (
        collection["job"] != plan["job"]
        or wall["hard_budget_seconds"] != plan["hard_wall_seconds"]
    ):
        raise ValueError("F1 audio collection or cap differs from its plan")
    costs = (collection["gpu_hours_actual"] * 3600, wall["elapsed_seconds"])
    if any(not math.isfinite(x) or x < 0 for x in costs):
        raise ValueError("Invalid measured F1 audio cost")
    cap_pass = max(costs) <= plan["hard_wall_seconds"]
    result = measure_panels(collected, bundle, root, spec_path, ("A152",))
    panel = result["panels"]["A152"]
    eligible = cap_pass and audio_pass(panel)
    result.update(
        job=plan["job"],
        diagnostic="F1-I10-E6",
        status=(
            "BUDGET_STOP"
            if not cap_pass
            else "INCOMPLETE"
            if not panel["complete"]
            else "F1_AUDIO_PASS"
            if eligible
            else "F1_AUDIO_FAIL"
        ),
        public_candidate=eligible,
        g1_pass=False,
        g3_recipe_eligible=False,
        promotion=False,
        training=False,
        cap_pass=cap_pass,
        gpu_hours_actual=collection["gpu_hours_actual"],
        plan_sha256=sha(plan_path),
        fit_verdict_sha256=sha(fit_verdict),
        fit_support={
            **{
                key: fit[key]
                for key in (
                    "status",
                    "parent_job",
                    "epoch",
                    "inference_transform",
                    "checkpoint_adapter_sha256",
                )
            },
            "teacher_forced": {
                key: fit["teacher_forced"][key]
                for key in (
                    "complete_sources",
                    "exact_action_percent",
                )
            },
            "panels": {
                "train100": {
                    key: train
                    for key, train in fit["panels"]["train100"].items()
                    if key in ("complete", "score")
                }
            },
        },
    )
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan-path", "collected", "bundle", "root", "fit-verdict", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    result = score(**vars(parser.parse_args()))
    print(json.dumps({k: result[k] for k in ("job", "status", "public_candidate")}))


if __name__ == "__main__":
    main()
