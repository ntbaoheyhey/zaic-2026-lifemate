"""Measure a pinned parent using the exact training alarm panels."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def parent_spec(repo, config, selected):
    from v22_training import sha

    if selected["checkpoint"] != "F5-c1646" or selected["alpha"] != 1:
        raise ValueError("Require the preregistered F5-c1646 alpha1 control")
    source = Path(repo) / "outputs/kaggle" / selected["source_job"] / "collected/fit"
    record = "checkpoints/c00001646/training.json"
    if sha(source / record) != selected["source_checkpoint_record_sha256"]:
        raise ValueError("Parent checkpoint changed")
    if (
        json.loads((source / record).read_text())["adapter_sha256"]
        != selected["adapter_sha256"]
    ):
        raise ValueError("Parent adapter differs from the scored model")
    spec = copy.deepcopy(config["evaluation_spec"])
    if spec["base_sha256"] != selected["base_sha256"]:
        raise ValueError("Parent and child base models differ")
    spec.update(
        job=selected["source_job"],
        alpha=1.0,
        checkpoint_record=record,
        checkpoint_record_sha256=sha(source / record),
        training_provenance_sha256=sha(source / "input-provenance.json"),
        adapter_directory="checkpoints/c00001646/adapter",
        adapter_sha256=selected["adapter_sha256"],
        inference_transform="untied-merge-cache-i10",
    )
    return spec


def current_parent_spec(repo, config, selected):
    """Keep D's panels and ASR while changing only the verified R1 parent."""
    from v22_training import sha

    _, _, _, source, selection = selected
    root = Path(repo) / "outputs/kaggle" / source["job"] / "collected"
    collection = json.loads((root / "collection.json").read_text())
    provenance = "fit/input-provenance.json"
    if sha(root / provenance) != collection["files_sha256"].get(provenance):
        raise ValueError("Selected parent root provenance changed")
    if config["evaluation_spec"]["base_sha256"] != selection["base_sha256"]:
        raise ValueError("Parent and child base models differ")
    prefix = f"checkpoints/c{selection['sources_seen']:08d}/"
    spec = copy.deepcopy(config["evaluation_spec"])
    spec.update(
        job=source["job"],
        alpha=1.0,
        checkpoint_record=prefix + "training.json",
        checkpoint_record_sha256=selection["training_sha256"],
        training_provenance_sha256=sha(root / provenance),
        adapter_directory=prefix + "adapter",
        adapter_sha256=selection["adapter_sha256"],
        inference_transform="untied-merge-cache-i10",
    )
    return spec


