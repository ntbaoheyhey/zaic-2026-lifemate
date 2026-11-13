"""Fixed-epoch crossfit or final ASR jobs using the original private audio input."""

import argparse
import base64
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

from v22_asr_train import QWEN_PRETRAINED_NATIVE_SHA256, RECIPES

QWEN_METADATA = {
    "config.json",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "processor_config.json",
    "chat_template.jinja",
}


def prepare_qwen_metadata(model, output):
    """Carry the audited local processor/config, without copying any tensors."""
    files = {name: (Path(model) / name).read_bytes() for name in QWEN_METADATA}
    encoded = {name: base64.b64encode(data).decode() for name, data in files.items()}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(zlib.compress(json.dumps(encoded, sort_keys=True).encode(), 9))
    return {
        "archive_sha256": digest(output),
        "files_sha256": {
            name: hashlib.sha256(data).hexdigest() for name, data in files.items()
        },
    }


def stage_qwen_metadata(root, inputs, record):
    matches = [
        p
        for p in Path(inputs).rglob("asr2-metadata.zlib")
        if digest(p) == record["archive_sha256"]
    ]
    if len(matches) != 1 or set(record["files_sha256"]) != QWEN_METADATA:
        raise ValueError("Require the exact final ASR2 metadata overlay")
    encoded = json.loads(zlib.decompress(matches[0].read_bytes()))
    if set(encoded) != QWEN_METADATA:
        raise ValueError("Unexpected ASR2 metadata files")
    files = {
        name: base64.b64decode(value, validate=True) for name, value in encoded.items()
    }
    if any(
        hashlib.sha256(data).hexdigest() != record["files_sha256"][name]
        for name, data in files.items()
    ):
        raise ValueError("ASR2 metadata changed")
    target = Path(root) / "asr2"
    if target.is_symlink():
        raise ValueError("ASR2 metadata directory cannot be a symlink")
    target.mkdir(exist_ok=True)
    for name, data in files.items():
        path = target / name
        if path.is_symlink():
            raise ValueError("ASR2 metadata file cannot be a symlink")
        path.write_bytes(data)


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def validate(recipe, mode, seconds):
    if mode not in {"crossfit", "final"}:
        raise ValueError("Require a crossfit or final follow-up")
    all_train = recipe.get("v23_all_train", False)
    profile = recipe.get("augmentation_profile")
    selected_epochs = (1, 2, 3, 4, 6) if profile is not None else (4, 6)
    if type(all_train) is not bool or (all_train and (
        mode != "final" or recipe["candidate"] != "W-PM"
        or recipe["epochs"] not in selected_epochs
        or recipe.get("public_selected_epoch") != recipe["epochs"]
        or recipe.get("world_size", 1) != 1
        or recipe.get("batch_size", 4) != 4
    )):
        raise ValueError("v23 all-train requires the public-selected W-PM schedule")
    if profile is not None and (
        not all_train or recipe.get("augmentation_public_adopted") is not True
        or profile.get("training_scope") != "ASR_ALL5036"
        or profile.get("leak_check") != "pass"
    ):
        raise ValueError("All-train augmentation requires its public-adopted recipe")
    finish = recipe.get("finish_fixed_epochs", False)
    if type(finish) is not bool or (finish and (
        mode != "crossfit" or recipe["candidate"] != "W-PM" or recipe["epochs"] != 4
    )):
        raise ValueError("Uncapped completion is the approved four-epoch W-PM crossfit")
    # Kaggle's session ceiling is not an experiment stopping rule.
    cap = 43200 if finish else (21600 if all_train else (18000 if mode == "crossfit" else 7200))
    if not 900 <= seconds <= cap:
        raise ValueError("Follow-up exceeds its physical GPU-hour budget")
    if recipe["candidate"] not in RECIPES or type(recipe["epochs"]) is not int:
        raise ValueError("Require a known recipe and fixed epoch count")
    if not 1 <= recipe["epochs"] <= 16:
        raise ValueError("Require the completed selected epoch")
    if recipe["candidate"] == "ASR2":
        if mode != "crossfit" or recipe.get("promoted") is not False:
            raise ValueError("ASR2 is only the unpromoted crossfit fallback")
        if recipe["epochs"] != 2:
            raise ValueError("ASR2 fallback uses its retained two-epoch recipe")
    elif recipe.get("promoted") is not True:
        raise ValueError("Do not launch a follow-up before B3 promotion")
    if not recipe.get("decision_sha256") or not recipe.get("revision"):
        raise ValueError("Pin the B3 decision and pretrained revision")
    batch = recipe.get("batch_size", RECIPES[recipe["candidate"]][2])
    effective = 8 if recipe["candidate"] == "ASR2" else 16
    if type(batch) is not int or batch < 1 or effective % batch:
        raise ValueError("Microbatch must preserve the selected effective batch")
    world_size = recipe.get("world_size", 1)
    if type(world_size) is not int or world_size not in (1, 2):
        raise ValueError("Require one or two training replicas")
    if world_size == 2 and (
        mode != "final"
        or not recipe["candidate"].startswith("W-")
        or effective % (batch * world_size)
    ):
        raise ValueError("Two replicas require a final Whisper fit and global batch 16")


