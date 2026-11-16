"""Evaluate a retained remote G1 checkpoint; never train or export weights."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage_files(plan, stage):
    stage = Path(stage).resolve()
    if set(plan["files"]) != set(plan["pins"]):
        raise ValueError("Evaluation source inventory changed")
    for name, encoded in plan["files"].items():
        target = (stage / name).resolve()
        if Path(name).is_absolute() or not target.is_relative_to(stage):
            raise ValueError("Evaluation path escapes staging")
        content = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(content).hexdigest() != plan["pins"][name]:
            raise ValueError("Sealed evaluation input changed")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def locate_training(input_root, spec, *, flat_destination=None):
    """Verify one source, restoring flattened private datasets only when needed."""
    if not {"adapter_config.json", "adapter_model.safetensors"} <= set(
        spec["adapter_sha256"]
    ):
        raise ValueError("Missing complete adapter identity")
    matches = []
    for provenance in Path(input_root).rglob("input-provenance.json"):
        if sha(provenance) != spec["training_provenance_sha256"]:
            continue
        root = provenance.parent.resolve()
        record = (root / spec["checkpoint_record"]).resolve()
        adapter = (root / spec["adapter_directory"]).resolve()
        if not record.is_relative_to(root) or not adapter.is_relative_to(root):
            raise ValueError("Checkpoint path escapes its retained source")
        flattened = not record.is_file() and flat_destination is not None
        if flattened:
            record = (root / Path(spec["checkpoint_record"]).name).resolve()
            if not record.is_relative_to(root):
                raise ValueError("Checkpoint path escapes its retained source")
            adapter = root
        if not record.is_file() or sha(record) != spec["checkpoint_record_sha256"]:
            continue
        if json.loads(record.read_text())["adapter_sha256"] != spec["adapter_sha256"]:
            continue
        for name, expected in spec["adapter_sha256"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Adapter path escapes its retained directory")
            path = (adapter / name).resolve()
            if not path.is_relative_to(adapter):
                raise ValueError("Adapter path escapes its retained directory")
            if not path.is_file() or sha(path) != expected:
                break
        else:
            matches.append((root, record, adapter, flattened))
    if len(matches) != 1:
        raise ValueError("Require one complete hash-pinned remote G1 checkpoint")
    root, record, adapter, flattened = matches[0]
    if not flattened:
        return root
    destination = Path(flat_destination).resolve()
    if destination.is_relative_to(Path(input_root).resolve()):
        raise ValueError("Checkpoint staging must be outside immutable inputs")
    copies = {
        "input-provenance.json": (
            root / "input-provenance.json",
            spec["training_provenance_sha256"],
        ),
        spec["checkpoint_record"]: (record, spec["checkpoint_record_sha256"]),
    }
    for name, expected in spec["adapter_sha256"].items():
        target = str(Path(spec["adapter_directory"]) / name)
        if target in copies:
            raise ValueError("Checkpoint reconstruction paths collide")
        copies[target] = (adapter / name, expected)
    destination.mkdir(parents=True, exist_ok=False)
    for name, (source, expected) in copies.items():
        target = (destination / name).resolve()
        if not target.is_relative_to(destination):
            raise ValueError("Checkpoint reconstruction path escapes staging")
        target.parent.mkdir(parents=True, exist_ok=True)
        # Copy only inside Kaggle temp; default strict containment stays intact.
        shutil.copyfile(source, target)
        if sha(target) != expected:
            raise ValueError("Checkpoint changed during reconstruction")
    return destination


def stage_asr(input_root, destination, pins):
    """Use immutable mounted tensors without copying or cross-device hardlinks."""
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    for name, expected in pins.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("ASR path escapes staging")
        target = destination / relative
        if target.is_file() and sha(target) == expected:
            continue
        if target.exists() or target.is_symlink():
            raise ValueError("Prepared ASR artifact changed")
        source = next(
            (
                path
                for path in Path(input_root).rglob(relative.name)
                if path.is_file() and sha(path) == expected
            ),
            None,
        )
        if source is None:
            raise ValueError("Missing pinned ASR2 artifact")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source.resolve())
    return destination


def validate_plan(plan):
    if plan.get("authorization") == "USER-APPROVED v21":
        if (
            plan.get("training") is not False
            or plan.get("audio_only") is not True
            or plan.get("evaluation_labels_uploaded") is not False
            or plan.get("final_states_uploaded") is not False
            or plan.get("panels") != {"A152": 152}
            or type(plan.get("hard_wall_seconds")) is not int
            or not 0 < plan["hard_wall_seconds"] <= 5400
            or not plan.get("parent_job")
            or any(
                plan.get(k)
                for k in ("paired_gold_only", "diagnostic", "epoch_guard_reuse")
            )
            or any(name.endswith("messages.jsonl") for name in plan["files"])
        ):
            raise ValueError("Require a bounded v21 full A152 inference-only plan")
        return
    if plan.get("paired_gold_only") is True:
        if (
            plan.get("authorization") != "USER-APPROVED v20.10"
            or plan.get("training") is not False
            or plan.get("evaluation_labels_uploaded") is not False
            or plan.get("final_states_uploaded") is not False
            or plan.get("promotion") is not False
            or plan.get("g3_recipe_eligible") is not False
            or plan.get("parent_job") != "v20-i18-seg01"
            or plan.get("source_audio_job") != "v20-i22-heldout-01"
            or plan.get("panels") != {"A152-gold": 152}
            or type(plan.get("hard_wall_seconds")) is not int
            or not 0 < plan["hard_wall_seconds"] <= 6300
            or plan.get("audio_only")
            or plan.get("diagnostic")
            or plan.get("epoch_guard_reuse")
            or any(name.endswith("messages.jsonl") for name in plan["files"])
        ):
            raise ValueError("Require the bounded I22 matched-gold diagnostic")
        return
    if "paired_gold_only" in plan:
        raise ValueError("Unknown matched-gold selection")
    audio_only = plan.get("audio_only", False)
    expected = {"A152": 152} if audio_only else {"H150": 150, "A152": 152}
    if "epoch_guard_reuse" in plan:
        if (
            plan["epoch_guard_reuse"] is not True
            or audio_only
            or plan.get("diagnostic")
            or plan.get("authorization") != "USER-APPROVED v20.10"
        ):
            raise ValueError("Epoch reuse requires its measured guarded source")
        expected = {"H150": 130, "A152": 152}
    if plan.get("diagnostic") in ("I15-I13", "I22-I18"):
        # This validation runs before the sealed project sources are unpacked.
        parent, count, cap = {
            "I15-I13": ("v20-i13-lr-b-01", 50, 10800),
            "I22-I18": ("v20-i18-seg01", 20, 9000),
        }[plan["diagnostic"]]
        expected = {"H150": 150 - count, "A152": 152}
        if (
            audio_only
            or plan.get("parent_job") != parent
            or type(plan.get("hard_wall_seconds")) is not int
            or not 0 < plan["hard_wall_seconds"] <= cap
        ):
            raise ValueError("Diagnostic must extend its retained checkpoint")
    authorizations = (
        {"USER-APPROVED v20.10"}
        if audio_only
        else {"USER-APPROVED v20.8", "USER-APPROVED v20.10"}
    )
    if (
        type(audio_only) is not bool
        or plan.get("authorization") not in authorizations
        or plan.get("training") is not False
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or plan.get("panels") != expected
        or (audio_only and plan.get("parent_job") != "v20-f1-b-01")
        or type(plan.get("hard_wall_seconds")) is not int
        or not 0 < plan["hard_wall_seconds"] <= 14400
    ):
        raise ValueError("Require a bounded full-panel inference-only G1 plan")
    if any(name.endswith("messages.jsonl") for name in plan["files"]):
        raise ValueError("Training trajectories do not belong in this evaluation")


def evaluation_modes(plan, spec):
    validate_plan(plan)
    if plan.get("authorization") == "USER-APPROVED v21":
        if (
            spec.get("job") != plan["parent_job"]
            or spec.get("alpha") not in (0.35, 0.5, 0.7, 1.0)
            or spec.get("inference_transform") != "untied-merge-cache-i10"
            or any(
                spec.get(k) for k in ("diagnostic", "gold_reuse", "epoch_guard_reuse")
            )
        ):
            raise ValueError("Require the pinned v21 checkpoint, alpha and I10 stack")
        return (("audio", "A152"),)
    if plan.get("paired_gold_only"):
        if (
            spec.get("job") != plan["parent_job"]
            or spec.get("diagnostic") != "I22-I18"
            or spec.get("training_guard_status") != "STOP"
            or spec.get("training_continuation_eligible") is not False
            or spec.get("checkpoint_complete") is not False
            or spec.get("alpha") != 1
            or spec.get("inference_transform") != "untied-merge-cache-i10"
        ):
            raise ValueError("Matched gold must preserve the retained I22 snapshot")
        return (("paired-gold", "A152-gold"),)
    if plan.get("epoch_guard_reuse", False) != ("epoch_guard_reuse" in spec):
        raise ValueError("Epoch reuse selection differs from its sealed plan")
    if (
        plan.get("diagnostic") in ("I15-I13", "I22-I18")
        or spec.get("diagnostic") in ("I15-I13", "I22-I18")
    ) and plan.get("diagnostic") != spec.get("diagnostic"):
        raise ValueError("Diagnostic selection differs from the sealed plan")
    if plan.get("audio_only"):
        if (
            spec.get("job") != "v20-f1-b-01"
            or spec.get("adapter_directory") != "epoch-006/fit/adapter"
            or spec.get("checkpoint_record") != "epoch-006/fit/training.json"
            or spec.get("alpha") != 1
            or spec.get("inference_transform") != "untied-merge-cache-i10"
        ):
            raise ValueError(
                "F1 diagnostic requires the retained epoch6 I10 checkpoint"
            )
        return (("audio", "A152"),)
    return (("gold", "H150"), ("audio", "A152"))


def paired_gold_command(stage, training, base, output):
    return [
        sys.executable,
        str(stage / "scripts/v2010_audio_gold.py"),
        "--bundle",
        str(stage / "g1-evaluation"),
        "--training",
        str(training),
        "--base",
        str(base),
        "--spec-path",
        str(stage / "spec.json"),
        "--pairs",
        str(stage / "pairs"),
        "--output",
        str(output),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    validate_plan(plan)
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    stage_files(plan, stage)
    spec = json.loads((stage / "spec.json").read_text())
    modes = evaluation_modes(plan, spec)
    training = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "retained-training"
    )
    paired_gold = plan.get("paired_gold_only", False)
    asr = (
        None
        if paired_gold
        else stage_asr(Path("/kaggle/input"), stage / "asr", spec["asr_sha256"])
    )
    work = Path("/kaggle/working")
    with (work / "install.log").open("x") as log:
        for command, cap in (
            (
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "uninstall",
                    "-y",
                    "torchao",
                    "causal-conv1d",
                ],
                120,
            ),
            (
                [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
                + [key + "==" + value for key, value in plan["packages"].items()],
                900,
            ),
        ):
            subprocess.run(
                command,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=min(cap, max(1, deadline - time.monotonic())),
            )
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from transformers import AutoTokenizer
    from v20_model_download import download_model

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("Pinned native template changed")
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v20_g1_evaluate import evaluation_rows, verify_files, verify_fit_checkpoint

    verify_fit_checkpoint(training, base, spec)
    if not paired_gold:
        verify_files(asr, spec["asr_sha256"], linked_root="/kaggle/input")
    for mode, _ in modes:
        evaluation_rows(stage / "g1-evaluation", "audio" if paired_gold else mode, spec)
    (work / "g1-spec.json").write_bytes((stage / "spec.json").read_bytes())
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "parent_job": spec["job"],
                "plan_sha256": sha(args.plan),
                "file_pins": plan["pins"],
                "spec_sha256": sha(stage / "spec.json"),
                "training": False,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "single_gpu_per_process": True,
            },
            indent=2,
        )
        + "\n"
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    for mode, panel in modes:
        with (work / (panel + ".log")).open("x") as log:
            subprocess.run(
                paired_gold_command(stage, training, base, work / (panel + ".jsonl"))
                if paired_gold
                else [
                    sys.executable,
                    str(stage / "scripts/v20_g1_evaluate.py"),
                    "--bundle",
                    str(stage / "g1-evaluation"),
                    "--training",
                    str(training),
                    "--base",
                    str(base),
                    "--spec",
                    str(stage / "spec.json"),
                    "--asr-model",
                    str(asr),
                    "--mode",
                    mode,
                    "--output",
                    str(work / (panel + ".jsonl")),
                ],
                env=env,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=max(1, deadline - time.monotonic()),
            )


if __name__ == "__main__":
    main()