def prepare(
    repo, reference, shared_inputs, output, cards_off_only=False, current_parent=False
):
    from v22_assets import externalize
    from v22_jobs import digest, seal
    from v22_training import sha
    from v25_score_training import evaluation_payloads, measurement_contract

    from lifemate.run_io import atomic_json

    if current_parent and not cards_off_only:
        raise ValueError("The current R1 parent control must have cards off")
    if output.exists():
        raise ValueError("Preserve the existing paired parent plan")
    parent = json.loads((reference / "plan.local.json").read_text())
    preflight = json.loads((reference / "cpu-preflight.json").read_text())
    if sha(reference / "plan.local.json") != preflight["plan_sha256"]:
        raise ValueError("Reference training panel plan changed")
    labels = {}
    for name, pin in preflight["local_scoring_sha256"].items():
        path = reference / "scoring-local" / name
        if Path(name).is_absolute() or ".." in Path(name).parts or sha(path) != pin:
            raise ValueError("Local reference labels changed")
        labels[name] = path.read_bytes()
    handoff = json.loads((repo / "outputs/handoff/v22/A2B.json").read_text())
    contract = handoff["inference_contract"]
    config = {
        key: copy.deepcopy(parent["config"][key])
        for key in (
            "evaluation_spec",
            "h20_ids",
            "asr_name",
            "asr_kind",
            "batch_all_sample_clips",
            "synth_hold_manifest_sha256",
            "tool_cards",
        )
    }
    selected = None
    if current_parent:
        from v25_r1_parent import selected_parent

        selected = selected_parent(repo)
    config["fixed_fit_spec"] = (
        current_parent_spec(repo, config, selected)
        if selected is not None
        else parent_spec(repo, config, handoff["solution1_llm"])
    )
    files = evaluation_payloads(parent, shared_inputs)
    source = repo / contract["source_root"]
    for pattern in ("scripts/*.py", "src/lifemate/**/*.py"):
        for path in source.glob(pattern):
            files[path.relative_to(source).as_posix()] = path.read_bytes()
    code = Path(__file__).resolve().parents[1]
    overlays = [
        "src/lifemate/" + name + ".py"
        for name in (
            "tool_cards",
            "prompt_render",
            "native_agent",
            "backends",
            "pipeline",
        )
    ] + [
        "scripts/" + name + ".py"
        for name in (
            "submission_entrypoint",
            "v22_evaluate",
            "v25_parent_eval",
            "v25_train_evaluate",
            "v25_train_worker",
            "v22_release_asr",
            "v22_asr_task_eval",
        )
    ]
    for name in overlays:
        files[name] = (code / name).read_bytes()
    cards = code / "data/tool_cards/cards-v1.json"
    if sha(cards) != config["tool_cards"]["sha256"]:
        raise ValueError("Frozen cards changed")
    files["cards.json"] = cards.read_bytes()
    if cards_off_only:
        config["tool_cards"] = None
        del files["cards.json"]
    plan = {
        "job": output.parent.name if output.name == "launch" else output.name,
        "authorization": "USER-APPROVED v25-D parent baseline"
        if cards_off_only
        else "USER-APPROVED v25-D K-P2",
        "training": False,
        "hard_wall_seconds": 5400,
        "model": parent["model"],
        "packages": contract["packages"],
        "config": config,
        "tool_cards": config["tool_cards"],
        "variants": ["off"] if cards_off_only else ["off", "on"],
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
        "pins": {k: digest(v) for k, v in files.items()},
    }
    if current_parent:
        plan["current_parent_control"] = True
        plan["parent_checkpoint"] = (
            selected[4]["checkpoint"] if selected else "F5-c1646"
        )
        if selected is not None:
            plan["resume"] = selected[2]
    plan = externalize(plan, output.parent / "shared-assets")
    report = seal(plan, files["scripts/v25_parent_eval.py"], output)
    for name, raw in labels.items():
        target = output / "scoring-local" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    report.update(
        passed=True,
        samples_per_variant={"A152": 152, "H20": 20, "SYNTH_HOLD": 100},
        variants=plan["variants"],
        measurement_contract=measurement_contract(config),
        local_scoring_sha256=preflight["local_scoring_sha256"],
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        source_contract_commit=contract["commit"],
        inference_delta="none" if cards_off_only else "tool_cards only",
        weights_downloaded=False,
        required_private_datasets=[]
        if selected
        else [handoff["solution1_llm"]["dataset_slug"]],
    )
    if selected is not None:
        report["required_private_kernels"] = [selected[3]]
        report["r1_parent_selection"] = selected[4]
    atomic_json(output / "cpu-preflight.json", report)
    return report


def variant(config_path, checkpoint, output, cards, panels=None):
    from v25_train_evaluate import evaluate

    config = json.loads(config_path.read_text())
    for panel in panels or ("A152", "H20", "SYNTH_HOLD"):
        evaluate(config, checkpoint, panel, cards, output / cards / (panel + ".jsonl"))


def validate_plan(plan):
    baseline = plan["authorization"] == "USER-APPROVED v25-D parent baseline"
    if (
        plan["authorization"]
        not in {"USER-APPROVED v25-D K-P2", "USER-APPROVED v25-D parent baseline"}
        or plan["training"] is not False
        or not 0 < plan["hard_wall_seconds"] <= 5400
        or plan["evaluation_labels_uploaded"] is not False
        or plan["final_states_uploaded"] is not False
        or plan["config"]["fixed_fit_spec"]["alpha"] != 1
        or any("scoring" in name or name.startswith("pools/") for name in plan["pins"])
        or plan.get("variants", ["off", "on"])
        != (["off"] if baseline else ["off", "on"])
        or (
            baseline
            and (
                plan.get("tool_cards") is not None
                or plan["config"].get("tool_cards") is not None
                or "cards.json" in plan["pins"]
            )
        )
    ):
        raise ValueError("Require a bounded label-free paired parent measurement")


