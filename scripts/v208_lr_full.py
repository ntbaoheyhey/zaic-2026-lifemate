"""Prepare a full G1 lower-rate attempt only after the measured I13 pilot passes."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
import re
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_digest(ids):
    return digest(json.dumps(ids, separators=(",", ":")).encode())


def validate_support(config):
    """Apply the registered pilot gate, without turning it into a G1 pass."""
    support = config.get("pilot_support", {})
    report = support.get("report", {})
    panel = report.get("h50", {})
    numeric = [
        report.get(key)
        for key in (
            "baseline_last200_mean_loss",
            "pilot_last200_mean_loss",
            "loss_threshold",
            "gpu_hours_actual",
            "wall_seconds",
        )
    ] + [panel.get("score")]
    if not all(
        isinstance(x, (int, float)) and math.isfinite(x) and x >= 0 for x in numeric
    ):
        raise ValueError("Missing or nonfinite I13 pilot evidence")
    ids = config.get("source_ids", [])
    if (
        config.get("fit_arm") != "G1-B"
        or config.get("learning_rate") != 5e-5
        or config.get("rank") != 64
        or config.get("lora_input_autocast") is not True
        or config.get("resume_directory")
        or len(ids) != 3267
        or len(set(ids)) != 3267
        or support.get("full_source_ids_sha256") != source_digest(ids)
        or report.get("status") != "PASS"
        or report.get("full_fit_pilot_pass") is not True
        or report.get("training_sources") != 1600
        or report.get("finite_losses") is not True
        or report.get("cap_pass") is not True
        or panel.get("complete") is not True
        or panel.get("score") < 50
        or panel.get("execution_errors") != 0
        or report["loss_threshold"] != report["baseline_last200_mean_loss"] / 2
        or report["pilot_last200_mean_loss"] > report["loss_threshold"]
        or report["gpu_hours_actual"] > 4
        or report["wall_seconds"] > 14400
        or any(
            report.get(k) is not False
            for k in ("g1_pass", "g3_recipe_eligible", "promotion")
        )
        or any(
            not re.fullmatch(r"[0-9a-f]{64}", support.get(k, ""))
            for k in ("pilot_plan_sha256", "pilot_report_sha256")
        )
        or report.get("plan_sha256") != support["pilot_plan_sha256"]
    ):
        raise ValueError("Full lower-rate G1 requires the unchanged passed I13 pilot")


def prepare(repo, baseline_plan, pilot_plan, collected, verdict, output):
    from v208_fit import approved_recipe
    from v208_lr_pilot import recipe
    from v208_prepare import seal
    from v208_score_lr import pilot_verdict, read_steps

    repo, baseline_plan, pilot_plan, collected, verdict, output = map(
        Path, (repo, baseline_plan, pilot_plan, collected, verdict, output)
    )
    if output.exists():
        raise ValueError("Never overwrite prepared or launched inputs")
    load = lambda path: json.loads(Path(path).read_text())
    original, pilot = load(baseline_plan), load(pilot_plan)
    decode = lambda plan, name: base64.b64decode(plan["files"][name])
    config = json.loads(decode(original, "bundle/config.json"))
    pilot_config = json.loads(decode(pilot, "bundle/config.json"))
    pilot_rows = [
        json.loads(line) for line in decode(pilot, "bundle/messages.jsonl").splitlines()
    ]
    recipe(pilot_config, pilot_rows)
    provenance = load(collected / "input-provenance.json")
    collection = load(collected / "collection.json")
    training = load(collected / "fit/training.json")
    report_path = verdict / "report.json"
    report = load(report_path)
    baseline = repo / "outputs/kaggle" / original["job"] / "collected"
    if (
        pilot_config["baseline_parent_job"] != original["job"]
        or pilot_config["baseline_plan_sha256"] != digest(baseline_plan.read_bytes())
        or pilot_config["parent_source_ids"] != config["source_ids"]
        or provenance["job"] != pilot["job"]
        or provenance["plan_sha256"] != digest(pilot_plan.read_bytes())
        or provenance["file_pins"] != pilot["pins"]
        or training["source_config"] != pilot_config
        or collection["job"] != pilot["job"]
        or report["job"] != pilot["job"]
        or report["plan_sha256"] != provenance["plan_sha256"]
    ):
        raise ValueError("Pilot provenance differs from the full-data parent")
    required_files = {
        "fit/steps.jsonl",
        "fit/training.json",
        "probe/h50.jsonl",
        "input-provenance.json",
        "wall-result.json",
    }
    if not required_files <= set(collection["files_sha256"]):
        raise ValueError("Pilot collection lacks the measured evidence pins")
    for name, expected in collection["files_sha256"].items():
        relative = Path(name)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or digest((collected / relative).read_bytes()) != expected
        ):
            raise ValueError("Collected pilot evidence changed")
    expected = pilot_verdict(
        pilot_config["source_ids"],
        read_steps(collected / "fit/steps.jsonl"),
        read_steps(baseline / "fit/steps.jsonl"),
        load(verdict / "h50.json"),
        collection["gpu_hours_actual"],
        load(collected / "wall-result.json")["elapsed_seconds"],
    )
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("Stored pilot verdict differs from its measured evidence")
    config.update(
        job=output.name,
        learning_rate=5e-5,
        hard_wall_seconds=43200,
        pilot_support={
            "pilot_plan_sha256": provenance["plan_sha256"],
            "pilot_report_sha256": digest(report_path.read_bytes()),
            "full_source_ids_sha256": source_digest(config["source_ids"]),
            "report": report,
        },
    )
    config.pop("resume_directory", None)
    rows = [
        json.loads(line)
        for line in decode(original, "bundle/messages.jsonl").splitlines()
    ]
    approved_recipe(config, rows)
    plan = copy.deepcopy(original)
    plan.pop("continuation", None)
    replacements = {
        name: (repo / name).read_bytes()
        for name in plan["files"]
        if name.startswith(("scripts/", "src/"))
    }
    for name in ("v208_lr_full.py", "v208_merge_probe.py"):
        replacements["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    replacements["bundle/config.json"] = json.dumps(config).encode()
    for name, data in replacements.items():
        plan["files"][name] = base64.b64encode(data).decode()
        plan["pins"][name] = digest(data)
    plan.update(
        job=output.name,
        hard_wall_seconds=43200,
        training_seconds=32400,
        inference_transform="untied-merge-cache-i10",
    )
    result = seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)
    return result | {"pilot_pass_verified": True, "launch_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "baseline-plan",
        "pilot-plan",
        "collected",
        "verdict",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
