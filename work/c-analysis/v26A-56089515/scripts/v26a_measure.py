"""Prepare v26 measurements from the byte-pinned F4 public source and inputs."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import shutil
import zlib
from pathlib import Path

from v22_jobs import seal
from v208_prepare_public import seal as seal_public
from v208_public import fit_receipt
from v208_public_worker import bound_public_manifest, validate_plan

from lifemate.run_io import atomic_json

FLAGS = ("recover_empty_search", "date_table", "untranslated_fallback")
OVERLAYS = (
    "src/lifemate/grounding_controller.py",
    "src/lifemate/native_agent.py",
    "src/lifemate/pipeline.py",
    "src/lifemate/cli.py",
    "scripts/submission_entrypoint.py",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def flags_for(variant):
    if variant not in {"off", "date", "recovery", "all"}:
        raise ValueError("Unknown v26 controller arm")
    return dict(
        zip(
            FLAGS,
            (
                variant in {"recovery", "all"},
                variant in {"date", "all"},
                variant == "all",
            ),
        )
    )


def revised_public(original, source, variant, job, max_recovery_calls=3):
    """Change only explicit controller flags and their pinned implementation."""
    validate_plan(original)
    if type(max_recovery_calls) is not int or not 1 <= max_recovery_calls <= 3:
        raise ValueError("Recovery cap must be an integer from one to three")
    plan = copy.deepcopy(original)
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"], validate=True))
    if spec["alpha"] != 1 or any(spec["controller"].get(k) for k in FLAGS):
        raise ValueError("Require the original alpha1 default-off parent")
    reference = json.loads(base64.b64decode(plan["files"]["reference.json"]))
    for name in OVERLAYS:
        raw = (Path(source) / name).read_bytes()
        plan["files"][name] = base64.b64encode(raw).decode()
        plan["pins"][name] = digest(raw)
        reference["source_sha256"][name] = digest(raw)
    flags = flags_for(variant)
    if variant != "off":
        spec["controller"].update(flags, max_recovery_calls=max_recovery_calls)
    raw = (json.dumps(spec) + "\n").encode()
    plan["files"]["spec.json"] = base64.b64encode(raw).decode()
    plan["pins"]["spec.json"] = digest(raw)
    reference.update(spec_sha256=digest(raw), fit_receipt=fit_receipt(spec))
    raw = (json.dumps(reference) + "\n").encode()
    plan["files"]["reference.json"] = base64.b64encode(raw).decode()
    plan["pins"]["reference.json"] = digest(raw)
    plan.update(
        job=job,
        hard_wall_seconds=11520,
        v26_authorization="USER-APPROVED v26-A A3",
        v26_flags=flags,
        v26_input_binding={
            "reference_sha256": original["pins"]["reference.json"],
            "spec_sha256": original["pins"]["spec.json"],
        },
    )
    if "paired_shard" in plan:
        pair = plan["paired_shard"]
        for key in (
            "files",
            "pins",
            "hard_wall_seconds",
            "v26_authorization",
            "v26_flags",
            "v26_input_binding",
        ):
            pair[key] = copy.deepcopy(plan[key])
        pair["job"] = job + "-p1"
    validate_plan(plan)
    return plan


def evaluation_asset(plan, asset_path):
    asset_path = Path(asset_path)
    record = next(a for a in plan["external_assets"] if a["name"] == asset_path.name)
    packed = asset_path.read_bytes()
    if digest(packed) != record["sha256"]:
        raise ValueError("The original evaluation asset changed")
    entries = json.loads(zlib.decompress(packed))
    selected = {n: v for n, v in entries.items() if n.startswith("g1-evaluation/")}
    if not selected or any("scoring" in n for n in selected):
        raise ValueError("Require label-free original evaluation inputs")
    for name, encoded in selected.items():
        if digest(base64.b64decode(encoded, validate=True)) != plan["pins"][name]:
            raise ValueError("Evaluation input differs from its original pin")
    manifest = base64.b64decode(selected["g1-evaluation/manifest.json"])
    if (
        digest(manifest)
        != plan["config"]["evaluation_spec"]["evaluation_manifest_sha256"]
    ):
        raise ValueError("Original evaluation manifest changed")
    if any("scoring" in n for n in json.loads(manifest)["files_sha256"]):
        raise ValueError("Evaluation manifest contains labels")
    return selected


def evaluation_directory(plan, directory):
    """Read only original evaluation pins, never a sibling scoring payload."""
    directory = Path(directory).resolve()
    selected = {}
    for name, pin in plan["pins"].items():
        if not name.startswith("g1-evaluation/"):
            continue
        relative = Path(name).relative_to("g1-evaluation")
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or "scoring" in name:
            raise ValueError("Evaluation path escapes the label-free bundle")
        raw = path.read_bytes()
        if digest(raw) != pin:
            raise ValueError("Local evaluation file differs from the original pin")
        selected[name] = base64.b64encode(raw).decode()
    manifest_name = "g1-evaluation/manifest.json"
    if (
        manifest_name not in selected
        or digest(base64.b64decode(selected[manifest_name]))
        != plan["config"]["evaluation_spec"]["evaluation_manifest_sha256"]
    ):
        raise ValueError("Original evaluation manifest is missing or changed")
    for name in ("audio.jsonl", "gold.jsonl"):
        allowed = {
            "id",
            "context",
            "history",
            "audio" if name.startswith("audio") else "audio_text",
        }
        for line in base64.b64decode(selected["g1-evaluation/" + name]).splitlines():
            if set(json.loads(line)) - allowed:
                raise ValueError("Evaluation row contains labels or nonvisible fields")
    return selected


def bind_public_inputs(plan, input_manifests):
    shards = [plan] + ([plan["paired_shard"]] if "paired_shard" in plan else [])
    if input_manifests is None or len(input_manifests) != len(shards):
        raise ValueError("Require every original public input manifest")
    bindings = []
    for shard, path in zip(shards, input_manifests, strict=True):
        raw = Path(path).read_bytes()
        bound = bound_public_manifest(raw, shard)
        before, after = json.loads(raw), json.loads(bound)
        for key in ("reference_sha256", "spec_sha256"):
            before.pop(key)
            after.pop(key)
        if before != after:
            raise ValueError("Rebinding changed public input data or selection")
        bindings.append(
            {
                "index": shard["index"],
                "original_manifest_sha256": digest(raw),
                "bound_manifest_sha256": digest(bound),
                "input_file_pins_unchanged": True,
            }
        )
    return bindings


def bind_mid_a152(repo, plan, training_launch):
    """Measure the collected mid adapter with its original date-only stack."""
    from v26a_kaggle import current_review, sealed
    from v26a_public import bind_checkpoint, checkpoint_evidence
    from v26a_score import checked_collection

    training_launch = Path(training_launch)
    parent, pre, _ = sealed(training_launch)
    controller = "src/lifemate/grounding_controller.py"
    if (
        parent.get("mode") != "mid"
        or plan["v26_flags"] != flags_for("date")
        or plan["pins"][controller] != parent["pins"][controller]
    ):
        raise ValueError("Mid A152 requires the original date-only controller")
    current_review(repo, parent)
    collected = training_launch.parent / "collected"
    receipt = checked_collection(collected, parent["job"])
    spec, checkpoint = checkpoint_evidence(parent, collected, receipt)
    checkpoint["source_plan_sha256"] = pre["plan_sha256"]
    requested = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    plan, selected = bind_checkpoint(
        plan,
        spec,
        checkpoint,
        parent["g1_review"],
        flags_for("date"),
        requested["controller"]["max_recovery_calls"],
    )
    if selected != spec:
        raise ValueError("Mid A152 must preserve its exact training evaluation spec")
    plan["g1_measurement"] = "date_only_A152"
    return plan, selected


def prepare(
    repo,
    source,
    original_path,
    output,
    variant,
    panel,
    evaluation_plan=None,
    asset=None,
    evaluation_directory_path=None,
    max_recovery_calls=3,
    input_manifests=None,
    training_launch=None,
):
    repo, source, output = map(Path, (repo, source, output))
    if output.exists():
        raise ValueError("Preserve the existing sealed measurement")
    original = load(original_path)
    job = output.parent.name
    plan = revised_public(original, source, variant, job, max_recovery_calls)
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    if training_launch is not None:
        if panel != "A152" or variant != "date":
            raise ValueError("Standalone G1 checkpoint measurement is date-only A152")
        plan, spec = bind_mid_a152(repo, plan, training_launch)
    if panel == "public":
        bindings = bind_public_inputs(plan, input_manifests)
        pre = seal_public(
            plan, (source / "scripts/v208_public_worker.py").read_bytes(), output
        )
        pre["samples"] = 634 if "paired_shard" in plan else 317
        pre["input_bindings"] = bindings
    else:
        from v22_assets import externalize

        inputs = (
            evaluation_directory(load(evaluation_plan), evaluation_directory_path)
            if evaluation_directory_path is not None
            else evaluation_asset(load(evaluation_plan), asset)
        )
        if (
            digest(base64.b64decode(inputs["g1-evaluation/manifest.json"]))
            != spec["evaluation_manifest_sha256"]
        ):
            raise ValueError("A152 must retain the selected F4 evaluation manifest")
        files = {**plan["files"], **inputs}
        name = "scripts/v26a_a152_worker.py"
        files[name] = base64.b64encode(
            (Path(__file__).with_name("v26a_a152_worker.py")).read_bytes()
        ).decode()
        checkpoint_fields = {
            k: plan[k]
            for k in ("g1_checkpoint", "g1_review", "g1_measurement")
            if k in plan
        }
        plan = {
            "job": job,
            "authorization": "USER-APPROVED v26-A A3",
            "training": False,
            "promotion": False,
            "hard_wall_seconds": 5400,
            "samples": 152,
            "model": plan["model"],
            "packages": plan["packages"],
            "v26_flags": flags_for(variant),
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "files": files,
            "pins": {n: digest(base64.b64decode(raw)) for n, raw in files.items()},
            **checkpoint_fields,
        }
        from v26a_a152_worker import validate

        validate(plan)
        plan = externalize(plan, output.parent / "shared-assets")
        pre = seal(
            plan, (Path(__file__).with_name("v26a_a152_worker.py")).read_bytes(), output
        )
        pre["samples"] = 152
    pre.update(
        passed=True,
        panel=panel,
        variant=variant,
        flags=flags_for(variant),
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        source_overlay_sha256={n: digest((source / n).read_bytes()) for n in OVERLAYS},
        original_plan_sha256=digest(Path(original_path).read_bytes()),
        checkpoint_spec=spec,
    )
    atomic_json(output / "cpu-preflight.json", pre)
    if shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve the 80 GiB disk reserve")
    return {k: pre[k] for k in ("job", "panel", "variant", "samples", "plan_sha256")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "source", "original-path", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument(
        "--variant", choices=("off", "date", "recovery", "all"), required=True
    )
    p.add_argument("--panel", choices=("public", "A152"), required=True)
    p.add_argument("--evaluation-plan", type=Path)
    p.add_argument("--training-launch", type=Path)
    p.add_argument("--asset", type=Path)
    p.add_argument("--evaluation-directory-path", type=Path)
    p.add_argument("--input-manifests", type=Path, nargs="+")
    p.add_argument("--max-recovery-calls", type=int, choices=(1, 2, 3), default=3)
    args = p.parse_args()
    if args.panel == "A152" and (
        args.evaluation_plan is None
        or (args.asset is None and args.evaluation_directory_path is None)
    ):
        p.error(
            "A152 requires the original evaluation plan and pinned asset or directory"
        )
    print(json.dumps(prepare(**vars(args))))


if __name__ == "__main__":
    main()
