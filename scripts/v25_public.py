"""Seal and run K0 through the pinned public runner on two independent GPUs."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def public_spec(original, asr_pins, cards):
    """Only the launch-time ASR and explicit card option may differ."""
    if original["alpha"] != 1 or "tool_cards" in original["controller"]:
        raise ValueError("Require the unchanged alpha1 no-cards parent")
    if original["inference_transform"] != "untied-merge-cache-i10":
        raise ValueError("Keep the parent's merge and cache path")
    if cards is not None and (
        cards.get("path") != "cards.json" or set(cards) != {"path", "sha256"}
    ):
        raise ValueError("Cards must use the pinned staging-relative path")
    result = copy.deepcopy(original)
    result["asr_sha256"] = copy.deepcopy(asr_pins)
    if cards is not None:
        result["controller"]["tool_cards"] = dict(cards)
    return result


def validate_plan(plan):
    arm = plan.get("public_arm", "K0")
    cards = plan["tool_cards"]
    expected = "USER-APPROVED v25-D " + arm + (" public" if arm != "K0" else "")
    if (
        arm not in {"K0", "K1", "KB", "R1"}
        or plan["authorization"] != expected
        or plan["training"] is not False
        or plan["hard_wall_seconds"] != 11520
        or plan["evaluation_labels_uploaded"] is not False
        or plan["final_states_uploaded"] is not False
        or plan["shards"] != [0, 1]
        or plan["samples"] != 634
        or (cards is None and arm != "R1")
        or (cards is not None and cards["path"] != "cards.json")
        or (cards is not None and plan["pins"].get("cards.json") != cards["sha256"])
        or (cards is None and "cards.json" in plan["pins"])
        or plan["config"]["evaluation_spec"]["alpha"] != 1
        or plan["config"]["evaluation_spec"]["controller"].get("tool_cards") != cards
        or (
            arm != "K0"
            and plan.get("resume", {}).get("parent_job")
            != plan["config"]["evaluation_spec"].get("job")
        )
        or any("scoring" in n or n.startswith("pools/") for n in plan["pins"])
    ):
        raise ValueError("Require a pinned inference-only two-shard measurement")


def prepare(
    repo, root, output, *, source_launch=None, collected=None, measurement=None
):
    from v22_assets import externalize
    from v22_jobs import seal
    from v208_public import V22_POLICY, fit_receipt, require_reference

    from lifemate.run_io import atomic_json

    repo, root, output = map(Path, (repo, root, output))
    if output.exists():
        raise ValueError("Preserve the sealed K0 measurement")
    sys.path.insert(0, str(repo / "work/v22"))
    from friday_public_asr import resolve

    bus = repo / "outputs/handoff/v22"
    handoff = load(bus / "A2B.json")
    contract = handoff["inference_contract"]
    selected = resolve(load(bus / "B2A.json"))
    source = repo / contract["source_root"]
    manifest_path = repo / contract["source_manifest"]
    if digest(manifest_path.read_bytes()) != contract["source_manifest_sha256"]:
        raise ValueError("Original inference source manifest changed")
    files = {}
    for name, pin in load(manifest_path).items():
        raw = (source / name).read_bytes()
        if digest(raw) != pin:
            raise ValueError("Original inference source changed")
        files[name] = raw
    code = Path(__file__).resolve().parents[1]
    overlays = [
        "src/lifemate/" + n + ".py"
        for n in ("tool_cards", "prompt_render", "native_agent", "backends", "pipeline")
    ] + [
        "scripts/" + n + ".py"
        for n in (
            "submission_entrypoint",
            "v22_asr_task_eval",
            "v25_public",
            "v25_train_worker",
        )
    ]
    for name in overlays:
        files[name] = (code / name).read_bytes()
    source_pins = {n: digest(raw) for n, raw in files.items()}
    cards = (code / "data/tool_cards/cards-v1.json").read_bytes()
    review = load(bus / "C2D.json")["cards_review"]
    if review["verdict"] != "pass" or digest(cards) != review["sha256"]:
        raise ValueError("Frozen card artifact differs from C's approved pin")
    option = {"path": "cards.json", "sha256": digest(cards)}
    original_path = repo / contract["spec"]
    if digest(original_path.read_bytes()) != contract["spec_sha256"]:
        raise ValueError("The scored parent spec changed")
    checkpoint = None
    if any(p is not None for p in (source_launch, collected, measurement)):
        if any(p is None for p in (source_launch, collected, measurement)):
            raise ValueError("Supply all three collected checkpoint inputs")
        from v25_public_checkpoint import select_checkpoint

        checkpoint = select_checkpoint(
            repo, source_launch, collected, measurement, load(original_path), option
        )
        option = checkpoint["tool_cards"]
    spec = public_spec(
        checkpoint["spec"] if checkpoint else load(original_path),
        selected["pins"],
        option,
    )
    paired = load(repo / "outputs/kaggle/v25d-kp2-01/launch/plan.local.json")
    if option is not None:
        files["cards.json"] = cards
    files["spec.json"] = (json.dumps(spec) + "\n").encode()
    reference = {
        "measurement_policy": V22_POLICY,
        "training": False,
        "promotion": False,
        "model": paired["model"],
        "packages": contract["packages"],
        "template_sha256": contract["prompt_renderer"]["chat_template_sha256"],
        "spec_sha256": digest(files["spec.json"]),
        "fit_receipt": fit_receipt(spec),
        "watchdog_seconds": 50,
        "batch_all_sample_clips": True,
        "asr_name": selected["name"],
        "asr_kind": selected["kind"],
        "source_sha256": source_pins,
    }
    files["reference.json"] = (json.dumps(reference) + "\n").encode()
    for name, raw in selected["metadata"].items():
        if digest(raw) != selected["pins"][name]:
            raise ValueError("Launch-time ASR metadata changed")
        files["asr/" + name] = raw
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for name, raw in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        require_reference(reference, stage / "spec.json", stage)
        for index in (0, 1):
            bundle = stage / f"public-p{index}"
            # The kit permits only one runtime root in each Python process.
            args = [
                sys.executable,
                str(stage / "scripts/v208_public.py"),
                "prepare-input",
            ]
            for key, value in {
                "root": root,
                "reference": stage / "reference.json",
                "spec": stage / "spec.json",
                "repo": stage,
                "output": bundle,
                "index": index,
            }.items():
                args.extend(["--" + key, str(value)])
            prepared = subprocess.run(
                args,
                check=False,
                capture_output=True,
                text=True,
                env=dict(
                    os.environ,
                    PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
                ),
            )
            if prepared.returncode:
                raise RuntimeError(
                    "Public shard preparation failed: " + prepared.stderr
                )
            for path in bundle.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts:
                    files[path.relative_to(stage).as_posix()] = path.read_bytes()
    plan = {
        "job": output.parent.name,
        "authorization": "USER-APPROVED v25-D K0",
        "training": False,
        "hard_wall_seconds": 11520,
        "samples": 634,
        "shards": [0, 1],
        "model": reference["model"],
        "packages": reference["packages"],
        "config": {"evaluation_spec": spec, "asr_name": selected["name"]},
        "tool_cards": option,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "files": {n: base64.b64encode(raw).decode() for n, raw in files.items()},
        "pins": {n: digest(raw) for n, raw in files.items()},
    }
    if checkpoint:
        plan.update(
            public_arm=checkpoint["arm"],
            authorization="USER-APPROVED v25-D " + checkpoint["arm"] + " public",
            resume={
                "parent_job": checkpoint["source"]["job"],
                "receipt_sha256": checkpoint["source"]["receipt_sha256"],
            },
        )
    validate_plan(plan)
    plan = externalize(plan, output.parent / "shared-assets")
    pre = seal(plan, files["scripts/v25_public.py"], output)
    pre.update(
        passed=True,
        required_private_datasets=[handoff["solution1_llm"]["dataset_slug"]],
        source_contract_commit=contract["commit"],
        inference_delta="tool_cards only, with required ASR memory fix",
        source_overlay_sha256={n: digest(files[n]) for n in overlays},
        tool_cards=option,
        samples=634,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        twin=contract["public_result"]["public_file"],
        slot_eligible=False,
        slot_gates="K-P1, K-P2, C review, kit validation and C comparison still required",
    )
    if checkpoint:
        pre.update(
            required_private_datasets=[],
            required_private_kernels=[checkpoint["source"]],
            checkpoint_selection=checkpoint["evidence"],
            public_arm=checkpoint["arm"],
            twin="K1" if checkpoint["arm"] == "KB" else "A F5syn-c / F5-c",
            slot_gates="Recorded arm gates, C review and complete validated public file",
        )
    atomic_json(output / "cpu-preflight.json", pre)
    return pre


def run(plan):
    validate_plan(plan)
    stage = Path("/kaggle/temp") / plan["job"]
    output = Path("/kaggle/working")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage.mkdir(parents=True, exist_ok=False)
    if set(plan["files"]) != set(plan["pins"]):
        raise ValueError("Public input membership changed")
    for name, encoded in plan["files"].items():
        raw = base64.b64decode(encoded, validate=True)
        path = (stage / name).resolve()
        if not path.is_relative_to(stage) or digest(raw) != plan["pins"][name]:
            raise ValueError("Public input changed or escaped staging")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v25_train_worker import command
    from v208_g1_eval_worker import locate_training, stage_asr
    from v208_public import require_reference

    from lifemate.run_io import atomic_json

    reference = load(stage / "reference.json")
    spec = require_reference(reference, stage / "spec.json", stage)
    if (
        spec != plan["config"]["evaluation_spec"]
        or reference["packages"] != plan["packages"]
    ):
        raise ValueError("Runtime differs from the sealed inference contract")
    training = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "parent"
    )
    asr = stage_asr(Path("/kaggle/input"), stage / "asr", spec["asr_sha256"])
    for index, args in enumerate(
        [
            [
                sys.executable,
                "-m",
                "pip",
                "uninstall",
                "-y",
                "torchao",
                "causal-conv1d",
            ],
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                *[k + "==" + v for k, v in plan["packages"].items()],
            ],
        ]
    ):
        if command(
            args,
            os.environ.copy(),
            output / f"install-{index}.log",
            min(deadline, time.monotonic() + 900),
        ):
            raise RuntimeError("Pinned installation failed")
    from transformers import AutoTokenizer
    from v20_model_download import download_model

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if digest(tokenizer.chat_template.encode()) != reference["template_sha256"]:
        raise ValueError("Native chat template changed")
    atomic_json(
        output / "input-provenance.json",
        {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "training": False,
            "tool_cards": plan["tool_cards"],
            "single_gpu_per_process": True,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        },
    )
    processes, logs = [], []
    try:
        for index in (0, 1):
            folder = output / f"p{index}"
            folder.mkdir(exist_ok=False)
            args = [sys.executable, str(stage / "scripts/v208_public.py"), "run"]
            for key, value in {
                "bundle": stage / f"public-p{index}",
                "reference": stage / "reference.json",
                "spec": stage / "spec.json",
                "repo": stage,
                "training": training,
                "base": base,
                "asr": asr,
                "output": folder / "public.jsonl",
            }.items():
                args.extend(["--" + key, str(value)])
            log = (folder / "public.log").open("w")
            logs.append(log)
            env = dict(
                os.environ,
                CUDA_VISIBLE_DEVICES=str(index),
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                TOKENIZERS_PARALLELISM="false",
                PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
            )
            # The sealed controller uses cards.json relative to this pinned cwd.
            processes.append(
                subprocess.Popen(
                    args,
                    cwd=stage,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            )
        codes = [p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes]
        if any(codes):
            raise RuntimeError(
                "Preserve incomplete public shards without sample retries"
            )
    finally:
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        for log in logs:
            log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path)
    for name in ("repo", "root", "output"):
        parser.add_argument("--" + name, type=Path)
    for name in ("source-launch", "collected", "measurement"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.plan:
        run(load(args.plan))
    elif args.repo and args.root and args.output:
        print(
            json.dumps(
                prepare(
                    args.repo,
                    args.root,
                    args.output,
                    source_launch=args.source_launch,
                    collected=args.collected,
                    measurement=args.measurement,
                )
            )
        )
    else:
        parser.error("Supply --plan or all of --repo, --root and --output")


if __name__ == "__main__":
    main()
