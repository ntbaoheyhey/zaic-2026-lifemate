"""Prepare F4syn only from privately pinned accepted batches and the F4 parent."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_continue import continuation, refresh_evaluation_asr
from v22_jobs import digest, seal
from v22_training import epoch_rows
from v23_synth_hold import accepted_hold_assets
from v23_synth_train import configure_synth

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def pinned(repo, record, name):
    path = Path(repo) / record[name]
    if digest(path.read_bytes()) != record["files_sha256"][path.name]:
        raise ValueError("Accepted synthetic bytes differ from their private upload")
    return path


def prepare(
    repo, root, parent_plan, collected, output, shared_inputs, asr_record, asr_metadata
):
    repo, root, output = map(Path, (repo, root, output))
    if output.exists():
        raise ValueError("Preserve the existing frozen F4syn plan")
    datasets = json.loads((repo / "outputs/handoff/v22/datasets.json").read_text())
    batches = datasets.get("synth_batches", [])
    if not batches or any(
        b.get("status") != "AS1_PASS"
        or not b.get("private_group_verified")
        or not b.get("uploaded_bytes_verified")
        for b in batches
    ):
        raise ValueError("Require privately uploaded AS.1-passing SYNTH batches")
    handoff = json.loads((repo / "outputs/handoff/v22/B2A.json").read_text())
    noise = handoff["crossfit_transcripts_wpm"]
    if noise["status"] != "READY" or noise["leak_check"] != "pass":
        raise ValueError("F4syn requires ready train-only W-PM crossfit noise")
    parent = json.loads(Path(parent_plan).read_text())
    if parent.get("resume") or parent["job"] != "v22a-f4-fri-seg01":
        raise ValueError("Use the collected Friday F4 segment-one parent")
    plan = continuation(parent, collected, output.name)
    if plan["config"]["arm_name"] != "F4":
        raise ValueError("F4syn must be initialized from F4 segment one")
    plan = refresh_evaluation_asr(plan, asr_record, asr_metadata, shared_inputs)
    plan = expand_assets(plan, shared_inputs)
    payloads = {n: base64.b64decode(v) for n, v in plan["files"].items()}
    config = plan["config"]
    pools = {
        n: [json.loads(line) for line in payloads[path].splitlines()]
        for n, path in config["pools"].items()
    }
    noisy = datasets["pools"]["NOISY_ALL"]
    noisy_payload = (repo / noisy["training"]).read_bytes()
    if digest(noisy_payload) != noisy["training_sha256"]:
        raise ValueError("W-PM pool differs from its pin")
    if (
        datasets["asr"].get("name") != "W-PM-crossfit"
        or not datasets["asr"].get("crossfit_ready")
        or datasets["asr"].get("files", {}).get(noise["path"])
        != noise["transcripts_sha256"]
    ):
        raise ValueError("Noisy pool provenance is not the ready W-PM transcript set")
    pools["NOISY_ALL"] = [json.loads(line) for line in noisy_payload.splitlines()]
    pools["SYNTH"] = []
    for batch in batches:
        pools["SYNTH"].extend(read_jsonl(pinned(repo, batch, "training")))
    exclusions = json.loads((repo / "outputs/handoff/v22/C2A.json").read_text()).get(
        "synth_quality_exclusions", {}
    )
    excluded_ids = set(exclusions.get("row_ids", []))
    removed = [row["id"] for row in pools["SYNTH"] if row["id"] in excluded_ids]
    pools["SYNTH"] = [row for row in pools["SYNTH"] if row["id"] not in excluded_ids]
    hold = read_jsonl(pinned(repo, batches[0], "hold"))
    if len(hold) != 100:
        raise ValueError("Require the fixed 100-row hold from the first accepted batch")
    hold_ids = {r["id"] for r in hold} | {r["parent_id"] for r in hold}
    if any(r["id"] in hold_ids or r["parent_id"] in hold_ids for r in pools["SYNTH"]):
        raise ValueError("SYNTH training overlaps the frozen first-batch hold")
    if len({r["id"] for r in pools["SYNTH"]}) != len(pools["SYNTH"]):
        raise ValueError("Accepted SYNTH batches contain duplicate IDs")
    payloads[config["pools"]["NOISY_ALL"]] = noisy_payload
    synth_path = "pools/SYNTH.jsonl"
    payloads[synth_path] = b"".join(
        (json.dumps(r, ensure_ascii=False) + "\n").encode() for r in pools["SYNTH"]
    )
    pins = {
        **config["pool_pins"],
        "NOISY_ALL": digest(noisy_payload),
        "SYNTH": digest(payloads[synth_path]),
    }
    config = configure_synth(
        config,
        {name: len(rows) for name, rows in pools.items()},
        pins,
        plan["resume"]["next_position"],
        batches,
    )
    config["pools"]["SYNTH"] = synth_path
    config["noisy_pool_provenance"] = datasets["asr"]
    payloads.update(accepted_hold_assets(repo, hold))
    config.update(
        synth_hold_bundle="synth-hold",
        synth_hold_manifest_sha256=digest(payloads["synth-hold/manifest.json"]),
        synth_quality_excluded_ids=removed,
    )
    for name in (
        "v22_training.py",
        "v22_evaluate.py",
        "v22_worker.py",
        "v22_resume.py",
        "v23_synth_train.py",
        "v23_synth_hold.py",
    ):
        payloads["scripts/" + name] = Path(__file__).with_name(name).read_bytes()
    plan.update(
        authorization="USER-APPROVED v23.2-A",
        hard_wall_seconds=min(plan["hard_wall_seconds"], 39600),
        config=config,
        files={
            name: base64.b64encode(value).decode() for name, value in payloads.items()
        },
        pins={name: digest(value) for name, value in payloads.items()},
    )
    plan = externalize(plan, shared_inputs)
    report = seal(plan, payloads["scripts/v22_worker.py"], output)
    epoch = epoch_rows(config["arm"], pools, 0, set())
    report.update(
        passed=True,
        rows_per_epoch=len(epoch),
        rows_by_pool=config["arm"]["datasets"],
        synth_fraction=config["arm"]["datasets"]["SYNTH"] / len(epoch),
        batch_snapshot=[b["batch"] for b in batches],
        resume=plan["resume"],
        planned_updates=config["planned_updates"],
        checkpoint_interval=720,
        public_checkpoint_sources=config["public_checkpoint_sources"],
        synth_hold_rows=100,
        gpu_jobs_launched=0,
    )
    atomic_json(output / "cpu-preflight.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "root",
        "parent-plan",
        "collected",
        "output",
        "shared-inputs",
        "asr-record",
        "asr-metadata",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(**vars(args))))


if __name__ == "__main__":
    main()
