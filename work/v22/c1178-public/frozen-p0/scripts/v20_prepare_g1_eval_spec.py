"""Bind collected epoch receipts to the exact G1 recipe, base and ASR2."""

from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

from submission_entrypoint import runtime_config
from v20_g1_evaluate import inference_stack, sha
from v20_train_core import fit_recipe

from lifemate.run_io import atomic_json


def prepare(
    collected,
    plan_path,
    checkpoint,
    bundle,
    asr_manifest,
    alpha,
    output,
    *,
    inference_transform="unmerged",
):
    inference_stack({"inference_transform": inference_transform})
    collected, plan_path, bundle, asr_manifest, output = map(
        Path, (collected, plan_path, bundle, asr_manifest, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a checkpoint evaluation spec")
    plan = json.loads(plan_path.read_text())
    alphas = (
        (0.35, 0.5, 0.7, 1.0)
        if plan.get("authorization") == "USER-APPROVED v21"
        else (0.5, 0.75, 1.0)
    )
    if alpha not in alphas or not re.fullmatch(r"epoch-\d{3}|adapter", checkpoint):
        raise ValueError("Require a retained G1 checkpoint and registered alpha")
    provenance_path = collected / "input-provenance.json"
    provenance = json.loads(provenance_path.read_text())
    if plan.get("phase") != "G1" or (
        provenance["job"] != plan["job"]
        or provenance["plan_sha256"] != sha(plan_path)
        or provenance["file_pins"] != plan["pins"]
    ):
        raise ValueError("Collected checkpoint does not belong to the approved G1 run")
    config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
    messages = [
        json.loads(line)
        for line in base64.b64decode(
            plan["files"]["bundle/messages.jsonl"]
        ).splitlines()
    ]
    fit_recipe(config, messages)
    runtime_config(config["controller"])
    record_name = (
        f"fit/{checkpoint}/progress.json"
        if checkpoint != "adapter"
        else "fit/training.json"
    )
    record_path = collected / record_name
    record = json.loads(record_path.read_text())
    if checkpoint != "adapter" and record["epoch"] != int(checkpoint[-3:]):
        raise ValueError("Checkpoint directory and saved epoch disagree")
    asr = json.loads(asr_manifest.read_text())
    if not asr.get("training_completed") or not asr.get("files_sha256"):
        raise ValueError("ASR2 must be the retained completed export")
    if not {"adapter_config.json", "adapter_model.safetensors"} <= set(
        record["adapter_sha256"]
    ):
        raise ValueError("Saved checkpoint has no complete adapter identity")
    spec = {
        "job": plan["job"],
        "adapter_directory": f"fit/{checkpoint}",
        "checkpoint_record": record_name,
        "checkpoint_record_sha256": sha(record_path),
        "adapter_sha256": record["adapter_sha256"],
        "training_provenance_sha256": sha(provenance_path),
        "base_sha256": provenance["base_pins"],
        "asr_sha256": asr["files_sha256"],
        "asr_manifest_sha256": sha(asr_manifest),
        "evaluation_manifest_sha256": sha(bundle / "manifest.json"),
        "controller": config["controller"],
        "alpha": alpha,
        "checkpoint_complete": record.get("complete", False),
        "skipped_steps": record["skipped_steps"],
    }
    if inference_transform != "unmerged":
        spec["inference_transform"] = inference_transform
    atomic_json(output, spec)
    return spec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("collected", "plan", "bundle", "asr-manifest", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--alpha", type=float, choices=(0.5, 0.75, 1.0), required=True)
    p.add_argument(
        "--inference-transform",
        choices=("unmerged", "untied-merge-i08", "untied-merge-cache-i10"),
        default="unmerged",
    )
    a = p.parse_args()
    result = prepare(
        a.collected,
        a.plan,
        a.checkpoint,
        a.bundle,
        a.asr_manifest,
        a.alpha,
        a.output,
        inference_transform=a.inference_transform,
    )
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("job", "adapter_directory", "alpha", "checkpoint_complete")
            }
        )
    )


if __name__ == "__main__":
    main()
