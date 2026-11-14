"""Prepare K1 and configure R1 from an exact scored parent optimizer state."""

from __future__ import annotations

import argparse
import base64
import copy
import json
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import digest, seal
from v22_training import fingerprint, planned_updates, resumed_state, sha

from lifemate.run_io import atomic_json


def configure(reference, parent, state, pools, *, sources=2160, arm_name="K1"):
    if arm_name not in {"K1", "R1"} or sources < 720 or sources % 720:
        raise ValueError("K1 and R1 use 720-source checkpoints")
    if state["fingerprint"] != fingerprint(parent["arm"], parent["pool_pins"]):
        raise ValueError("Exact parent recipe and state differ")
    if state.get("nonfinite_loss") or not parent["arm"]["final_all_data"]:
        raise ValueError("Require a finite all-train parent")
    config = copy.deepcopy(reference)
    arm = config["arm"]
    counts = arm["datasets"]
    if arm_name == "K1":
        if counts["SYNTH"] / sum(counts.values()) > 0.3:
            raise ValueError("Keep the complete F5syn mix at no more than 30 percent")
    elif (
        set(counts) != {"RFT_MIX"}
        or type(counts["RFT_MIX"]) is not int
        or counts["RFT_MIX"] != len(pools["RFT_MIX"])
        or counts["RFT_MIX"] <= 0
    ):
        raise ValueError("R1 requires the complete reviewed reward/normal mixed pool")
    if arm_name == "R1":
        arm["paired_rft"] = True
    arm.update(
        init="F5-c1646-exact" if arm_name == "K1" else "R1-parent-exact",
        learning_rate=2.5e-5,
        warmup_ratio=0.03,
        epochs=None,
        time_cap_hours=8 if arm_name == "K1" else 6,
        source_budget=state["sources_seen"] + sources,
        probe_stops_enabled=False,
    )
    config.pop("alarms", None)
    position = {k: state[k] for k in ("epoch", "cursor", "sources_seen")}
    config.update(
        arm_name=arm_name,
        charged_seconds=0,
        checkpoint_interval=720,
        checkpoint_source_offset=state["sources_seen"],
        lr_schedule_offset=state["attempted_updates"],
        planned_updates=planned_updates(
            {**arm, "source_budget": sources}, pools, set(), checkpoint_interval=720
        ),
        wave_pilot={
            "sources": 720,
            "total_sources": sources,
            "parent_sources": state["sources_seen"],
        },
        wave_transition={
            "from_arm": copy.deepcopy(parent["arm"]),
            "from_pool_pins": copy.deepcopy(parent["pool_pins"]),
            "from_fingerprint": state["fingerprint"],
            "from_position": position,
            "to_fingerprint": fingerprint(arm, config["pool_pins"]),
            "to_position": {**position, "epoch": 0, "cursor": 0},
            "attempted_updates": state["attempted_updates"],
        },
    )
    resumed_state(config, state)
    return config


def exact_parent(repo):
    handoff = json.loads((repo / "outputs/handoff/v22/A2B.json").read_text())
    selected = handoff["solution1_llm"]
    if selected["checkpoint"] != "F5-c1646" or selected["alpha"] != 1:
        raise ValueError("Require the pinned scored F5 parent")
    snapshot = repo / handoff["A_training_reproduction"]["snapshot"]
    parent = json.loads(
        (snapshot / "stages" / selected["source_job"] / "v22-plan.json").read_text()
    )
    folder = (
        repo
        / "outputs/kaggle"
        / selected["source_job"]
        / "collected/fit/checkpoints/c00001646"
    )
    record = json.loads((folder / "training.json").read_text())
    receipt = json.loads((folder / "resume-receipt.json").read_text())
    transfer = repo / selected["transport_receipt"]
    if sha(transfer) != selected["transport_receipt_sha256"]:
        raise ValueError("Parent exact-state transport changed")
    transported = {
        x["file"]: x["sha256"] for x in json.loads(transfer.read_text())["files"]
    }
    if transported["fit/checkpoints/c00001646/resume-receipt.json"] != sha(
        folder / "resume-receipt.json"
    ):
        raise ValueError("Parent resume receipt differs from its pinned transport")
    if (
        sha(folder / "training.json") != selected["source_checkpoint_record_sha256"]
        or receipt["files_sha256"]["training.json"]
        != selected["source_checkpoint_record_sha256"]
        or record["adapter_sha256"] != selected["adapter_sha256"]
        or receipt["fingerprint"] != record["state"]["fingerprint"]
        or any(
            receipt["next_position"][k] != record["state"][k]
            for k in receipt["next_position"]
        )
        or "optimizer.pt" not in receipt["files_sha256"]
    ):
        raise ValueError("Parent checkpoint or exact-state receipt changed")
    return (
        parent["config"],
        record["state"],
        {
            "parent_job": selected["source_job"],
            "receipt_sha256": sha(folder / "resume-receipt.json"),
            "next_position": receipt["next_position"],
        },
        selected["dataset_slug"],
    )