def first_stage_epochs(recipe):
    """Reproduce the public-selected epoch; only epoch six has a second stage."""
    return 4 if recipe.get("v23_all_train") and recipe["epochs"] == 6 else recipe["epochs"]


def commands(root, recipe, mode, output, seconds):
    validate(recipe, mode, seconds)
    root, output = Path(root), Path(output)
    candidate = recipe["candidate"]
    world_size = recipe.get("world_size", 1)
    folds = (0, 1) if mode == "crossfit" else (None,) * world_size
    result = []
    for gpu, fold in enumerate(folds):
        name = f"fold{fold}" if fold is not None else "final"
        command = [
            sys.executable,
            "-u",
            str(root / "scripts/v22_asr_train.py"),
            "--data",
            str(root / "data"),
            "--output",
            str(output / name),
            "--candidate",
            candidate,
            "--revision",
            recipe["revision"],
            "--mode",
            mode,
            "--epochs",
            str(first_stage_epochs(recipe)),
            "--max-seconds",
            str(seconds - (480 if mode == "final" else 180)),
            "--smoke-seconds",
            "600",
        ]
        if fold is not None:
            command += ["--fold", str(fold)]
        if recipe.get("finish_fixed_epochs", False):
            command.append("--finish-fixed-epochs")
        if recipe.get("v23_all_train"):
            command.append("--save-resume")
        if recipe.get("augmentation_profile"):
            command += ["--augmentation-profile", str(root / "augmentation-profile.json")]
        if "batch_size" in recipe:
            command += ["--batch-size", str(recipe["batch_size"])]
        if world_size > 1:
            command += [
                "--world-size",
                str(world_size),
                "--rank",
                str(gpu),
                "--rendezvous",
                (output / "final-rendezvous").resolve().as_uri(),
            ]
            if gpu:
                name += f"-rank{gpu}"
        if candidate in {"Q-X", "ASR2"}:
            command += [
                "--qwen-model",
                str(root / ("asr-base" if mode == "crossfit" else "asr2")),
            ]
            if mode == "crossfit":
                command.append("--crossfit-base-only")
        env = dict(
            os.environ,
            CUDA_VISIBLE_DEVICES=str(gpu),
            PYTHONPATH=os.pathsep.join([str(root / "scripts"), str(root / "src")]),
            OMP_NUM_THREADS="2",
            TOKENIZERS_PARALLELISM="false",
            PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
        )
        result.append((name, command, env))
    return result


def pristine_qwen(root):
    from huggingface_hub import snapshot_download
    from prepare_asr_hf import convert

    source = root / "asr-pretrained-original"
    pin = {
        "repo_id": "Qwen/Qwen3-ASR-0.6B",
        "revision": "5eb144179a02acc5e5ba31e748d22b0cf3e303b0",
        "base_parameter_count": 938008576,
        "license": "Apache-2.0",
    }
    snapshot_download(
        pin["repo_id"],
        revision=pin["revision"],
        local_dir=source,
        allow_patterns=["*.json", "*.txt", "*.jinja", "*.safetensors"],
    )
    (source / "download-manifest.json").write_text(json.dumps(pin))
    target = root / "asr-base"
    convert(
        source,
        target,
        {
            "base_model": pin["repo_id"],
            "base_revision": pin["revision"],
            "base_parameter_count": pin["base_parameter_count"],
        },
    )
    if digest(target / "model.safetensors") != QWEN_PRETRAINED_NATIVE_SHA256:
        raise ValueError(
            "The crossfit initialization is not the audited pretrained base"
        )


