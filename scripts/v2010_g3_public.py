"""Authorize G3 public inference from clean G1 support and a complete guarded fit."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
from pathlib import Path

from v2010_g3 import checked_collection, digest, recipe
from v2010_stable import fingerprint, guard_verdict, sha

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def require_final(reference, spec):
    """Final-training probes never substitute for the source arm's clean gate."""
    support = reference["g3_support"]
    config, checkpoint = support["config"], support["checkpoint"]
    recipe(config, support["source_rows"])
    report, receipt = support["guard"], support["resume_receipt"]
    collection, wall = support["collection"], support["wall"]
    costs = [
        collection["gpu_hours_actual"] * 3600,
        wall["elapsed_seconds"],
        support["prior_charged_seconds"],
    ]
    if any(not math.isfinite(value) or value < 0 for value in costs):
        raise ValueError("Invalid measured G3 cost")
    charged = max(costs[:2]) + costs[2]
    remaining = math.floor(43200 - charged)
    state = checkpoint["guard"]
    count = len(config["source_ids"])
    parent_spec = config["g1_support"]["spec"]
    caps = reference["public_shard_caps_seconds"]
    if (
        reference.get("final_training") != "G3"
        or reference.get("training") is not False
        or reference.get("promotion") is not False
        or reference.get("diagnostic") is not None
        or reference.get("quality")
        != {
            "status": "G3_TRAINING_COMPLETE",
            "public_candidate": True,
            "g1_pass": False,
            "heldout_reused_for_final_training": True,
        }
        or checkpoint.get("complete") is not True
        or checkpoint.get("epoch") != 1
        or checkpoint.get("sources") != count
        or checkpoint.get("next_position") != {"epoch": 1, "cursor": 0}
        or checkpoint["adapter_sha256"] != spec["adapter_sha256"]
        or not {"adapter_config.json", "adapter_model.safetensors"}
        <= set(spec["adapter_sha256"])
        or state["fingerprint"] != fingerprint(config)
        or state["sources_seen"] != count
        or state["cursor"] != count
        or state["epoch"] != 0
        or guard_verdict(support["probe"], state) != "CONTINUE"
        or report.get("g3_training_complete") is not True
        or report.get("guard_status") != "CONTINUE"
        or report.get("probe_scope") != "training_diagnostic"
        or report.get("g1_pass") is not False
        or report.get("sources_seen") != count
        or report.get("epoch_complete") is not True
        or report.get("next_position") != checkpoint["next_position"]
        or report["job"] != config["job"]
        or collection["job"] != config["job"]
        or report["charged_seconds"] != charged
        or report["remaining_seconds"] != remaining
        or wall["hard_budget_seconds"] != config["hard_wall_seconds"]
        or max(costs[:2]) > config["hard_wall_seconds"]
        or receipt["fingerprint"] != fingerprint(config)
        or receipt["next_position"] != checkpoint["next_position"]
        or receipt["files_sha256"]["training.json"] != spec["checkpoint_record_sha256"]
        or any(
            receipt["files_sha256"].get("adapter/" + name) != expected
            for name, expected in spec["adapter_sha256"].items()
        )
        or spec.get("job") != config["job"]
        or spec.get("checkpoint_complete") is not True
        or spec.get("checkpoint_record") != "fit/training.json"
        or spec.get("adapter_directory") != "fit/adapter"
        or spec.get("alpha") != 1.0
        or any(
            spec.get(key) != parent_spec[key]
            for key in (
                "controller",
                "base_sha256",
                "asr_sha256",
                "asr_manifest_sha256",
                "inference_transform",
            )
        )
        or reference["fit_receipt"] != digest(spec)
        or len(caps) != 2
        or any(type(cap) is not int or not 0 < cap <= 14400 for cap in caps)
        or sum(caps)
        > min(remaining, config["g3_projection"]["public_evaluation_seconds"])
        or remaining < config["g3_projection"]["public_evaluation_seconds"]
    ):
        raise ValueError(
            "G3 public requires complete guarded training and its twelve-hour budget"
        )


def require_shard_budget(reference, index, cap):
    if reference.get("final_training") != "G3":
        return
    if (
        type(index) is not int
        or index not in (0, 1)
        or type(cap) is not int
        or not 0 < cap <= reference["public_shard_caps_seconds"][index]
    ):
        raise ValueError("Public shard exceeds its reserved G3 budget")


