"""Prepare the authorized A3 public pair; never launch a GPU or package a solution."""

import argparse
import base64
import hashlib
import json
import runpy
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src", "work/v22", "work/v23a"]
from autopilot_state import locked
from friday_public_asr import resolve
from lifemate.run_io import atomic_json
from v208_public_worker import validate_plan
from v22_evaluate import checkpoint_spec
from v22_public import prepare_job
from v22_training import sha


def load(path):
    return json.loads(Path(path).read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=["F4syn", "F5syn", "F4", "F3", "F5", "F5-seg1", "D1", "soup-F4-F4s"])
    parser.add_argument("--phase", choices=["first", "final"], default="first")
    parser.add_argument("--root", type=Path, default=Path.home() / "Downloads/train+public_test")
    parser.add_argument("--shard", type=int, choices=[0, 1])
    parser.add_argument("--pair", type=int, choices=[0, 1], default=0)
    args = parser.parse_args()
    if args.shard is None:
        for index in (0, 1):
            subprocess.run([sys.executable, __file__, args.arm, "--phase", args.phase,
                            "--root", str(args.root), "--shard", str(index),
                            "--pair", str(args.pair)], check=True)
        return
    assert args.phase == "first" or args.arm in {"F4syn", "F5syn"}, "Only synthetic arms have an additional A3 final measurement"
    bus = Path("outputs/handoff/v22")
    schedule = load(bus / "v23A-A3-public-plan.json")
    is_soup = args.arm == "soup-F4-F4s"
    entry = (schedule["soup"]["parent_jobs"][0] if is_soup else
             next(row for row in schedule["jobs"] if row["arm"] == args.arm))
    parent = entry["job"]
    collected = Path("outputs/kaggle") / parent / "collected"
    choose = runpy.run_path("work/v23a/select-a3-checkpoints.py")["select"]
    soup_parent = None
    if is_soup:
        second_entry = schedule["soup"]["parent_jobs"][1]
        second_collected = Path("outputs/kaggle") / second_entry["job"] / "collected"
        second_selected = choose(second_entry, second_collected)
        if second_selected is None:
            print(json.dumps({"arm": args.arm, "status": "WAITING_FOR_BOTH_EPOCH_END_CHECKPOINTS", "gpu_jobs_launched": 0}))
            return
        soup_parent = {**second_entry, **second_selected}
    if args.phase == "first":
        selected = choose(entry, collected)
    elif (collected / "collection.json").exists():
        latest = load(collected / "fit/latest.json")
        selected = choose({"job": parent, "first_public_sources": latest["sources_seen"]}, collected)
    else:
        selected = None
    if selected is None:
        print(json.dumps({"arm": args.arm, "phase": args.phase, "status": "WAITING_FOR_REMOTE_CHECKPOINT_METADATA", "gpu_jobs_launched": 0}))
        return
    checkpoint = selected["checkpoint"]
    plan_path = Path(entry["training_manifest"])
    assert sha(plan_path) == entry["plan_sha256"]
    model_plan = load(plan_path)
    assert model_plan["config"]["job"] == parent
    claim = next(row for row in load("outputs/handoff/kaggle-claims.json")["claims"] if row["job"] == parent)
    assert claim["session"] in {"V22A", "V23A"} and claim["status"] in {"done", "failed"}
    frozen = load(bus / "B2A.json")["asr_final"]
    asr = resolve({"asr_final": frozen})
    asr_tag = frozen["sha256"][:8]
    checkpoint_key = checkpoint + ("-" + soup_parent["checkpoint"] if soup_parent else "")
    key = f"{args.arm}-{checkpoint_key}-{args.phase}-{asr_tag}"
    manifest_path = bus / "v23A-A3-public-inputs.json"
    manifest = load(manifest_path) if manifest_path.exists() else {"authorization": "USER-APPROVED v23-A A3 and AS.2", "arms": {}}
    existing = manifest["arms"].get(key)
    for prior_key, prior in manifest["arms"].items():
        if prior_key != key and prior["arm"] == args.arm and prior.get("soup_parent") == soup_parent and prior["source_job"] == parent and prior["checkpoint"] == checkpoint and prior["asr_selected_record"]["sha256"] == frozen["sha256"]:
            print(json.dumps({"arm": args.arm, "phase": args.phase, "status": "REUSE_EXISTING_IDENTICAL_MEASUREMENT", "manifest_key": prior_key, "gpu_jobs_launched": 0}))
            return
    pool = schedule["eval_pool"]
    assert len(pool) in {2, 4} and len(pool) == len(set(pool))
    accounts = pool[2 * args.pair:2 * args.pair + 2]
    assert len(accounts) == len(set(accounts)) == 2 and "acc13" not in accounts
    if existing:
        for shard in existing["shards"]:
            assert accounts[shard["index"]] == shard["account"], "Preserve the frozen pair"
    stage = Path("work/v23a/a3-public") / key
    stage.mkdir(parents=True, exist_ok=True)
    code_root = stage / "inference-source"
    source_receipt = stage / "inference-source-pins.json"
    if source_receipt.exists():
        for name, pin in load(source_receipt).items():
            assert sha(code_root / name) == pin
    else:
        assert not code_root.exists()
        pins = {}
        source_root = Path(entry.get("frozen_inference_source", "."))
        source_pins = load(source_root.parent / "inference-source-pins.json") if entry.get("frozen_inference_source") else None
        for directory in ("scripts", "src"):
            for source in (source_root / directory).rglob("*.py"):
                relative = source.relative_to(source_root)
                if source_pins is not None:
                    assert sha(source) == source_pins[relative.as_posix()]
                target = code_root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
                pins[relative.as_posix()] = sha(target)
        if source_pins is not None:
            assert pins == source_pins
        atomic_json(source_receipt, pins)
    folder = collected / "fit/checkpoints" / checkpoint
    spec = checkpoint_spec(model_plan["config"], folder)
    spec.update(adapter_directory=f"checkpoints/{checkpoint}/adapter", checkpoint_record=f"checkpoints/{checkpoint}/training.json", asr_sha256=asr["pins"])
    if soup_parent:
        from v23_soup import second_spec

        second_plan_path = Path(soup_parent["training_manifest"])
        assert sha(second_plan_path) == soup_parent["plan_sha256"]
        second_plan = load(second_plan_path)
        assert second_plan["config"]["job"] == soup_parent["job"]
        assert second_plan["packages"] == model_plan["packages"]
        second_claim = next(row for row in load("outputs/handoff/kaggle-claims.json")["claims"] if row["job"] == soup_parent["job"])
        assert second_claim["session"] in {"V22A", "V23A"} and second_claim["status"] in {"done", "failed"}
        second_checkpoint = soup_parent["checkpoint"]
        second = checkpoint_spec(second_plan["config"], second_collected / "fit/checkpoints" / second_checkpoint)
        second.update(adapter_directory=f"checkpoints/{second_checkpoint}/adapter", checkpoint_record=f"checkpoints/{second_checkpoint}/training.json", asr_sha256=asr["pins"])
        spec["soup"] = {"method": "uniform-merged-weights", "coefficients": [0.5, 0.5], "second": second}
        second_spec(spec)
    spec_path = stage / "spec.json"
    if spec_path.exists():
        assert load(spec_path) == spec
    else:
        atomic_json(spec_path, spec)
    metadata = stage / "asr"
    metadata.mkdir(exist_ok=True)
    for name, content in asr["metadata"].items():
        target = metadata / name
        if target.exists():
            assert target.read_bytes() == content
        else:
            target.write_bytes(content)
        assert sha(target) == asr["pins"][name]
    shards = []
    claims = load("outputs/handoff/kaggle-claims.json")["claims"]
    for index, account in enumerate(accounts):
        if index != args.shard:
            continue
        job = f"v23a-{key.lower()}-p{index}-01"
        if len(job + "-input") > 50:
            short_key = key.lower()[:20] + "-" + hashlib.sha256(key.encode()).hexdigest()[:10]
            job = f"v23a-{short_key}-p{index}-01"
        assert len(job + "-input") <= 50
        out = Path("kaggle/jobs") / job
        if any(row["job"] == job for row in claims):
            assert existing is not None
            shards.append(next(row for row in existing["shards"] if row["job"] == job))
            continue
        if out.exists():
            prepared = load(out / "plan.local.json")
            assert json.loads(base64.b64decode(prepared["files"]["spec.json"])) == spec
            pre = load(out / "preflight.json")
            assert pre["plan_sha256"] == sha(out / "plan.local.json")
            assert pre["notebook_sha256"] == sha(out / "kernel/notebook.ipynb")
        else:
            pre = prepare_job(args.root, plan_path, spec_path, code_root, metadata, out, index, asr["name"], asr["kind"], 14400)
        validate_plan(load(out / "plan.local.json"))
        atomic_json(out / "cpu-preflight.json", {**pre, "passed": True, "source_job": parent, "checkpoint": checkpoint, "watchdog_seconds": 50, "actual_public_inputs": 317, "no_training": True})
        shards.append({"job": job, "account": account, "index": index, "attempt": 1, "cap_hours": pre["hard_wall_seconds"] / 3600, "checkpoint": checkpoint, "source_job": parent, "spec_sha256": sha(spec_path), "asr": asr["name"], "asr_source": asr["source"], "status": "CPU_PREPARED", **({"soup_parent": soup_parent} if soup_parent else {})})
    record = {"arm": args.arm, "phase": args.phase, "checkpoint": checkpoint, "source_job": parent, "selection": selected, "spec": str(spec_path), "asr": asr["name"], "asr_kind": asr["kind"], "asr_source": asr["source"], "asr_selected_record": frozen, "watchdog": 50, "shards": shards, "prepared_at": datetime.now().astimezone().isoformat(), "empty_reference": 65}
    if soup_parent:
        record["soup_parent"] = soup_parent
    with locked(manifest_path):
        current = load(manifest_path) if manifest_path.exists() else manifest
        if key in current["arms"]:
            old = current["arms"][key]
            assert old["checkpoint"] == checkpoint and old["asr_source"] == asr["source"]
            merged_shards = {row["index"]: row for row in old["shards"]}
            merged_shards.update({row["index"]: row for row in shards})
            record = {**old, "shards": [merged_shards[i] for i in sorted(merged_shards)]}
        current["arms"][key] = record
        atomic_json(manifest_path, current)
    print(json.dumps({"arm": args.arm, "manifest_key": key, "checkpoint": checkpoint, "jobs": [row["job"] for row in shards], "gpu_jobs_launched": 0}))


if __name__ == "__main__":
    main()