def require_completion(output, names, epochs):
    for name in names:
        path = Path(output) / name / "complete.json"
        if not path.exists():
            raise ValueError(
                "Fixed epoch did not complete; partial outputs cannot ship"
            )
        receipt = json.loads(path.read_text())
        if receipt.get("epochs") != epochs or receipt.get("smoke_passed") is not True:
            raise ValueError("Follow-up epoch or smoke receipt differs from the recipe")


def final_commands(root, output, recipe, sanity, expected):
    """No public audio enters training; both steps run after require_completion."""
    root, output = Path(root), Path(output)
    export = [
        sys.executable,
        "-u",
        str(root / "scripts/v22_asr_export.py"),
        "--final",
        str(output / ("final-six" if recipe.get("v23_all_train") and recipe["epochs"] == 6 else "final")),
        "--selection",
        str(root / "final-selection.json"),
        "--output",
        str(output / "export"),
    ]
    if recipe["candidate"] == "Q-X":
        export += ["--qwen-base", str(root / "asr2")]
    return [
        export,
        [
            sys.executable,
            "-u",
            str(root / "scripts/v22_asr_sanity.py"),
            "--model",
            str(output / "export"),
            "--root",
            str(sanity),
            "--expected",
            expected,
            "--output",
            str(output / "public-sanity"),
        ],
    ]


def final_continuation_command(root, output, recipe, seconds):
    """Keep the four-epoch LR2e-5 schedule, then reset to two epochs at LR1e-5."""
    validate(recipe, "final", 21600)
    if not recipe.get("v23_all_train") or recipe["epochs"] != 6:
        raise ValueError("Only the public-selected six-epoch all-train schedule continues")
    root, output = Path(root), Path(output)
    command = [
        sys.executable, "-u", str(root / "scripts/v22_asr_train.py"),
        "--data", str(root / "data"), "--output", str(output / "final-six"),
        "--candidate", "W-PM", "--revision", recipe["revision"],
        "--mode", "final", "--epochs", "6", "--batch-size", "4",
        "--lr-multiplier", "0.5", "--resume-checkpoint", str(output / "final/latest"),
        "--final-stage-continuation", "--save-resume",
        "--max-seconds", str(seconds), "--smoke-seconds", "600",
    ]
    if recipe.get("augmentation_profile"):
        command += ["--augmentation-profile", str(root / "augmentation-profile.json")]
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0",
               PYTHONPATH=os.pathsep.join([str(root / "scripts"), str(root / "src")]),
               OMP_NUM_THREADS="2", TOKENIZERS_PARALLELISM="false",
               PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    return command, env


