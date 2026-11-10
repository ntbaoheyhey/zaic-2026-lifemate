"""V20 G0-R: recovered R2 alpha1/0.35 on A152 and H50 under one 1.5-hour cap."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def restore_flat_r2(inputs, stage, spec):
    """Restore an explicitly transferred final adapter with unchanged byte pins."""
    runs = [
        p
        for p in Path(inputs).rglob("r2-run.json")
        if sha(p) == spec["training_run_sha256"]
    ]
    if len(runs) != 1:
        raise ValueError(f"Require one pinned flat R2 source; found {len(runs)}")
    source = runs[0].parent
    checkpoint = spec["checkpoint"]
    import re

    if not re.fullmatch(r"checkpoint-\d{6}-\d{6}", checkpoint):
        raise ValueError("Invalid pinned R2 checkpoint name")
    files = {
        "r2-run.json": ("run.json", spec["training_run_sha256"]),
        "r2-progress.json": (checkpoint + "/progress.json", spec["progress_sha256"]),
        **{
            name: (checkpoint + "/" + name, spec["adapter_sha256"][name])
            for name in ("adapter_config.json", "adapter_model.safetensors")
        },
    }
    for name, (_, expected) in files.items():
        if not (source / name).is_file() or sha(source / name) != expected:
            raise ValueError("Transferred R2 artifact changed: " + name)
    training = Path(stage) / "restored-r2-training"
    training.mkdir()
    for name, (relative, _) in files.items():
        target = training / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source / name, target)
        except OSError:
            shutil.copyfile(source / name, target)
    return training


def resolve_input(inputs, stage, panel_pin, release_pin, archive_pin):
    candidates = [
        p.parent.parent
        for p in inputs.rglob("release.json")
        if p.parent.name == "release"
        and sha(p) == release_pin
        and (p.parent.parent / "dev-a-input/bundle.json").is_file()
        and sha(p.parent.parent / "public-input/public_test/public_test.jsonl")
        == panel_pin
    ]
    archives = [p for p in inputs.rglob("bundle.tar.gz") if sha(p) == archive_pin]
    if len(candidates) + len(archives) != 1:
        raise ValueError("Require exactly one frozen input layout")
    if archives:
        target = stage / "unpacked"
        target.mkdir()
        with tarfile.open(archives[0]) as archive:
            archive.extractall(target, filter="data")
        return resolve_input(target, stage, panel_pin, release_pin, archive_pin)
    return candidates[0]


def original_assets(source, package, meta, files, file_pins):
    """Copy inference assets, excluding the historical LLM and all demonstrations."""
    previous = source / "release/package"
    if sha(previous / "package.json") != meta["template_sha256"]:
        raise ValueError("Input package template changed")
    original = json.loads((previous / "package.json").read_text())
    excluded = (original["model_directory"] + "/",)
    if original.get("fewshot"):
        excluded += (
            original["fewshot"]["directory"] + "/",
            original["fewshot"]["original_manifest"],
        )
    for name, expected in original["files_sha256"].items():
        if name.startswith(excluded):
            continue
        path = previous / name
        if not path.exists():
            if (
                not name.startswith(original["asr_directory"] + "/")
                or path.suffix != ".safetensors"
            ):
                raise ValueError("Missing nonweight inference asset")
            continue
        if sha(path) != expected:
            raise ValueError("Original inference asset bytes changed")
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    for name, encoded in files.items():
        import base64

        content = base64.b64decode(encoded)
        if hashlib.sha256(content).hexdigest() != file_pins[name]:
            raise ValueError("Inference source bytes changed")
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return original


def evaluation_metadata(original, overrides):
    """Disable demonstrations through metadata while retaining valid limits."""
    metadata = {**original, **overrides}
    metadata.pop("fewshot", None)
    metadata.pop("retrieval_arms", None)
    metadata["merged_checkpoints"] = {
        k: v for k, v in original.get("merged_checkpoints", {}).items() if k != "model"
    }
    metadata["config"] = dict(original["config"])
    metadata["requires_model_download"] = False
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    started = time.monotonic()
    work = Path("/kaggle/working")
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    inputs = Path("/kaggle/input")
    source = resolve_input(inputs, stage, **plan["input_pins"])
    package = stage / "evaluation"
    package.mkdir()
    original = original_assets(
        source, package, plan["metadata"], plan["files"], plan["file_pins"]
    )
    spec = plan["r2_spec"]
    if plan.get("r2_flat_input"):
        training = restore_flat_r2(inputs, stage, spec)
    else:
        runs = [
            p
            for p in inputs.rglob("run.json")
            if p.parent.name == "training" and sha(p) == spec["training_run_sha256"]
        ]
        if len(runs) != 1:
            raise ValueError("Require one pinned complete R2 training run")
        training = runs[0].parent
    # Install in setup; model inference is offline in the child process.
    pins = plan["runtime_packages"]
    with (work / "install.log").open("x") as log:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "uninstall",
                "-y",
                "torchao",
                "causal-conv1d",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                *[k + "==" + v for k, v in pins.items()],
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=1500,
        )
    from huggingface_hub import snapshot_download

    base = package / original["model_directory"]
    snapshot_download(
        original["model"]["repo_id"],
        revision=original["model"]["revision"],
        local_dir=base,
        allow_patterns=list(spec["base_sha256"]),
    )
    for name, expected in spec["base_sha256"].items():
        if sha(base / name) != expected:
            raise ValueError("Original base differs from training")
    base_manifest = {
        k: original["model"][k]
        for k in ("repo_id", "revision", "base_parameter_count", "license")
    }
    (base / "download-manifest.json").write_text(
        json.dumps(base_manifest, indent=2) + "\n"
    )
    for name, expected in original["files_sha256"].items():
        if not name.startswith(original["asr_directory"] + "/"):
            continue
        target = package / name
        if not target.exists():
            matches = [
                p
                for p in inputs.rglob(target.name)
                if p.is_file() and sha(p) == expected
            ]
            if not matches:
                raise ValueError("Pinned ASR weights not mounted")
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(matches[0], target)
            except OSError:
                shutil.copyfile(matches[0], target)
        if sha(target) != expected:
            raise ValueError("ASR artifact changed")
    metadata = evaluation_metadata(original, plan["metadata"])
    metadata["files_sha256"] = {
        str(p.relative_to(package)): sha(p)
        for p in sorted(package.rglob("*"))
        if p.is_file() and ".cache" not in p.parts and p.name != "package.json"
    }
    (package / "package.json").write_text(json.dumps(metadata, indent=2) + "\n")
    shutil.copy2(package / "package.json", work / "package.json")
    (work / "r2-spec.json").write_text(json.dumps(spec, indent=2) + "\n")
    receipt = {
        "job": plan["job"],
        "training_run_sha256": spec["training_run_sha256"],
        "source_sha256": plan["file_pins"],
        "plan_sha256": sha(args.plan),
        "no_public_phase": True,
        "no_evaluation_labels_uploaded": True,
        "merged_weights_saved": False,
        "alpha": spec["alpha"],
    }
    (work / "input-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    gold = stage / "gold"
    gold.mkdir()
    for name, encoded in plan["gold_files"].items():
        import base64

        value = base64.b64decode(encoded)
        if hashlib.sha256(value).hexdigest() != plan["gold_pins"][name]:
            raise ValueError("Gold input bytes changed")
        target = gold / name
        if not target.resolve().is_relative_to(gold.resolve()):
            raise ValueError("Unsafe gold input path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value)
    processes = []
    logs = []
    try:
        for gpu, alpha in enumerate((1.0, 0.35)):
            arm = work / ("a100" if alpha == 1 else "a035")
            arm.mkdir()
            spec_path = arm / "spec.json"
            spec_path.write_text(json.dumps(dict(spec, alpha=alpha)))
            env = dict(
                os.environ,
                CUDA_VISIBLE_DEVICES=str(gpu),
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                TOKENIZERS_PARALLELISM="false",
                PYTHONDONTWRITEBYTECODE="1",
                PYTHONPATH=str(package / "scripts") + os.pathsep + str(package / "src"),
            )
            bundle = source / "dev-a-input"
            commands = [
                [
                    sys.executable,
                    str(package / "scripts/r2_adapter_audio.py"),
                    "--package",
                    str(package),
                    "--input",
                    str(bundle / "data"),
                    "--dev-a-bundle",
                    str(bundle),
                    "--training",
                    str(training),
                    "--spec",
                    str(spec_path),
                    "--output",
                    str(arm / "a152"),
                ],
                [
                    sys.executable,
                    str(package / "scripts/v20_r2_gold.py"),
                    "--package",
                    str(package),
                    "--bundle",
                    str(gold),
                    "--training",
                    str(training),
                    "--spec",
                    str(spec_path),
                    "--output",
                    str(arm / "h50/predictions.jsonl"),
                ],
            ]
            # Each arm is sequential; the two arms use disjoint T4s.
            driver = arm / "driver.py"
            driver.write_text(
                "import subprocess\ncommands = "
                + repr(commands)
                + "\nfor command in commands: subprocess.run(command, check=True)\n"
            )
            log = (arm / "inference.log").open("x")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [sys.executable, str(driver)],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
        codes = []
        for process in processes:
            remaining = max(
                1, plan["hard_wall_seconds"] - 60 - (time.monotonic() - started)
            )
            codes.append(process.wait(timeout=remaining))
        if any(codes):
            raise RuntimeError(
                "An R2 measurement arm failed; retain all completed predictions"
            )
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for log in logs:
            log.close()
    print(
        json.dumps(
            {
                "job": plan["job"],
                "alphas": [1.0, 0.35],
                "samples_per_arm": 202,
                "scoring": "local only",
                "public_file_ready": False,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
