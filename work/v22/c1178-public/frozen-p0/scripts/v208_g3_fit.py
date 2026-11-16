"""Train and save G3 only after a measured, matching G1 recipe passes."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def recipe(config, rows):
    from v208_fit import approved_recipe

    support = config.get("g1_support", {})
    parent = support.get("config", {})
    report = support.get("report", {})
    spec = support.get("spec", {})
    checkpoint = support.get("checkpoint", {})
    panels = report.get("panels", {})
    for name, minimum in (("H150", 60), ("A152", 34.393463)):
        panel = panels.get(name, {})
        value = panel.get("score")
        if (
            panel.get("complete") is not True
            or panel.get("execution_errors") != 0
            or not isinstance(value, (float, int))
            or not math.isfinite(value)
            or not minimum <= value <= 100
        ):
            raise ValueError("G3 requires the unchanged complete G1 held-out pass")
    if (
        report.get("status") != "PASS"
        or report.get("g3_recipe_eligible") is not True
        or report.get("spec_sha256") != support.get("spec_sha256")
        or spec.get("checkpoint_complete") is not True
        or checkpoint.get("complete") is not True
        or checkpoint.get("epoch") != 1
        or checkpoint.get("sources") != len(parent.get("source_ids", []))
        or checkpoint.get("adapter_sha256") != spec.get("adapter_sha256")
        or not spec.get("adapter_sha256")
    ):
        raise ValueError("Require the evaluated complete G1 epoch-one checkpoint")
    if digest(json.dumps(spec, sort_keys=True).encode()) != support.get("spec_digest"):
        raise ValueError("G1 inference recipe changed")
    if digest(json.dumps(report, sort_keys=True).encode()) != support.get(
        "report_digest"
    ):
        raise ValueError("G1 measured verdict changed")
    parent_recipe = approved_recipe(parent, [{"id": x} for x in parent["source_ids"]])
    if parent.get("resume_directory") or parent.get("fit_arm") != "G1-B":
        raise ValueError("This G3 boundary supports a fresh epoch-one G1 recipe")
    changed = {
        "job",
        "fit_arm",
        "variant",
        "source_ids",
        "excluded_ancestry",
        "epoch_one_gate",
        "g1_support",
        "g3_manifest",
        "projected_train_seconds",
    }
    if {k: v for k, v in config.items() if k not in changed} != {
        k: v for k, v in parent.items() if k not in changed
    }:
        raise ValueError("G3 training recipe differs from measured G1")
    manifest = config.get("g3_manifest", {})
    projected = config.get("projected_train_seconds")
    ids = [row["id"] for row in rows]
    if (
        config.get("variant") != "G3"
        or config.get("fit_arm") != "G3"
        or config.get("excluded_ancestry") != []
        or "epoch_one_gate" in config
        or not ids
        or len(ids) != len(set(ids))
        or ids != config.get("source_ids")
        or len(ids) != manifest.get("sources")
        or dict(Counter(row.get("kind") for row in rows)) != manifest.get("kinds")
        or sum(bool(row.get("function_masked")) for row in rows)
        != round(len(rows) * 0.3)
        or manifest.get("g3_frozen") is not True
        or manifest.get("g1_eligible") is not False
        or manifest.get("kinds", {}).get("gold") != 1545
        or manifest.get("masked_fraction") != 0.3
        or not isinstance(projected, (int, float))
        or not math.isfinite(projected)
        or not 0 < projected <= 39600
    ):
        raise ValueError("Require frozen full G3 coverage within the existing budget")
    # Preserve the parent's cosine schedule. The CUDA trainer executes one
    # complete epoch, matching the measured epoch-one checkpoint, then saves.
    return parent_recipe


def run(stage, work, plan, deadline, env):
    from v208_fit import bounded

    stage, work = Path(stage), Path(work)
    bundle = stage / "bundle"
    config = json.loads((bundle / "config.json").read_text())
    rows = [
        json.loads(line)
        for line in (bundle / "messages.jsonl").read_text().splitlines()
    ]
    recipe(config, rows)
    if (
        plan.get("phase") != "G3"
        or plan.get("hard_wall_seconds") != config["hard_wall_seconds"]
        or not 0 < plan.get("training_seconds", 0) <= 39600
        or "continuation" in plan
    ):
        raise ValueError("G3 plan and registered train/save boundary differ")
    seconds = min(plan["training_seconds"], deadline - time.monotonic() - 600)
    if seconds < config["projected_train_seconds"]:
        raise RuntimeError("Setup left insufficient projected G3 training/save time")
    environment = dict(env, CUDA_VISIBLE_DEVICES="0")
    if config.get("lora_input_autocast", False):
        environment["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    bounded(
        [
            sys.executable,
            str(stage / "scripts/v20_g0_cuda.py"),
            "train",
            "--bundle",
            str(bundle),
            "--base",
            str(stage / "base"),
            "--output",
            str(work / "fit"),
            "--seconds",
            str(seconds),
        ],
        work / "training-001.log",
        environment,
        deadline,
    )
    path = work / "fit/training.json"
    record = json.loads(path.read_text())
    epochs = record.get("epochs", [])
    complete = (
        record.get("source_config") == config
        and len(epochs) == 1
        and epochs[0].get("epoch") == 1
        and epochs[0].get("sources") == len(rows)
        and record.get("attempts") == len(rows)
        and record.get("status") == "epoch-limit"
    )
    adapter_pins = record.get("adapter_sha256", {})
    if not {"adapter_config.json", "adapter_model.safetensors"} <= set(adapter_pins):
        complete = False
    for name, expected in adapter_pins.items():
        adapter = (work / "fit/adapter").resolve()
        path = (adapter / name).resolve()
        if (
            not path.is_relative_to(adapter)
            or not path.is_file()
            or digest(path.read_bytes()) != expected
        ):
            complete = False
    # Never run H150/A152 after their gold sources enter final training.
    result = {
        "job": plan["job"],
        "status": "COMPLETE_AWAIT_PUBLIC" if complete else "INCOMPLETE_STOP",
        "training_complete": complete,
        "training_sha256": digest(path.read_bytes()),
        "adapter_sha256": record.get("adapter_sha256", {}),
        "heldout_evaluation_run": False,
        "public_acceptance_pending": True,
        "promotion": False,
    }
    (work / "g3-training-result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def prepare(
    repo, parent_plan, collected, evaluation, verdict, candidate, projection, output
):
    from v208_prepare import seal

    repo, parent_plan, collected, evaluation, verdict, candidate, projection, output = (
        map(
            Path,
            (
                repo,
                parent_plan,
                collected,
                evaluation,
                verdict,
                candidate,
                projection,
                output,
            ),
        )
    )
    if output.exists():
        raise ValueError("Never overwrite a prepared or launched G3 attempt")
    load = lambda path: json.loads(path.read_text())
    parent = load(parent_plan)
    config = json.loads(base64.b64decode(parent["files"]["bundle/config.json"]))
    provenance = load(collected / "input-provenance.json")
    spec_path = evaluation / "g1-spec.json"
    spec, report = load(spec_path), load(verdict / "report.json")
    eval_provenance = load(evaluation / "input-provenance.json")
    collections = [
        load(folder / "collection.json") for folder in (collected, evaluation)
    ]
    for folder, receipt in zip((collected, evaluation), collections, strict=True):
        for name, expected in receipt["files_sha256"].items():
            path = (folder / name).resolve()
            if (
                not path.is_relative_to(folder.resolve())
                or digest(path.read_bytes()) != expected
            ):
                raise ValueError("Measured G1 collection changed")
        if receipt.get("cap_pass") is not True:
            raise ValueError("G1 collection exceeds its registered budget")
    if sum(r["gpu_hours_actual"] for r in collections) > 12:
        raise ValueError("G1 and its evaluation exceed the original attempt cap")
    record_path = (collected / spec["checkpoint_record"]).resolve()
    if not record_path.is_relative_to(collected.resolve()):
        raise ValueError("Checkpoint receipt escapes the G1 collection")
    checkpoint = load(record_path)
    if (
        parent.get("phase") != "G1"
        or provenance["job"] != parent["job"]
        or provenance["plan_sha256"] != digest(parent_plan.read_bytes())
        or provenance["file_pins"] != parent["pins"]
        or spec["job"] != parent["job"]
        or spec["checkpoint_record_sha256"] != digest(record_path.read_bytes())
        or spec["training_provenance_sha256"]
        != digest((collected / "input-provenance.json").read_bytes())
        or report["spec_sha256"] != digest(spec_path.read_bytes())
        or eval_provenance["spec_sha256"] != report["spec_sha256"]
        or eval_provenance["training"] is not False
        or report["alpha"] != spec["alpha"]
    ):
        raise ValueError("G1 verdict is not bound to its measured training recipe")
    report_hash = digest((verdict / "report.json").read_bytes())
    # Carry aggregate gate evidence, never per-sample local scoring details.
    report = {
        **{
            key: report[key]
            for key in ("status", "g3_recipe_eligible", "spec_sha256", "alpha")
        },
        "panels": {
            name: {key: panel[key] for key in ("complete", "score", "execution_errors")}
            for name, panel in report["panels"].items()
        },
    }
    files = {
        name: base64.b64decode(data, validate=True)
        for name, data in parent["files"].items()
    }
    if {name: digest(data) for name, data in files.items()} != parent["pins"]:
        raise ValueError("Saved G1 plan source inventory changed")
    manifest = load(candidate / "manifest.json")
    messages = (candidate / "messages.jsonl").read_bytes()
    forecast = load(projection)
    lengths = candidate / "G0-B-lengths.jsonl"
    if (
        digest(messages) != manifest["messages_sha256"]
        or forecast.get("selected_training_hours") is None
        or digest(lengths.read_bytes()) not in forecast.get("input_pins", {}).values()
    ):
        raise ValueError("Frozen candidate or measured throughput inputs changed")
    rows = [json.loads(line) for line in messages.splitlines()]
    frozen = dict(manifest, g3_frozen=True, launch_authorized=False)
    parent_config = copy.deepcopy(config)
    config.update(
        job=output.name,
        variant="G3",
        fit_arm="G3",
        source_ids=[row["id"] for row in rows],
        excluded_ancestry=[],
        g3_manifest=frozen,
        projected_train_seconds=forecast["selected_training_hours"] * 3600,
        g1_support={
            "config": parent_config,
            "report": report,
            "spec": spec,
            "checkpoint": checkpoint,
            "spec_sha256": digest(spec_path.read_bytes()),
            "spec_digest": digest(json.dumps(spec, sort_keys=True).encode()),
            "report_digest": digest(json.dumps(report, sort_keys=True).encode()),
            "local_report_sha256": report_hash,
            "parent_plan_sha256": digest(parent_plan.read_bytes()),
            "candidate_manifest_sha256": digest(
                (candidate / "manifest.json").read_bytes()
            ),
            "projection_sha256": digest(projection.read_bytes()),
        },
    )
    config.pop("epoch_one_gate", None)
    recipe(config, rows)
    for name in list(files):
        if (
            name.startswith(("g1-evaluation/", "asr/", "bundle/evaluation/"))
            or name == "bundle/asr-manifest.json"
        ):
            del files[name]
        elif name.startswith(("scripts/", "src/")):
            files[name] = (repo / name).read_bytes()
    for name in ("v208_g3_fit.py", "v208_lr_full.py"):
        files["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    files["bundle/config.json"] = json.dumps(config).encode()
    files["bundle/messages.jsonl"] = messages
    plan = {
        k: copy.deepcopy(parent[k]) for k in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G3",
        hard_wall_seconds=config["hard_wall_seconds"],
        training_seconds=39600,
        files={name: base64.b64encode(data).decode() for name, data in files.items()},
        pins={name: digest(data) for name, data in files.items()},
    )
    result = seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)
    return result | {
        "g1_pass_verified": True,
        "launch_authorized": False,
        "promotion": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "parent-plan",
        "collected",
        "evaluation",
        "verdict",
        "candidate",
        "projection",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