def run(root, seconds):
    started = time.monotonic()
    root = Path(root).resolve()
    config = json.loads((root / "followup.json").read_text())
    recipe, mode = config["recipe"], config["mode"]
    validate(recipe, mode, config["hard_wall_seconds"])
    expected = json.loads((root / "v22-asr-root.json").read_text())["files_sha256"]
    for name, value in expected.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != value:
            raise ValueError("Follow-up input changed")
    if recipe["candidate"] in {"Q-X", "ASR2"}:
        if mode == "crossfit":
            pristine_qwen(root)
        else:
            from v22_asr_notebook import mounted_asr2

            stage_qwen_metadata(root, "/kaggle/input", config["asr2_metadata"])
            (root / "asr2/model.safetensors").symlink_to(mounted_asr2("/kaggle/input"))
    output = Path("/kaggle/working/asr-followup")
    output.mkdir(exist_ok=False)
    (output / "recipe.json").write_text(json.dumps(config, indent=2))
    deadline = float("inf") if recipe.get("finish_fixed_epochs", False) else started + seconds
    running = []
    try:
        for name, command, env in commands(root, recipe, mode, output, seconds):
            log = (output / (name + ".log")).open("x")
            process = subprocess.Popen(
                command,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            running.append((name, process, log))
        while any(p.poll() is None for _, p, _ in running):
            if any(p.poll() not in (None, 0) for _, p, _ in running):
                raise RuntimeError("A training process failed; stop its paired process")
            if time.monotonic() >= deadline:
                raise TimeoutError("Preserve partial fold outputs; no partial delivery")
            for name, _, _ in running:
                for receipt in ("smoke.json", "progress.json", "complete.json"):
                    path = output / name / receipt
                    if path.exists():
                        print(name, receipt, path.read_text(), flush=True)
            time.sleep(30)
        codes = {name: p.returncode for name, p, _ in running}
        (output / "processes.json").write_text(json.dumps(codes))
        if any(codes.values()):
            raise RuntimeError("A fixed-epoch follow-up failed; inspect retained logs")
        names = codes if mode == "crossfit" else ("final",)
        first_epochs = first_stage_epochs(recipe)
        require_completion(output, names, first_epochs)
        if recipe.get("v23_all_train") and recipe["epochs"] == 6:
            command, env = final_continuation_command(
                root, output, recipe, max(1, deadline - time.monotonic() - 480)
            )
            log = (output / "final-six.log").open("x")
            process = subprocess.Popen(command, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            running.append(("final-six", process, log))
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Preserve incomplete final stage; no export")
                for receipt in ("smoke.json", "progress.json", "complete.json"):
                    path = output / "final-six" / receipt
                    if path.exists():
                        print("final-six", receipt, path.read_text(), flush=True)
                time.sleep(30)
            codes["final-six"] = process.returncode
            (output / "processes.json").write_text(json.dumps(codes))
            if process.returncode:
                raise RuntimeError("Final stage failed; inspect retained logs")
            require_completion(output, ("final-six",), 6)
        if mode == "final":
            from v22_asr_sanity import MANIFEST, verify

            expected = config["public_sanity_manifest_sha256"]
            manifests = [
                p
                for p in Path("/kaggle/input").rglob(MANIFEST)
                if digest(p) == expected
            ]
            if len(manifests) != 1:
                raise ValueError(
                    "Require the frozen inference-only public sanity input"
                )
            sanity = manifests[0].parent
            verify(sanity, expected)
            (root / "final-selection.json").write_text(json.dumps(recipe))
            env = dict(
                os.environ,
                CUDA_VISIBLE_DEVICES="0",
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
            )
            for index, command in enumerate(
                final_commands(root, output, recipe, sanity, expected)
            ):
                with (output / f"export-{index}.log").open("x") as log:
                    subprocess.run(
                        command,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        check=True,
                        timeout=max(1, deadline - time.monotonic()),
                    )
    finally:
        for _, process, log in running:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            log.close()


def prepare(repo, parent, recipe, mode, output, seconds, *, public_root=None,
            augmentation_sources=None):
    from v22_asr_prepare import notebook_source

    validate(recipe, mode, seconds)
    if (mode == "final") != (public_root is not None):
        raise ValueError(
            "Only the final export requires a separate public sanity input"
        )
    repo, parent, output = map(Path, (repo, parent, output))
    if output.exists():
        raise ValueError("Never replace an existing follow-up job")
    pre = json.loads((parent / "preflight.json").read_text())
    source = notebook_source(pre["source_sha256"], [recipe["candidate"]], seconds)
    config = {"recipe": recipe, "mode": mode, "hard_wall_seconds": seconds}
    if mode == "final" and recipe["candidate"] == "Q-X":
        config["asr2_metadata"] = prepare_qwen_metadata(
            repo / "models/v7-b-asr2-fp16-01",
            output / "input/asr2-metadata.zlib",
        )
    if mode == "final":
        from v22_asr_sanity import prepare as prepare_sanity

        config["public_sanity_manifest_sha256"] = prepare_sanity(
            public_root, output / "input/public-sanity"
        )
    files = {
        name: (repo / name).read_bytes()
        for name in (
            "scripts/v22_asr_train.py",
            "scripts/v22_asr_resume.py",
            "scripts/v22_asr_parallel.py",
            "scripts/v22_asr_followup.py",
            "scripts/v22_asr_notebook.py",
            "scripts/v22_asr_export.py",
            "scripts/v22_asr_sanity.py",
            "scripts/v22_asr_pair.py",
            "scripts/v22_release_asr.py",
            "scripts/v22_release_qualify.py",
            "scripts/train_asr_lora_cuda.py",
            "scripts/prepare_asr_hf.py",
            "scripts/count_model_tensors.py",
            "scripts/export_completed_asr_lora.py",
        )
    }
    if recipe.get("augmentation_profile"):
        from v23_asr_augmentation import validate_config

        profile = recipe["augmentation_profile"]
        if set(augmentation_sources or {}) != {"c_train_augmentation.py", "c_audio_preproc.py"}:
            raise ValueError("Require exactly C's two pinned augmentation sources")
        with tempfile.TemporaryDirectory() as temporary:
            staging = Path(temporary)
            for name, data in augmentation_sources.items():
                (staging / name).write_bytes(data)
                files["scripts/" + name] = data
            validate_config(profile, staging, "ASR_ALL5036")
        files["scripts/v23_asr_augmentation.py"] = (repo / "scripts/v23_asr_augmentation.py").read_bytes()
        files["augmentation-profile.json"] = json.dumps(profile).encode()
    elif augmentation_sources is not None:
        raise ValueError("Do not inject augmentation into an unselected plain fit")
    for name, data in files.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    files["followup.json"] = json.dumps(config).encode()
    encoded = {name: base64.b64encode(data).decode() for name, data in files.items()}
    patch = f"""import base64
updates={encoded!r}
hashes=json.loads((root/'v22-asr-root.json').read_text())['files_sha256']
for name,encoded in updates.items():
    target=root/name
    if name in hashes and hashlib.sha256(target.read_bytes()).hexdigest()!=hashes[name]:raise ValueError('Original input changed')
    data=base64.b64decode(encoded,validate=True)
    target.write_bytes(data)
    hashes[name]=hashlib.sha256(data).hexdigest()
(root/'v22-asr-root.json').write_text(json.dumps({{'files_sha256':hashes}}))
"""
    anchor = "os.environ.update(HF_HUB_DISABLE_XET="
    source = source.replace(anchor, patch + anchor).replace(
        "str(root/'scripts/v22_asr_notebook.py')",
        "str(root/'scripts/v22_asr_followup.py')",
    )
    compile(source, "followup-notebook", "exec")
    (output / "kernel").mkdir(parents=True)
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "metadata": {},
                "outputs": [],
                "execution_count": None,
                "source": source.splitlines(True),
            }
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    target = output / "kernel/notebook.ipynb"
    target.write_text(json.dumps(notebook, indent=2) + "\n")
    receipt = {
        "authorization": "USER-APPROVED v22-B",
        "training": True,
        "mode": mode,
        "recipe": recipe,
        "hard_wall_seconds": seconds,
        "estimate_hours": seconds / 3600,
        "physical_gpu_hour_cap": None if recipe.get("finish_fixed_epochs", False) else seconds * 2 / 3600,
        "experiment_time_cap_seconds": None if recipe.get("finish_fixed_epochs", False) else seconds,
        "platform_session_limit_seconds": seconds,
        "source_dataset": json.loads(
            (parent / "kernel/kernel-metadata.json").read_text()
        )["dataset_sources"][0],
        "source_sha256": pre["source_sha256"],
        "notebook_sha256": digest(target),
        "public_or_private_test_included": mode == "final",
        "public_inference_only_clips": 20 if mode == "final" else 0,
        "public_or_private_test_used_for_training": False,
        "new_local_weights": False,
        "asr2_metadata": config.get("asr2_metadata"),
    }
    (output / "preflight.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--max-seconds", required=True, type=float)
    parser.add_argument("--candidate", action="append")
    args = parser.parse_args()
    run(args.root, args.max_seconds)