def prepare(parent_plan, collected, guard, repo, output):
    """Validate local evidence before exporting metadata and reading public input."""
    from v2010_score import boundary

    parent_plan, collected, guard, repo, output = map(
        Path, (parent_plan, collected, guard, repo, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a G3 public reference")
    plan = load(parent_plan)
    files = {k: base64.b64decode(v, validate=True) for k, v in plan["files"].items()}
    if {k: hashlib.sha256(v).hexdigest() for k, v in files.items()} != plan["pins"]:
        raise ValueError("G3 sealed source changed")
    config = json.loads(files["bundle/config.json"])
    rows = [json.loads(line) for line in files["bundle/messages.jsonl"].splitlines()]
    recipe(config, rows)
    provenance = load(collected / "input-provenance.json")
    collection = checked_collection(collected)
    training = load(collected / "fit/training.json")
    report, probe = load(guard / "report.json"), load(guard / "h20.json")
    wall = load(collected / "wall-result.json")
    expected = boundary(
        plan,
        config,
        training,
        [
            json.loads(line)
            for line in (collected / "fit/steps.jsonl").read_text().splitlines()
        ],
        probe,
        collection,
        wall,
    )
    receipt = load(collected / "fit/resume-receipt.json")
    if (
        plan.get("phase") != "G3"
        or provenance["job"] != plan["job"]
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != plan["pins"]
        or report["plan_sha256"] != sha(parent_plan)
        or report["receipt_sha256"] != sha(collected / "fit/resume-receipt.json")
        or report["quality_sha256"] != sha(guard / "h20.json")
        or any(report.get(key) != value for key, value in expected.items())
    ):
        raise ValueError("G3 final guard differs from the retained training evidence")
    spec = copy.deepcopy(config["g1_support"]["spec"])
    spec.pop("evaluation_manifest_sha256", None)
    spec.update(
        job=plan["job"],
        adapter_directory="fit/adapter",
        checkpoint_record="fit/training.json",
        checkpoint_record_sha256=sha(collected / "fit/training.json"),
        adapter_sha256=training["adapter_sha256"],
        training_provenance_sha256=sha(collected / "input-provenance.json"),
        base_sha256=provenance["base_pins"],
        checkpoint_complete=training["complete"],
        skipped_steps=training["skipped_steps"],
    )
    allowance = math.floor(
        min(
            report["remaining_seconds"],
            config["g3_projection"]["public_evaluation_seconds"],
        )
    )
    source = {
        k: v for k, v in plan["pins"].items() if k.startswith(("scripts/", "src/"))
    }
    reference = {
        "final_training": "G3",
        "training": False,
        "promotion": False,
        "model": plan["model"],
        "packages": plan["packages"],
        "template_sha256": plan["template_sha256"],
        "source_sha256": source,
        "fit_receipt": digest(spec),
        "public_shard_caps_seconds": [
            min(14400, allowance // 2),
            min(14400, allowance - allowance // 2),
        ],
        "quality": {
            "status": "G3_TRAINING_COMPLETE",
            "public_candidate": True,
            "g1_pass": False,
            "heldout_reused_for_final_training": True,
        },
        "g3_support": {
            "config": config,
            "source_rows": [
                {
                    k: r[k]
                    for k in ("id", "parent_id", "kind", "function_masked")
                    if k in r
                }
                for r in rows
            ],
            "checkpoint": {
                k: training[k]
                for k in (
                    "complete",
                    "epoch",
                    "sources",
                    "next_position",
                    "adapter_sha256",
                    "guard",
                )
            },
            "guard": report,
            "resume_receipt": receipt,
            "collection": {k: collection[k] for k in ("job", "gpu_hours_actual")},
            "wall": wall,
            "probe": {
                "samples": 20,
                **{k: probe[k] for k in ("complete", "score", "timeouts")},
            },
            "prior_charged_seconds": plan.get("continuation", {}).get(
                "charged_seconds", 0
            ),
        },
    }
    require_final(reference, spec)
    from v20_g1_evaluate import verify_files

    verify_files(repo, source)
    output.mkdir(parents=True)
    atomic_json(output / "spec.json", spec)
    reference["spec_sha256"] = sha(output / "spec.json")
    atomic_json(output / "reference.json", reference)
    return {
        "job": plan["job"],
        "public_shard_caps_seconds": reference["public_shard_caps_seconds"],
        "promotion": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent-plan", "collected", "guard", "repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
