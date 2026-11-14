"""Pin the base-to-F5 source budget and seal a label-free KB training segment."""

from __future__ import annotations

import argparse
import ast
import base64
import copy
import json
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import digest, seal
from v22_training import planned_updates, sha
from v25_card_eval import validate_visible

from lifemate.run_io import atomic_json


def chain_budget(repo):
    repo = Path(repo)
    bus = repo / "outputs/handoff/v22"
    handoff = json.loads((bus / "A2B.json").read_text())
    reproduction = handoff["A_training_reproduction"]
    manifest = repo / reproduction["manifest"]
    if sha(manifest) != reproduction["manifest_sha256"]:
        raise ValueError("Original reproduction chain changed")
    fragment = json.loads(manifest.read_text())
    first = fragment["stages"][0]
    root = repo / reproduction["snapshot"] / "stages" / first["id"]
    paths = [
        "bundle/config.json",
        "scripts/v20_train_core.py",
        "scripts/v20_g0_cuda.py",
    ]
    for name in paths:
        if sha(root / name) != first["source_files_sha256"][name]:
            raise ValueError("Original base training source changed")
    original = json.loads((root / paths[0]).read_text())
    function = next(
        n
        for n in ast.parse((root / paths[1]).read_text()).body
        if isinstance(n, ast.FunctionDef) and n.name == "cosine_lr"
    )
    defaults = dict(
        zip(
            [a.arg for a in function.args.args][-len(function.args.defaults) :],
            [ast.literal_eval(n) for n in function.args.defaults],
            strict=True,
        )
    )
    first_record = repo / "outputs/kaggle" / first["id"] / "collected/fit/training.json"
    first_state = json.loads(first_record.read_text())
    if first_state["source_config"] != original or original.get("resume_directory"):
        raise ValueError("Require the original untouched-base stage")
    for name, pin in first_state["adapter_sha256"].items():
        if first["output_files_sha256"].get("fit/adapter/" + name) != pin:
            raise ValueError("Original base-stage adapter changed")
    f5_plan = (
        repo / reproduction["snapshot"] / "stages/v22a-f5-fri-seg01-r02/v22-plan.json"
    )
    parent = json.loads(f5_plan.read_text())["init_spec"]
    c2_record = (
        repo
        / "outputs/kaggle"
        / parent["job"]
        / "collected"
        / parent["checkpoint_record"]
    )
    if sha(c2_record) != parent["checkpoint_record_sha256"]:
        raise ValueError("F5's C2 parent checkpoint changed")
    c2 = json.loads(c2_record.read_text())["guard"]["sources_seen"]
    selected = handoff["solution1_llm"]
    f5_record = (
        repo
        / "outputs/kaggle"
        / selected["source_job"]
        / "collected/fit/checkpoints"
        / f"c{selected['sources_seen']:08d}"
        / "training.json"
    )
    if sha(f5_record) != selected["source_checkpoint_record_sha256"]:
        raise ValueError("The scored F5 checkpoint changed")
    f5 = json.loads(f5_record.read_text())["state"]["sources_seen"]
    # I13 consumed one source per attempted update, including skipped FP16 steps.
    if original.get("gradient_accumulation", 1) != 1:
        raise ValueError("Recount the original base-stage source log")
    counts = {
        first["id"]: first_state["attempts"],
        parent["job"]: c2,
        selected["source_job"]: f5,
    }
    return {
        "stage_sources": counts,
        "chain_sources": sum(counts.values()),
        "source_budget": min(10000, sum(counts.values())),
        "learning_rate": original["learning_rate"],
        "warmup_ratio": defaults["warmup_ratio"],
        "rank": original["rank"],
        "base_model": selected["base_model"],
        "base_revision": selected["base_revision"],
        "evidence_sha256": {
            str(p.relative_to(repo)): sha(p)
            for p in [
                manifest,
                first_record,
                c2_record,
                f5_record,
                f5_plan,
                *[root / n for n in paths],
            ]
        },
        "counting": "Consumed sources include skipped updates; C2 exact-resume segments count once cumulatively.",
    }


def label_free_assets(payloads):
    """Separate every scoring file before constructing any uploaded plan."""
    files, local = {}, {}
    for name, raw in payloads.items():
        if "scoring" in name:
            local[name] = raw
        elif name.startswith(("g1-evaluation/", "synth-hold/", "asr/")):
            files[name] = raw
    for prefix in ("g1-evaluation", "synth-hold"):
        path = prefix + "/manifest.json"
        manifest = json.loads(files[path])
        manifest["files_sha256"] = {
            name: pin
            for name, pin in manifest["files_sha256"].items()
            if "scoring" not in name
        }
        manifest.update(evaluation_labels_uploaded=False, final_states_uploaded=False)
        for name, pin in manifest["files_sha256"].items():
            if digest(files[prefix + "/" + name]) != pin:
                raise ValueError("Evaluation input changed before label removal")
        files[path] = (json.dumps(manifest) + "\n").encode()
        validate_visible(
            [json.loads(line) for line in files[prefix + "/gold.jsonl"].splitlines()]
        )
    for line in files["g1-evaluation/audio.jsonl"].splitlines():
        if set(json.loads(line)) - {"id", "context", "history", "audio"}:
            raise ValueError("Audio inference contains a nonvisible field")
    return files, local


