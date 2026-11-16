"""Prepare G1 continuation only from a verified local epoch-one decision."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import re
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parent_receipt(training, output):
    """Run on the mounted Kaggle parent; never download optimizer/weights."""
    training, output = Path(training), Path(output)
    if output.exists():
        raise ValueError("Never overwrite a parent receipt")
    provenance = json.loads((training / "input-provenance.json").read_text())
    record = json.loads((training / "fit/training.json").read_text())
    config = record["source_config"]
    if (
        config.get("fit_arm") != "G1-B"
        or record["epochs"][-1]["epoch"] != 1
        or record["epochs"][-1]["sources"] != len(config["source_ids"])
    ):
        raise ValueError("Require a complete G1 epoch-one checkpoint")
    names = ["input-provenance.json", "fit/training.json", "fit/optimizer.pt"]
    for name, expected in record["adapter_sha256"].items():
        if Path(name).name != name:
            raise ValueError("Invalid adapter filename")
        relative = "fit/adapter/" + name
        if sha(training / relative) != expected:
            raise ValueError("Parent adapter differs from its training receipt")
        names.append(relative)
    result = {
        "parent_job": provenance["job"],
        "parent_plan_sha256": provenance["plan_sha256"],
        "files_sha256": {name: sha(training / name) for name in names},
        "epoch": 1,
        "gpu_hours": 0,
    }
    output.write_text(json.dumps(result, indent=2) + "\n")
    return result


def continuation_contract(collected, parent_plan, verdict, resume_receipt):
    """Cross-check saved results without repeating inference or gate scoring."""
    from v208_score import continuation_decision, verified_plan

    collected, parent_plan, verdict = map(Path, (collected, parent_plan, verdict))
    plan, config = verified_plan(parent_plan, collected)
    decision = json.loads((verdict / "report.json").read_text())
    quality_path = verdict / "quality/report.json"
    if "recovery_context_sha256" in decision:
        from v208_recover_gate import recovered_context

        if decision["recovery_context_sha256"] != sha(
            verdict / "recovery-context.json"
        ):
            raise ValueError("Recovered continuation context changed")
        boundary, spec, wall = recovered_context(collected, parent_plan, verdict)
        spec_path = verdict / "epoch-001-spec.json"
        actual = None  # Recovered wall already charges both measured jobs.
    else:
        spec_path = collected / "epoch-001-spec.json"
        spec = json.loads(spec_path.read_text())
        boundary = json.loads((collected / "continuation-required.json").read_text())
        wall = json.loads((collected / "wall-result.json").read_text())
        actual = json.loads((collected / "collection.json").read_text())[
            "gpu_hours_actual"
        ]
    if (
        decision["job"] != plan["job"]
        or decision["plan_sha256"] != sha(parent_plan)
        or decision["spec_sha256"] != sha(spec_path)
        or decision["quality_report_sha256"] != sha(quality_path)
    ):
        raise ValueError("Continuation decision does not match saved evidence")
    expected = continuation_decision(
        json.loads(quality_path.read_text()),
        boundary,
        spec,
        wall,
        config,
        actual,
    )
    if any(decision.get(k) != v for k, v in expected.items()):
        raise ValueError("Stored continuation decision changed")
    if not expected["continuation_eligible"]:
        raise ValueError(
            "Epoch-one gate or original attempt budget forbids continuation"
        )
    receipt = json.loads(Path(resume_receipt).read_text())
    record = json.loads((collected / "fit/training.json").read_text())
    if (
        receipt["parent_job"] != plan["job"]
        or receipt["parent_plan_sha256"] != sha(parent_plan)
        or receipt["epoch"] != 1
        or record["source_config"] != config
        or record["epochs"][-1]["epoch"] != 1
        or record["epochs"][-1]["sources"] != len(config["source_ids"])
    ):
        raise ValueError("Parent resume receipt differs from the approved epoch")
    pins = {
        "input-provenance.json": sha(collected / "input-provenance.json"),
        "fit/training.json": sha(collected / "fit/training.json"),
        **{"fit/adapter/" + n: h for n, h in record["adapter_sha256"].items()},
    }
    if not {"adapter_config.json", "adapter_model.safetensors"} <= set(
        record["adapter_sha256"]
    ):
        raise ValueError("Parent adapter identity is incomplete")
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        if record["adapter_sha256"][name] != spec["adapter_sha256"][name]:
            raise ValueError("Resumed adapter differs from the evaluated checkpoint")
    actual = receipt["files_sha256"]
    if set(actual) != set(pins) | {"fit/optimizer.pt"} or any(
        actual[n] != h for n, h in pins.items()
    ):
        raise ValueError("Remote resume file inventory changed")
    if any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in actual.values()):
        raise ValueError("Invalid parent digest")
    return {
        "parent_job": plan["job"],
        "parent_plan_sha256": sha(parent_plan),
        "decision_sha256": sha(verdict / "report.json"),
        "files_sha256": actual,
        "base_sha256": spec["base_sha256"],
        "start_epoch": 2,
        "original_attempt_cap_seconds": expected["original_attempt_cap_seconds"],
        "prior_charged_seconds": expected["charged_seconds"],
        "remaining_seconds": expected["remaining_seconds"],
        "epoch_one_gate": "CONTINUE",
        "inference_transform": spec.get("inference_transform", "unmerged"),
    }


def locate_parent(input_root, plan):
    """Resolve exactly one immutable parent, including optimizer and RNG state."""
    contract = plan["continuation"]
    if (
        contract["epoch_one_gate"] != "CONTINUE"
        or contract["start_epoch"] != 2
        or contract["original_attempt_cap_seconds"] > 43200
        or not 0 < plan["hard_wall_seconds"] <= contract["remaining_seconds"]
        or plan["hard_wall_seconds"] + contract["prior_charged_seconds"]
        > contract["original_attempt_cap_seconds"]
    ):
        raise ValueError("Continuation exceeds its approved boundary or budget")
    matches = []
    for receipt in Path(input_root).rglob("input-provenance.json"):
        root = receipt.parent
        if sha(receipt) != contract["files_sha256"]["input-provenance.json"]:
            continue
        for name, expected in contract["files_sha256"].items():
            target = root / name
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Parent path escapes mounted source")
            if not target.is_file() or sha(target) != expected:
                raise ValueError("Pinned parent file missing or changed: " + name)
        matches.append(root / "fit")
    if len(matches) != 1:
        raise ValueError("Require exactly one pinned parent checkpoint mount")
    return matches[0]


def prepare(repo, collected, parent_plan, verdict, resume_receipt, output):
    from v208_prepare import digest, seal

    repo, output = Path(repo), Path(output)
    contract = continuation_contract(collected, parent_plan, verdict, resume_receipt)
    original = json.loads(Path(parent_plan).read_text())
    plan = copy.deepcopy(original)
    config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
    config.update(job=output.name, hard_wall_seconds=contract["remaining_seconds"])
    changes = {"bundle/config.json": json.dumps(config).encode()}
    for name in (
        "v208_fit.py",
        "v208_continue.py",
        "v20_g1_evaluate.py",
        "v20_prepare_g1_eval_spec.py",
        "v208_merge_probe.py",
    ):
        changes["scripts/" + name] = (repo / "scripts" / name).read_bytes()
    for name, content in changes.items():
        plan["files"][name] = base64.b64encode(content).decode()
        plan["pins"][name] = digest(content)
    plan.update(
        job=output.name,
        hard_wall_seconds=contract["remaining_seconds"],
        training_seconds=min(39600, contract["remaining_seconds"]),
        continuation=contract,
    )
    report = seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)
    report.update(continuation=contract, launch_authorized=False)
    # Source attachment, private sharing and live inventory still precede a push.
    (output / "continuation-preflight.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    receipt = sub.add_parser("parent-receipt")
    receipt.add_argument("--training", type=Path, required=True)
    receipt.add_argument("--output", type=Path, required=True)
    prepare_parser = sub.add_parser("prepare")
    for name in (
        "repo",
        "collected",
        "parent-plan",
        "verdict",
        "resume-receipt",
        "output",
    ):
        prepare_parser.add_argument("--" + name, type=Path, required=True)
    args = vars(parser.parse_args())
    mode = args.pop("mode")
    result = parent_receipt(**args) if mode == "parent-receipt" else prepare(**args)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