def evaluation_jobs(plan):
    """Use both GPUs without re-opening the closed cards comparison."""
    validate_plan(plan)
    if plan.get("variants") == ["off"]:
        return [
            ("parent-off-audio", "off", ["A152"]),
            ("parent-off-gold", "off", ["H20", "SYNTH_HOLD"]),
        ]
    return [(cards, cards, ["A152", "H20", "SYNTH_HOLD"]) for cards in ("off", "on")]


def run(plan):
    validate_plan(plan)
    stage = Path("/kaggle/temp") / plan["job"]
    output = Path("/kaggle/working")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    # This worker is embedded before its sealed code is importable.
    for name, encoded in plan["files"].items():
        import hashlib

        raw = base64.b64decode(encoded, validate=True)
        path = (stage / name).resolve()
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(raw).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Paired input changed or escaped staging")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v25_train_worker import command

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
    from v20_g1_evaluate import verify_fit_checkpoint
    from v20_model_download import download_model
    from v208_g1_eval_worker import locate_training, stage_asr

    from lifemate.run_io import atomic_json

    config = plan["config"]
    spec = config["fixed_fit_spec"]
    checkpoint = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "parent"
    )
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    verify_fit_checkpoint(checkpoint, base, spec)
    asr = stage_asr(Path("/kaggle/input"), stage / "asr", spec["asr_sha256"])
    config.update(
        base=str(base),
        asr_model=str(asr),
        evaluation_bundle=str(stage / "g1-evaluation"),
        synth_hold_bundle=str(stage / "synth-hold"),
        tool_cards={**plan["tool_cards"], "path": str(stage / "cards.json")}
        if plan["tool_cards"] is not None
        else None,
    )
    atomic_json(stage / "config.json", config)
    atomic_json(
        output / "input-provenance.json",
        {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "fit_spec": spec,
            "tool_cards": plan["tool_cards"],
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        },
    )
    processes, logs = [], []
    try:
        for index, (name, cards, panels) in enumerate(evaluation_jobs(plan)):
            log = (output / (name + ".log")).open("w")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        str(stage / "scripts/v25_parent_eval.py"),
                        "variant",
                        "--config-path",
                        str(stage / "config.json"),
                        "--checkpoint",
                        str(checkpoint),
                        "--output",
                        str(output / "predictions"),
                        "--cards",
                        cards,
                        "--panels",
                        *panels,
                    ],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    env=dict(
                        os.environ,
                        CUDA_VISIBLE_DEVICES=str(index),
                        PYTHONPATH=str(stage / "scripts")
                        + os.pathsep
                        + str(stage / "src"),
                        HF_HUB_OFFLINE="1",
                        TRANSFORMERS_OFFLINE="1",
                        TOKENIZERS_PARALLELISM="false",
                    ),
                )
            )
        if any(p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes):
            raise RuntimeError("Retain incomplete paired parent evidence")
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
    modes = parser.add_subparsers(dest="mode")
    prep = modes.add_parser("prepare")
    for name in ("repo", "reference", "shared-inputs", "output"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--cards-off-only", action="store_true")
    prep.add_argument("--current-parent", action="store_true")
    measure = modes.add_parser("variant")
    for name in ("config-path", "checkpoint", "output"):
        measure.add_argument("--" + name, type=Path, required=True)
    measure.add_argument("--cards", choices=("on", "off"), required=True)
    measure.add_argument("--panels", nargs="+", choices=("A152", "H20", "SYNTH_HOLD"))
    args = vars(parser.parse_args())
    mode, plan = args.pop("mode"), args.pop("plan")
    if plan is not None and mode is None:
        run(json.loads(plan.read_text()))
    elif mode == "prepare" and plan is None:
        print(json.dumps(prepare(**args)))
    elif mode == "variant" and plan is None:
        variant(**args)
    else:
        parser.error("Use --plan, prepare, or variant")


if __name__ == "__main__":
    main()
