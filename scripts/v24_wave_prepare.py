"""Seal a W2a final continuation or a public-selected W2b exact checkpoint."""

from __future__ import annotations

import argparse
import base64
import copy
import json
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import digest, finish_timestamp, seal
from v22_training import fingerprint
from v23_synth_hold import accepted_hold_assets
from v24_mining_prepare import file_sha
from v24_wave import configure, validate_budget

from lifemate.run_io import atomic_json


def final_parent(parent, collected, checkpoint=None):
    """Read an exact saved checkpoint, including a cancelled run's latest save."""
    collected = Path(collected)
    collection = json.loads((collected / "collection.json").read_text())
    cancelled = collection["remote_status"] in {"CANCELLED", "CANCEL_ACKNOWLEDGED"}
    if collection["job"] != parent["job"] or collection["remote_status"] not in {
        "COMPLETE",
        "ERROR",
        "CANCELLED",
        "CANCEL_ACKNOWLEDGED",
    }:
        raise ValueError("Collect a terminal parent before preparing its child")

    def checked(name):
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or file_sha(path) != collection[
            "files_sha256"
        ].get(name):
            raise ValueError("Collected parent receipt changed")
        return json.loads(path.read_text())

    selected = checkpoint is not None
    latest = None if selected else checked("fit/latest.json")
    checkpoint = checkpoint if selected else latest["checkpoint"]
    if Path(checkpoint).name != checkpoint:
        raise ValueError("Invalid parent checkpoint name")
    prefix = "fit/checkpoints/" + checkpoint + "/"
    record = checked(prefix + "training.json")
    receipt = checked(prefix + "resume-receipt.json")
    queue = checked("fit/evaluation-queue/" + checkpoint + ".json")
    position = {
        key: (record["state"] if selected else latest)[key]
        for key in ("epoch", "cursor", "sources_seen")
    }
    expected = fingerprint(parent["config"]["arm"], parent["config"]["pool_pins"])
    if (
        # API cancellation cannot mark the last durable checkpoint as final.
        # All saved-position, optimizer, adapter and fingerprint checks still apply.
        (not selected and not queue["final"] and not cancelled)
        or queue["sources_seen"] != position["sources_seen"]
        or receipt["next_position"] != position
        or receipt["fingerprint"] != expected
        or record["state"]["fingerprint"] != expected
        or any(record["state"][key] != value for key, value in position.items())
        or receipt["files_sha256"]["training.json"]
        != file_sha(collected / prefix / "training.json")
        or not {"optimizer.pt", "adapter/adapter_model.safetensors"}
        <= set(receipt["files_sha256"])
    ):
        raise ValueError("Require the exact final adapter, optimizer and source cursor")
    return record["state"], {
        "parent_job": parent["job"],
        "receipt_sha256": file_sha(collected / prefix / "resume-receipt.json"),
        "next_position": position,
    }


