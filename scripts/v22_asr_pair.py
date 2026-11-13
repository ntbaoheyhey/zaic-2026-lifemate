"""Prepare and run one bounded B3 ASR pair using immutable Kaggle checkpoints."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def screened_checkpoint(best, score):
    if (
        best["mode"] != "screen"
        or best["candidate"] != score["model"]
        or best["epoch"] != score["epoch"]
        or best["clips"] != 534
        or score["clips"] != 534
        or best["train_clips"] != 4502
        or abs(best["cer"] - score["cer"]) > 1e-10
    ):
        raise ValueError("Require a collected B2 checkpoint with matching local score")
    if best["candidate"] not in {"W-PL", "W-L3", "W-PM", "W-T", "Q-X"}:
        raise ValueError("Unknown screened ASR")
    return {
        "name": best["candidate"],
        "repo": best["repo"],
        "revision": best["revision"],
        "kind": "qwen" if best["candidate"] == "Q-X" else "whisper",
        "epoch": best["epoch"],
        "cer": best["cer"],
    }


def selected_asr(best, score):
    if score["passes_screen"] is not True:
        raise ValueError("Require a passing B2 checkpoint before B3")
    return screened_checkpoint(best, score)


def prepare(
    parent_plan,
    code,
    best_path,
    score_path,
    output,
    seconds=5400,
    *,
    second_best=None,
    second_score=None,
):
    from v20_g1_evaluate import evaluation_rows
    from v22_jobs import digest as bytes_digest
    from v22_jobs import seal
    from v208_g1_eval_worker import stage_files

    code, best_path, score_path, output = map(
        Path, (code, best_path, score_path, output)
    )
    if not 1800 <= seconds <= 5400:
        raise ValueError("B3 pair is bounded by three physical GPU-hours")
    selected = selected_asr(
        json.loads(best_path.read_text()), json.loads(score_path.read_text())
    )
    second = None
    if (second_best is None) != (second_score is None):
        raise ValueError("Require both receipts for the second ASR")
    if second_best is not None:
        second = selected_asr(
            json.loads(Path(second_best).read_text()),
            json.loads(Path(second_score).read_text()),
        )
        if (
            second["name"] == selected["name"]
            or second["cer"] > selected["cer"] + 0.01 + 1e-12
        ):
            raise ValueError("The second ASR must differ and be within 1.0 CER point")
        second.update(
            best_receipt_sha256=digest(second_best),
            local_score_sha256=digest(second_score),
        )
    plan = json.loads(Path(parent_plan).read_text())
    if any(name.startswith(("scoring/", "pools/")) for name in plan["files"]):
        raise ValueError(
            "Inference input must not contain scoring labels or training pools"
        )
    plan.update(
        job=output.name,
        authorization="USER-APPROVED v22-B",
        mode="paired-asr-a152",
        training=False,
        panels={"candidate": 152, "control": 152},
        hard_wall_seconds=seconds,
        watchdog_seconds=50,
        physical_gpu_hour_cap=seconds * 2 / 3600,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        asr_candidate={
            **selected,
            "best_receipt_sha256": digest(best_path),
            "local_score_sha256": digest(score_path),
        },
    )
    if second:
        plan["asr_second"] = second
        plan["panels"]["second"] = 152
    files = {
        name: base64.b64decode(value, validate=True)
        for name, value in plan["files"].items()
    }
    for pattern in ("scripts/*.py", "src/lifemate/**/*.py"):
        for path in code.glob(pattern):
            files[str(path.relative_to(code))] = path.read_bytes()
    plan["files"] = {
        name: base64.b64encode(value).decode() for name, value in files.items()
    }
    plan["pins"] = {name: bytes_digest(value) for name, value in files.items()}
    for name, content in files.items():
        if name.endswith(".py"):
            compile(content, name, "exec")
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        stage_files(plan, stage)
        spec = json.loads((stage / "spec.json").read_text())
        rows, _ = evaluation_rows(stage / "g1-evaluation", "audio", spec)
    report = seal(plan, (code / "scripts/v22_asr_pair_worker.py").read_bytes(), output)
    report.update(
        physical_gpu_hour_cap=plan["physical_gpu_hour_cap"], asr_candidate=selected
    )
    (output / "cpu-preflight.json").write_text(
        json.dumps({"passed": True, "samples_per_arm": len(rows), **report}, indent=2)
        + "\n"
    )
    return report


def locate_candidate(inputs, selected):
    matches = [
        p
        for p in Path(inputs).rglob("best.json")
        if digest(p) == selected["best_receipt_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Require one exact collected ASR checkpoint receipt")
    root = matches[0].parent.resolve()
    checkpoint = (root / "best").resolve()
    if not checkpoint.is_relative_to(root) or not checkpoint.is_dir():
        raise ValueError("Missing or escaped ASR checkpoint directory")
    if not any(checkpoint.glob("*.safetensors")):
        raise ValueError("ASR checkpoint has no saved tensors")
    if any(not p.resolve().is_relative_to(root) for p in checkpoint.rglob("*")):
        raise ValueError("ASR checkpoint file escapes its immutable source")
    return checkpoint


def qwen_merge(base, adapter, output):
    import torch
    from export_completed_asr_lora import normalize_generation
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM, AutoProcessor

    model = AutoModelForMultimodalLM.from_pretrained(
        base, dtype=torch.float16, device_map="cpu", local_files_only=True
    )
    model = PeftModel.from_pretrained(model, adapter, is_trainable=False)
    merged = model.merge_and_unload(safe_merge=True).eval()
    normalize_generation(merged.generation_config)
    merged.save_pretrained(output, safe_serialization=True)
    AutoProcessor.from_pretrained(base, local_files_only=True).save_pretrained(output)


def commands(stage, training, base, control, candidate, selected, output):
    common = [
        sys.executable,
        str(stage / "scripts/v22_asr_task_eval.py"),
        "evaluate",
        "--bundle",
        str(stage / "g1-evaluation"),
        "--training",
        str(training),
        "--base",
        str(base),
        "--spec",
        str(stage / "spec.json"),
    ]
    return [
        (
            gpu,
            arm,
            [
                *common,
                "--asr-model",
                str(model),
                "--asr-kind",
                kind,
                "--asr-name",
                name,
                "--output",
                str(output / (arm + ".jsonl")),
            ],
        )
        for gpu, arm, model, kind, name in (
            ("0", "candidate", candidate, selected["kind"], selected["name"]),
            ("1", "control", control, "qwen", "ASR2"),
        )
    ]


def run_commands(runs, environment, deadline, output):
    """Queue each GPU independently: a second candidate follows the first on GPU 0."""
    queues = {}
    for gpu, arm, command in runs:
        queues.setdefault(gpu, []).append((arm, command))
    active, logs = {}, []
    try:
        while queues or active:
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    "Paired ASR budget exhausted; retain partial evidence"
                )
            for gpu in list(queues):
                if gpu in active:
                    continue
                arm, command = queues[gpu].pop(0)
                if not queues[gpu]:
                    del queues[gpu]
                log = (Path(output) / (arm + ".log")).open("x")
                logs.append(log)
                active[gpu] = subprocess.Popen(
                    command,
                    env=dict(environment, CUDA_VISIBLE_DEVICES=gpu),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            for gpu, process in list(active.items()):
                code = process.poll()
                if code is not None:
                    if code:
                        raise RuntimeError(
                            "Paired ASR failed; retain partial measurements"
                        )
                    del active[gpu]
            if active:
                time.sleep(0.1)
    finally:
        for process in active.values():
            if process.poll() is None:
                process.kill()
            process.wait()
        for log in logs:
            log.close()


def run(plan, stage, started):
    from v20_g1_evaluate import evaluation_rows, verify_fit_checkpoint
    from v20_model_download import download_model
    from v208_g1_eval_worker import locate_training, stage_asr

    if (
        plan["authorization"] != "USER-APPROVED v22-B"
        or plan["mode"] != "paired-asr-a152"
        or plan["training"]
        or plan["evaluation_labels_uploaded"]
        or plan["final_states_uploaded"]
        or not 1800 <= plan["hard_wall_seconds"] <= 5400
    ):
        raise ValueError("Require the bounded no-label B3 plan")
    deadline = started + plan["hard_wall_seconds"] - 100
    work, inputs = Path("/kaggle/working"), Path("/kaggle/input")
    spec = json.loads((stage / "spec.json").read_text())
    training = locate_training(inputs, spec, flat_destination=stage / "training")
    control = stage_asr(inputs, stage / "asr", spec["asr_sha256"])
    selected = plan["asr_candidate"]
    source = locate_candidate(inputs, selected)
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 2400, time.monotonic() + 900))
    verify_fit_checkpoint(training, base, spec)
    evaluation_rows(stage / "g1-evaluation", "audio", spec)
    candidate = source
    if selected["kind"] == "qwen":
        candidate = stage / "candidate-asr"
        qwen_merge(control, source, candidate)
    receipt = {
        "asr_candidate": selected,
        "checkpoint_sha256": {
            str(p.relative_to(source)): digest(p)
            for p in source.rglob("*")
            if p.is_file()
        },
        "spec_sha256": digest(stage / "spec.json"),
        "single_gpu_per_process": True,
        "asr_mode": "sample-batched",
        "watchdog_seconds": 50,
    }
    (work / "pair-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    runs = commands(stage, training, base, control, candidate, selected, work)
    if second := plan.get("asr_second"):
        source2 = locate_candidate(inputs, second)
        candidate2 = source2
        if second["kind"] == "qwen":
            candidate2 = stage / "second-asr"
            qwen_merge(control, source2, candidate2)
        receipt["asr_second"] = second
        receipt["second_checkpoint_sha256"] = {
            str(p.relative_to(source2)): digest(p)
            for p in source2.rglob("*")
            if p.is_file()
        }
        (work / "pair-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
        gpu, _, command = commands(
            stage, training, base, control, candidate2, second, work
        )[0]
        command[command.index("--output") + 1] = str(work / "second.jsonl")
        runs.append((gpu, "second", command))
    environment = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(map(str, (stage / "scripts", stage / "src"))),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    run_commands(runs, environment, deadline, work)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent-plan", "code", "best", "score", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=5400)
    parser.add_argument("--second-best", type=Path)
    parser.add_argument("--second-score", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.parent_plan,
                args.code,
                args.best,
                args.score,
                args.output,
                args.seconds,
                second_best=args.second_best,
                second_score=args.second_score,
            )
        )
    )


if __name__ == "__main__":
    main()