def configure(recipe, pools, pins, budget):
    arm = copy.deepcopy(recipe)
    arm.update(
        init="base",
        learning_rate=budget["learning_rate"],
        warmup_ratio=budget["warmup_ratio"],
        source_budget=budget["source_budget"],
        time_cap_hours=21,
        epochs=None,
        probe_stops_enabled=False,
    )
    if not arm["final_all_data"] or not 0 < arm["source_budget"] <= 10000:
        raise ValueError("Require a bounded all-train base recipe")
    counts = arm["datasets"]
    if counts["SYNTH"] / sum(counts.values()) > 0.3:
        raise ValueError("Synthetic share exceeds the pinned recipe")
    return {
        "arm_name": "KB",
        "arm": arm,
        "pool_pins": pins,
        "excluded_ancestry": [],
        "pools": {k: "pools/" + k + ".jsonl" for k in pools},
        "checkpoint_interval": 720,
        "planned_updates": planned_updates(arm, pools, set(), checkpoint_interval=720),
        "watchdog_seconds": 50,
        "pilot_panels": ["A152", "H20", "SYNTH_HOLD"],
        "alarms": {
            "nonfinite_loss": "stop",
            "segment1_A152_delta_floor": -20,
            "comparison": "F5-c1646 A152@50",
            "scoring": "Mac only",
        },
    }


def prepare(repo, parent_plan, shared_inputs, pack, audit, cards, output):
    repo, pack, audit, cards, output = map(Path, (repo, pack, audit, cards, output))
    if output.exists():
        raise ValueError("Preserve the existing KB plan")
    report = json.loads((pack / "report.json").read_text())
    review = json.loads((audit / "render-review.json").read_text())
    if (
        report["status"] != "PASS"
        or not review["render_review_pass"]
        or review["report_sha256"] != sha(pack / "report.json")
        or review["rendered_sha256"] != sha(pack / "rendered-5.jsonl")
        or sha(cards) != report["cards_sha256"]
    ):
        raise ValueError("Require the pinned reviewed card rendering")
    pools, pins = {}, {}
    parent = json.loads(Path(parent_plan).read_text())
    expanded = expand_assets(parent, shared_inputs)
    files, local = label_free_assets(
        {n: base64.b64decode(v) for n, v in expanded["files"].items()}
    )
    for name, info in report["pools"].items():
        raw = (pack / info["training"]).read_bytes()
        if digest(raw) != info["training_sha256"]:
            raise ValueError("Card training pool changed")
        files["pools/" + name + ".jsonl"] = raw
        pools[name] = [json.loads(line) for line in raw.splitlines()]
        pins[name] = digest(raw)
    budget = chain_budget(repo)
    config = configure(report["recipe"], pools, pins, budget)
    base_config = parent["config"]
    for key in (
        "evaluation_spec",
        "h20_ids",
        "asr_name",
        "asr_kind",
        "batch_all_sample_clips",
    ):
        config[key] = copy.deepcopy(base_config[key])
    handoff = json.loads((repo / "outputs/handoff/v22/A2B.json").read_text())
    contract = handoff["inference_contract"]
    config["evaluation_spec"].update(
        controller=copy.deepcopy(contract["controller"]),
        evaluation_manifest_sha256=digest(files["g1-evaluation/manifest.json"]),
    )
    config.update(
        synth_hold_bundle="synth-hold",
        synth_hold_manifest_sha256=digest(files["synth-hold/manifest.json"]),
        tool_cards={"path": "cards.json", "sha256": report["cards_sha256"]},
    )
    source = repo / contract["source_root"]
    for pattern in ("scripts/*.py", "src/lifemate/**/*.py"):
        for path in source.glob(pattern):
            files[path.relative_to(source).as_posix()] = path.read_bytes()
    code = Path(__file__).resolve().parents[1]
    overlays = [
        "src/lifemate/" + n + ".py"
        for n in ("tool_cards", "prompt_render", "native_agent", "backends", "pipeline")
    ]
    overlays += [
        "scripts/" + n + ".py"
        for n in (
            "submission_entrypoint",
            "v22_training",
            "v22_resume",
            "v22_evaluate",
            "v25_train_worker",
            "v25_train_evaluate",
            "v22_release_asr",
            "v22_asr_task_eval",
        )
    ]
    for name in overlays:
        files[name] = (code / name).read_bytes()
    files["cards.json"] = cards.read_bytes()
    plan = {key: parent[key] for key in ("model", "template_sha256")}
    config["job"] = output.parent.name if output.name == "launch" else output.name
    plan.update(
        job=config["job"],
        authorization="USER-APPROVED v25-D KB",
        training=True,
        packages=contract["packages"],
        hard_wall_seconds=41400,
        config=config,
        tool_cards=config["tool_cards"],
        source_budget_receipt=budget,
        segment_sources=min(2880, budget["source_budget"]),
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: digest(v) for k, v in files.items()},
    )
    plan = externalize(plan, output.parent / "shared-assets")
    preflight = seal(plan, files["scripts/v25_train_worker.py"], output)
    for name, raw in local.items():
        target = output / "scoring-local" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    preflight.update(
        passed=True,
        launch_ready=False,
        launch_blockers=[
            "C training-pack source review",
            "Explicit account release and live quota",
        ],
        source_budget_receipt=budget,
        segment_sources=plan["segment_sources"],
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        inference_contract_commit=contract["commit"],
        contract_delta="tool_cards only",
        card_pool_report_sha256=sha(pack / "report.json"),
        local_scoring_sha256={name: digest(raw) for name, raw in local.items()},
        weights_downloaded=False,
    )
    atomic_json(output / "cpu-preflight.json", preflight)
    return preflight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "parent-plan",
        "shared-inputs",
        "pack",
        "audit",
        "cards",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