def prepare(
    repo,
    parent_plan,
    collected,
    shared_inputs,
    output,
    arm,
    *,
    resample=None,
    sources=3600,
    finish_by=None,
    wave="W2a",
    checkpoint=None,
    seed=None,
    hours=None,
    hypothesis=None,
    synth_share=None,
):
    repo, output, shared_inputs = Path(repo), Path(output), Path(shared_inputs)
    if output.exists():
        raise ValueError("Preserve an existing frozen wave plan")
    if finish_by is not None:
        finish_timestamp(finish_by)
    parent = json.loads(Path(parent_plan).read_text())
    if wave == "W2a" and checkpoint is not None:
        raise ValueError("W2a must select the final checkpoint")
    if wave == "W2b" and checkpoint is None:
        raise ValueError("W2b must name its public-selected checkpoint")
    state, resume = final_parent(parent, collected, checkpoint)
    expanded = expand_assets(parent, shared_inputs)
    payloads = {
        name: base64.b64decode(value) for name, value in expanded["files"].items()
    }
    config = parent["config"]
    pools = {
        name: [json.loads(line) for line in payloads[path].splitlines()]
        for name, path in config["pools"].items()
    }
    pins = copy.deepcopy(config["pool_pins"])
    for name, path in config["pools"].items():
        if digest(payloads[path]) != pins[name]:
            raise ValueError("Parent pool changed before wave preparation")
    share = (
        synth_share
        if wave == "W2b"
        else 0.5
        if arm == "F5-S50"
        else 0.3
        if "syn" in arm
        else None
    )
    report = None
    if share is not None:
        if resample is None:
            raise ValueError("Synthetic waves require a reviewed resample")
        resample = Path(resample)
        report = json.loads((resample / "report.json").read_text())
        if report.get("hard_examples") and wave != "W2b":
            raise ValueError("Hard-example resamples are reserved for W2b")
        if (
            report["status"] != "PASS"
            or report["rendered_examples"] != 5
            or report["test_source_count"]
            or report["train_replay_text_duplicates"]
            or not report.get("render_review_pass")
        ):
            raise ValueError("Finish the leak check and five-row renderer review")
        for name, pin in report["files_sha256"].items():
            if file_sha(resample / name) != pin:
                raise ValueError("Reviewed resample changed")
        raw = (resample / "training.jsonl").read_bytes()
        payloads["pools/SYNTH.jsonl"] = raw
        pools["SYNTH"] = [json.loads(line) for line in raw.splitlines()]
        pins["SYNTH"] = digest(raw)
    child = configure(
        config,
        state,
        arm,
        pools,
        pins,
        sources=sources,
        synth_share=share,
        wave=wave,
        seed=seed,
        hours=hours,
        hypothesis=hypothesis,
    )
    child["job"] = output.name
    if report is not None:
        child["pools"]["SYNTH"] = "pools/SYNTH.jsonl"
        child["synth_batch_snapshot"] = report["batches"]
        child["synth_resample_report_sha256"] = file_sha(resample / "report.json")
        if report.get("hard_examples"):
            child["hard_example_pack"] = copy.deepcopy(report["hard_examples"])
    if not child.get("synth_hold_bundle"):
        data = json.loads((repo / "outputs/handoff/v22/datasets.json").read_text())
        batch = data["synth_batches"][0]
        hold = repo / batch["hold"]
        if file_sha(hold) != batch["files_sha256"][hold.name]:
            raise ValueError("The fixed first-batch hold changed")
        payloads.update(
            accepted_hold_assets(
                repo, [json.loads(line) for line in hold.read_text().splitlines()]
            )
        )
        child.update(
            synth_hold_bundle="synth-hold",
            synth_hold_manifest_sha256=digest(payloads["synth-hold/manifest.json"]),
        )
    # Only worker implementation changes; natural data and evaluation ASR stay pinned.
    for name in (
        "v22_training.py",
        "v22_worker.py",
        "v22_evaluate.py",
        "v22_resume.py",
        "v23_synth_hold.py",
        "v24_wave.py",
    ):
        payloads["scripts/" + name] = Path(__file__).with_name(name).read_bytes()
    plan = copy.deepcopy(parent)
    for key in ("pilot", "pilot_continuation", "finish_by"):
        plan.pop(key, None)
    plan.update(
        job=output.name,
        authorization="USER-APPROVED v25-A W2b"
        if wave == "W2b"
        else "USER-APPROVED v24-A W2a",
        training=True,
        smoke=False,
        hard_wall_seconds=int(child["arm"]["time_cap_hours"] * 3600),
        config=child,
        resume=resume,
        files={
            name: base64.b64encode(value).decode() for name, value in payloads.items()
        },
        pins={name: digest(value) for name, value in payloads.items()},
    )
    if finish_by is not None:
        plan["finish_by"] = finish_by
    validate_budget(plan, resume)
    plan = externalize(plan, shared_inputs)
    preflight = seal(plan, payloads["scripts/v22_worker.py"], output)
    preflight.update(
        passed=True,
        required_quota_hours=child["arm"]["time_cap_hours"] + 0.7,
        parent_job=parent["job"],
        parent_plan_sha256=file_sha(parent_plan),
        resume=resume,
        wave_pilot=child["wave_pilot"],
        natural_pools_unchanged=True,
        evaluation_asr_unchanged=True,
        weights_downloaded=False,
    )
    atomic_json(output / "cpu-preflight.json", preflight)
    return preflight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "parent-plan", "collected", "shared-inputs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--resample", type=Path)
    parser.add_argument("--sources", type=int, default=3600)
    parser.add_argument("--wave", choices=("W2a", "W2b"), default="W2a")
    parser.add_argument("--checkpoint")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--hours", type=float)
    parser.add_argument("--hypothesis")
    parser.add_argument("--synth-share", type=float)
    parser.add_argument("--finish-by", help="Timezone-qualified calendar deadline")
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
