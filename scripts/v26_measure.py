"""Prepare v26 measurements from byte-pinned parent public source and inputs."""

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
    if variant not in {"off", "recovery", "recovery-date", "all"}:
        raise ValueError("Unknown v26 controller arm")
    return dict(
        zip(
            FLAGS,
            (variant != "off", variant in {"recovery-date", "all"}, variant == "all"),
        )
    )


def revised_public(
    original,
    source,
    variant,
    job,
    max_recovery_calls=3,
    stage="D3",
    public_wall_seconds=11520,
):
    """Change only explicit controller flags and their pinned implementation."""
    if stage not in ("D3", "D4"):
        raise ValueError("Require the authorized D3 or D4 measurement stage")
    validate_plan(original)
    if type(max_recovery_calls) is not int or not 1 <= max_recovery_calls <= 3:
        raise ValueError("Recovery cap must be an integer from one to three")
    if type(public_wall_seconds) is not int or not 0 < public_wall_seconds <= 11520:
        raise ValueError("Public wall cap must be a positive integer at most 11520")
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
        hard_wall_seconds=public_wall_seconds,
        v26_authorization=f"USER-APPROVED v26-D {stage}",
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


def prepare(
    repo,
    source,
    original_path,
    output,
    variant,
    panel,
    evaluation_plan=None,
    asset=None,
    max_recovery_calls=3,
    input_manifests=None,
    stage="D3",
    public_wall_seconds=11520,
):
    repo, source, output = map(Path, (repo, source, output))
    if output.exists():
        raise ValueError("Preserve the existing sealed measurement")
    original = load(original_path)
    job = output.parent.name
    plan = revised_public(
        original, source, variant, job, max_recovery_calls, stage, public_wall_seconds
    )
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    bindings = []
    if panel == "public":
        shards = [plan] + ([plan["paired_shard"]] if "paired_shard" in plan else [])
        if input_manifests is None or len(input_manifests) != len(shards):
            raise ValueError(
                "Public preparation needs each pinned original input manifest"
            )
        for shard, path in zip(shards, input_manifests, strict=True):
            raw = Path(path).read_bytes()
            bound = bound_public_manifest(raw, shard)
            before, after = json.loads(raw), json.loads(bound)
            for key in ("reference_sha256", "spec_sha256"):
                before.pop(key)
                after.pop(key)
            if before != after:
                raise ValueError(
                    "Manifest rebinding changed public inputs or selection"
                )
            bindings.append(
                {
                    "index": shard["index"],
                    "original_manifest_sha256": digest(raw),
                    "bound_manifest_sha256": digest(bound),
                    "original_contract": shard["v26_input_binding"],
                    "bound_contract": {
                        "reference_sha256": shard["pins"]["reference.json"],
                        "spec_sha256": shard["pins"]["spec.json"],
                    },
                    "input_file_pins_unchanged": True,
                }
            )
        pre = seal_public(
            plan, (source / "scripts/v208_public_worker.py").read_bytes(), output
        )
        pre["samples"] = 634 if "paired_shard" in plan else 317
    else:
        from v22_assets import externalize

        inputs = evaluation_asset(load(evaluation_plan), asset)
        if (
            digest(base64.b64decode(inputs["g1-evaluation/manifest.json"]))
            != spec["evaluation_manifest_sha256"]
        ):
            raise ValueError("A152 must retain the selected F4 evaluation manifest")
        files = {**plan["files"], **inputs}
        name = "scripts/v26_a152_worker.py"
        files[name] = base64.b64encode((source / name).read_bytes()).decode()
        plan = {
            "job": job,
            "authorization": plan["v26_authorization"],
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
        }
        plan = externalize(plan, output.parent / "shared-assets")
        pre = seal(plan, (source / name).read_bytes(), output)
        pre["samples"] = 152
    pre.update(
        passed=True,
        stage=stage,
        panel=panel,
        variant=variant,
        flags=flags_for(variant),
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        source_overlay_sha256={n: digest((source / n).read_bytes()) for n in OVERLAYS},
        original_plan_sha256=digest(Path(original_path).read_bytes()),
        checkpoint_spec=spec,
        input_manifest_bindings=bindings,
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
        "--variant", choices=("off", "recovery", "recovery-date", "all"), required=True
    )
    p.add_argument("--panel", choices=("public", "A152"), required=True)
    p.add_argument("--evaluation-plan", type=Path)
    p.add_argument("--asset", type=Path)
    p.add_argument("--max-recovery-calls", type=int, choices=(1, 2, 3), default=3)
    p.add_argument("--input-manifests", type=Path, nargs="+")
    p.add_argument("--stage", choices=("D3", "D4"), default="D3")
    p.add_argument("--public-wall-seconds", type=int, default=11520)
    args = p.parse_args()
    if args.panel == "A152" and (args.evaluation_plan is None or args.asset is None):
        p.error("A152 requires the original evaluation plan and asset")
    print(json.dumps(prepare(**vars(args))))


if __name__ == "__main__":
    main()
