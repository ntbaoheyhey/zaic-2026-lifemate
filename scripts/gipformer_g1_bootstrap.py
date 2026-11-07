"""Restore the measured control, apply the audited overlay, then run paired G1."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def verify_parent_requirements(reference, actual):
    def pins(text):
        result = {}
        for line in text.splitlines():
            match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([^\s]+)", line)
            if match:
                name = re.sub(r"[-_.]+", "-", match[1]).lower()
                if name != "uv":  # installer only; never imported by inference
                    result[name] = match[2]
        return result

    old, new = pins(reference), pins(actual)
    changed = sorted(
        name for name in old.keys() | new.keys() if old.get(name) != new.get(name)
    )
    if not old or changed:
        raise ValueError(
            "Parent dependency pins differ from measured control: " + ",".join(changed)
        )


def apply_overlay(control, overlay):
    manifest = json.loads((control / "package.json").read_text())
    for source in sorted(overlay.rglob("*")):
        if not source.is_file():
            continue
        name = source.relative_to(overlay).as_posix()
        destination = control / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        manifest["files_sha256"][name] = digest(destination)
    manifest["asr_backend"] = "qwen"
    write_json(control / "package.json", manifest)
    return manifest


def stage_candidate(control, candidate, native_source, plan):
    """Hardlink shared inference bytes; no second LLM copy or ASR2 metadata."""
    manifest = json.loads((control / "package.json").read_text())
    candidate.mkdir(parents=True, exist_ok=False)
    asr_prefix = manifest["asr_directory"] + "/"
    common = {
        k: v
        for k, v in manifest["files_sha256"].items()
        if not k.startswith(asr_prefix)
    }
    for name in common:
        target = candidate / name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(control / name, target)
    record = json.loads((native_source / "ASR_RUNTIME.json").read_text())
    if (
        digest(native_source / "ASR_RUNTIME.json")
        != plan["native_spec"]["manifest_sha256"]
    ):
        raise ValueError("Wrong native export")
    native_files = {
        **record["files_sha256"],
        "ASR_RUNTIME.json": plan["native_spec"]["manifest_sha256"],
    }
    target_dir = candidate / manifest["asr_directory"]
    target_dir.mkdir(parents=True, exist_ok=False)
    for name, sha in native_files.items():
        if Path(name).name != name or digest(native_source / name) != sha:
            raise ValueError("Wrong native inference bytes")
        shutil.copyfile(native_source / name, target_dir / name)
        common[asr_prefix + name] = sha
    manifest.update(
        asr_backend="gipformer",
        asr=plan["native_model"],
        native_asr=plan["native_spec"],
        files_sha256=common,
        best_id="G1-candidate-Main200-E5-Gipformer-v3-not-promoted",
        training_status="Main200 FT plus Gipformer v3 epoch2; inference evaluation only",
        conservative_tensor_total=4_608_917_047,
    )
    manifest["merged_checkpoints"].pop("asr")
    write_json(candidate / "package.json", manifest)
    return manifest


def launch(code, mode):
    if mode not in {"preflight", "full"}:
        raise ValueError("MODE must be preflight or full")
    code = Path(code)
    plan = json.loads((code / "g1-plan.json").read_text())
    work = Path("/kaggle/working")
    temporary = Path("/kaggle/temp/gipformer-g1")
    source = [
        p
        for p in Path("/kaggle/input").rglob("kaggle-manifest.json")
        if digest(p) == plan["control_payload_sha256"]
    ]
    if len(source) != 1:
        raise ValueError("Attach the exact original Main/E5 control dataset")
    with (work / "g1-frozen-setup.log").open("x") as log:
        subprocess.run(
            [sys.executable, str(code / "frozen-setup.py")],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=2400,
        )
    control = temporary / "payload/package"
    if digest(control / "package.json") != plan["control_materialized_sha256"]:
        raise ValueError("Restored control differs from its measured v1 artifact")
    # Install native dependencies only in their own interpreter after freezing
    # the parent requirements. The separate parent process is never modified.
    with (work / "g1-parent-requirements.txt").open("x") as log:
        subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=log, check=True)
    verify_parent_requirements(
        (code / "control-requirements.txt").read_text(),
        (work / "g1-parent-requirements.txt").read_text(),
    )
    apply_overlay(control, code / "overlay")
    if any(
        digest(control / name) != sha
        for name, sha in plan["protected_source_sha256"].items()
    ):
        raise ValueError(
            "Frozen controller, tools, E5 or other protected source changed"
        )
    sys.path.insert(0, str(code / "overlay/scripts"))
    from gipformer_probe_bootstrap import provision

    with (work / "g1-native-setup.log").open("x") as log:
        # The uv setup prints routine installer progress; preserve it on Kaggle.
        native = provision(code, temporary / "gipformer-runtime")
        log.write(json.dumps(native))
    write_json(temporary / "native.json", native)
    after = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
    verify_parent_requirements((work / "g1-parent-requirements.txt").read_text(), after)
    (work / "g1-parent-after-native-requirements.txt").write_text(after)
    with (work / "g1-native-requirements.txt").open("x") as log:
        subprocess.run(
            [sys.executable, "-m", "uv", "pip", "freeze", "--python", native["python"]],
            stdout=log,
            check=True,
        )
    matches = [
        p
        for p in Path("/kaggle/input").rglob("ASR_RUNTIME.json")
        if digest(p) == plan["native_spec"]["manifest_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Attach the exact Gipformer v3 output")
    candidate = temporary / "gipformer-package"
    stage_candidate(control, candidate, matches[0].parent, plan)
    for arm, package in (("asr2", control), ("gipformer", candidate)):
        shutil.copyfile(package / "package.json", work / f"g1-{arm}-package.json")
    environment = {
        **os.environ,
        "CUDA_VISIBLE_DEVICES": "0",
        "PYTHONPATH": os.pathsep.join([str(control / "src"), str(control / "scripts")]),
    }
    with (work / "g1-paired.log").open("x") as log:
        subprocess.run(
            [
                sys.executable,
                str(control / "scripts/paired_asr_audio.py"),
                "--asr2-package",
                str(control),
                "--gipformer-package",
                str(candidate),
                "--bundle",
                str(temporary / "payload/dev-a-input"),
                "--output",
                str(work / "paired-asr"),
                "--plan",
                str(code / "g1-plan.json"),
                "--native",
                str(temporary / "native.json"),
                "--mode",
                mode,
            ],
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=12000,
        )
    print((work / "paired-asr/progress.json").read_text(), flush=True)