def prepare(
    repo, reference, shared_inputs, output, rft_mix=None, reward_gate=None, kp1=None
):
    if any(x is not None for x in (rft_mix, reward_gate, kp1)) and not all(
        x is not None for x in (rft_mix, reward_gate, kp1)
    ):
        raise ValueError("R1 requires the mixed pack and both measured decisions")
    arm_name = "R1" if rft_mix is not None else "K1"
    total_seconds = 21600 if arm_name == "R1" else 28800
    if output.exists():
        raise ValueError("Preserve an existing continuation plan")
    original = json.loads((reference / "plan.local.json").read_text())
    checked = json.loads((reference / "cpu-preflight.json").read_text())
    if sha(reference / "plan.local.json") != checked["plan_sha256"]:
        raise ValueError("Pinned card training reference changed")
    labels = {}
    for name, pin in checked["local_scoring_sha256"].items():
        path = reference / "scoring-local" / name
        if Path(name).is_absolute() or ".." in Path(name).parts or sha(path) != pin:
            raise ValueError("Local scoring pin changed")
        labels[name] = path.read_bytes()
    expanded = expand_assets(original, shared_inputs)
    files = {k: base64.b64decode(v) for k, v in expanded["files"].items()}
    if any("scoring" in name for name in files):
        raise ValueError("No scoring labels may enter training uploads")
    config = original["config"]
    pools = {}
    for name, path in config["pools"].items():
        if digest(files[path]) != config["pool_pins"][name]:
            raise ValueError("Pinned card pool changed")
        pools[name] = [json.loads(line) for line in files[path].splitlines()]
    cards = original["tool_cards"]
    if rft_mix is not None:
        from v25_r1_inputs import attach

        config, files, pools, cards = attach(original, files, rft_mix, reward_gate, kp1)
    selected = None
    if arm_name == "R1":
        from v25_r1_parent import selected_parent

        selected = selected_parent(repo)
    if selected is None:
        parent, state, resume, dataset = exact_parent(repo)
    else:
        parent, state, resume, kernel_source, selection = selected
        if (
            parent["evaluation_spec"]["base_sha256"]
            != config["evaluation_spec"]["base_sha256"]
        ):
            raise ValueError(
                "R1 parent and training reference use different base models"
            )
    config = configure(config, parent, state, pools, arm_name=arm_name)
    job = output.parent.name if output.name == "launch" else output.name
    config["job"] = job
    for name in (
        "v22_training",
        "v22_resume",
        "v24_wave",
        "v25_train_worker",
        "v25_train_evaluate",
    ):
        files["scripts/" + name + ".py"] = (
            Path(__file__).with_name(name + ".py").read_bytes()
        )
    plan = {
        k: original[k] for k in ("model", "packages", "template_sha256", "tool_cards")
    }
    plan.update(
        job=job,
        authorization="USER-APPROVED v25-D " + arm_name,
        training=True,
        hard_wall_seconds=14400,
        evaluation_reserve_seconds=3600,
        config=config,
        resume=resume,
        segment_sources=720,
        segment_kind="pilot",
        total_arm_wall_seconds=total_seconds,
        tool_cards=cards,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        source_budget_receipt={
            "added_sources_cap": 2160,
            "parent_sources": state["sources_seen"],
            "parent": resume,
        },
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: digest(v) for k, v in files.items()},
    )
    if arm_name == "R1":
        plan["parent_checkpoint"] = selection["checkpoint"] if selected else "F5-c1646"
    plan = externalize(plan, output.parent / "shared-assets")
    report = seal(plan, files["scripts/v25_train_worker.py"], output)
    for name, raw in labels.items():
        target = output / "scoring-local" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    report.update(
        passed=True,
        launch_ready=False,
        launch_blockers=(
            [
                "K-P1 pass",
                "training-pack provenance clearance",
                "released account and live quota",
            ]
            if arm_name == "K1"
            else [
                "C immutable rewarded-pack review",
                "released account and live quota",
            ]
        ),
        segment_kind="pilot",
        resume=resume,
        first_checkpoint_sources=state["sources_seen"] + 720,
        source_budget_receipt=plan["source_budget_receipt"],
        total_arm_wall_seconds=total_seconds,
        local_scoring_sha256=checked["local_scoring_sha256"],
        required_private_datasets=[] if selected else [dataset],
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        card_pool_report_sha256=checked["card_pool_report_sha256"],
        weights_downloaded=False,
        pilot_execution="The first 720-source checkpoint ends segment one. Score on the Mac before an exact-state continuation; the same fresh cosine spans both segments.",
    )
    if selected is not None:
        report["required_private_kernels"] = [kernel_source]
        report["r1_parent_selection"] = selection
    if rft_mix is not None:
        report["reward_mix_report_sha256"] = sha(rft_mix / "report.json")
        report["reward_gate_sha256"] = sha(reward_gate / "report.json")
        report["K_P1_sha256"] = sha(kp1)
        report["review_scope"] = (
            "CPU plan only; the actual mixed pack still requires C review before launch"
        )
    atomic_json(output / "cpu-preflight.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "reference", "shared-inputs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("rft-mix", "reward-gate", "kp1"):
        parser.add_argument("--" + name, type=Path)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
