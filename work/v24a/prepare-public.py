"""Prepare exact-final v24 public shards; this command never launches a GPU."""

import argparse
import base64
import copy
import shutil
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = [".worktrees/train/scripts", ".worktrees/train/src", "work/v22"]
from autopilot_state import locked
from friday_public_asr import resolve
from lifemate.run_io import atomic_json
from v208_public_worker import validate_plan
from v208_prepare_public import seal
from v22_training import sha
from v23_soup import second_spec
from v24_public_final import final_spec


def load(path):
    return json.loads(Path(path).read_text())


def prepare_job(root, model_plan, spec, repo, asr_metadata, output, index,
                asr_name, asr_kind, cap):
    # Each staged data root requires an independent kit module/runtime process.
    options = {'root': root, 'model-plan': model_plan, 'spec': spec,
               'repo': repo, 'asr-metadata': asr_metadata, 'output': output,
               'index': index, 'asr-name': asr_name, 'asr-kind': asr_kind,
               'hard-wall-seconds': cap}
    command = [sys.executable, '.worktrees/train/scripts/v22_public.py', 'prepare']
    for name, value in options.items():
        command.extend(['--' + name, str(value)])
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return json.loads(result.stdout.strip().splitlines()[-1])


def prepare(args):
    bus = Path("outputs/handoff/v22")
    schedule = load(bus / "v24A-public-plan.json")
    soup_entry = schedule.get("soups", {}).get(args.arm)
    is_soup = soup_entry is not None or args.arm == "soup-F4-F4s"
    entries = ((soup_entry or schedule["soup"])["parent_jobs"] if is_soup else
               [next(row for row in schedule["jobs"] if row["arm"] == args.arm)])
    if not all((Path("outputs/kaggle") / e["job"] / "collected/collection.json").exists()
               for e in entries):
        return {"arm": args.arm, "status": "WAITING_FOR_FINAL_COLLECTION", "gpu_jobs_launched": 0}
    frozen = load(bus / "B2A.json")["asr_final"]
    asr = resolve({"asr_final": frozen})
    claims = load("outputs/handoff/kaggle-claims.json")["claims"]
    selected, specs, plans = [], [], []
    for entry in entries:
        plan_path = Path(entry["training_manifest"])
        assert sha(plan_path) == entry["plan_sha256"]
        plan = load(plan_path)
        assert plan["job"] == plan["config"]["job"] == entry["job"]
        claim = next(c for c in claims if c["job"] == entry["job"])
        assert claim["session"] in {"V22A", "V23A", "V24A"}
        assert claim["status"] in {"done", "failed"}
        selection, spec = final_spec(plan, Path("outputs/kaggle") / entry["job"] / "collected", asr["pins"])
        selected.append({**entry, **selection})
        specs.append(spec)
        plans.append(plan)
    spec = specs[0]
    if is_soup:
        assert plans[0]["packages"] == plans[1]["packages"]
        spec["soup"] = {"method": "uniform-merged-weights", "coefficients": [0.5, 0.5], "second": specs[1]}
        second_spec(spec)
    checkpoint_key = "-".join(s["checkpoint"] for s in selected)
    key = f"{args.arm}-{checkpoint_key}-final-{frozen['sha256'][:8]}"
    manifest_path = bus / "v24A-public-inputs.json"
    manifest = load(manifest_path) if manifest_path.exists() else {"session": "A", "authority": "v24-A V1", "arms": {}}
    existing = manifest["arms"].get(key)
    accounts = schedule["eval_pairs"][args.pair]
    selected_account = args.account or accounts[0]
    assert selected_account in schedule["eval_pool"]
    assert len(accounts) == len(set(accounts)) == 2 and "acc13" not in accounts
    if existing:
        assert existing["selection"] == selected[0]
        for shard in existing["shards"]:
            assert (selected_account if existing.get("paired_session") else accounts[shard["index"]]) == shard["account"]
    if existing and existing.get("paired_session"):
        return {"arm": args.arm, "manifest_key": key, "checkpoint": selected[0]["checkpoint"],
                "jobs": sorted({s["job"] for s in existing["shards"]}), "gpu_jobs_launched": 0}
    stage = Path("work/v24a/public") / key
    source_root = Path(entries[0]["frozen_inference_source"])
    source_pins = load(source_root.parent / "inference-source-pins.json")
    source_receipt = load(source_root.parent / "source-receipt.json")
    orchestration = "scripts/v208_public_worker.py"
    original_worker_pin = source_pins[orchestration]
    source_pins[orchestration] = sha(Path(".worktrees/train") / orchestration)
    assert source_receipt["validated_memory_repair_commit"].startswith("4166941f")
    code_root = stage / "inference-source"
    for name, pin in source_pins.items():
        source = (Path(".worktrees/train") if name == orchestration else source_root) / name
        assert sha(source) == pin
        target = code_root / name
        if target.exists():
            assert sha(target) == pin
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
    pin_path = stage / "inference-source-pins.json"
    if not pin_path.exists():
        atomic_json(pin_path, source_pins)
    else:
        assert load(pin_path) == source_pins
    spec_path = stage / "spec.json"
    if spec_path.exists():
        assert load(spec_path) == spec
    else:
        atomic_json(spec_path, spec)
    metadata = stage / "asr"
    metadata.mkdir(exist_ok=True)
    for name, content in asr["metadata"].items():
        path = metadata / name
        if path.exists():
            assert path.read_bytes() == content
        else:
            path.write_bytes(content)
        assert sha(path) == asr["pins"][name]
    shards = []
    for index, account in enumerate(accounts):
        if args.shard is not None and args.shard != index:
            continue
        tag = hashlib.sha256(key.encode()).hexdigest()[:10]
        job = f"v24a-{args.arm.lower()}-{tag}-p{index}-01"
        assert len(job + "-input") <= 50
        if any(c["job"] == job for c in claims):
            assert existing is not None
            shards.append(next(s for s in existing["shards"] if s["job"] == job))
            continue
        out = Path("kaggle/jobs") / job
        if out.exists():
            prepared = load(out / "plan.local.json")
            assert json.loads(base64.b64decode(prepared["files"]["spec.json"])) == spec
            pre = load(out / "preflight.json")
            assert pre["plan_sha256"] == sha(out / "plan.local.json")
            assert pre["notebook_sha256"] == sha(out / "kernel/notebook.ipynb")
        else:
            pre = prepare_job(args.root, Path(entries[0]["training_manifest"]), spec_path,
                              code_root, metadata, out, index, asr["name"], asr["kind"], 14400)
        validate_plan(load(out / "plan.local.json"))
        atomic_json(out / "cpu-preflight.json", {**pre, "passed": True,
                    "selection": selected, "watchdog_seconds": 50,
                    "memory_fix_commit": source_receipt["validated_memory_repair_commit"],
                    "actual_public_inputs": 317, "no_training": True})
        shards.append({"job": job, "account": account, "index": index, "attempt": 1,
                       "cap_hours": pre["hard_wall_seconds"] / 3600,
                       "checkpoint": selected[0]["checkpoint"], "source_job": entries[0]["job"],
                       "spec_sha256": sha(spec_path), "asr": asr["name"],
                       "asr_source": asr["source"], "status": "CPU_PREPARED",
                       **({"soup_parent": selected[1]} if is_soup else {})})
    assert args.shard is None, "v25 public runs always pair both T4 shards"
    assert [s["index"] for s in shards] == [0, 1]
    tag = hashlib.sha256(key.encode()).hexdigest()[:10]
    paired_job = f"v25a-{args.arm.lower()}-{tag}-both-01"
    paired_dir = Path("kaggle/jobs") / paired_job
    originals = [Path("kaggle/jobs") / s["job"] for s in shards]
    pair_plan = copy.deepcopy(load(originals[0] / "plan.local.json"))
    pair_plan["job"] = paired_job
    pair_plan["paired_shard"] = load(originals[1] / "plan.local.json")
    validate_plan(pair_plan)
    if paired_dir.exists():
        assert load(paired_dir / "plan.local.json") == pair_plan
        pair_pre = load(paired_dir / "preflight.json")
        assert pair_pre["plan_sha256"] == sha(paired_dir / "plan.local.json")
    else:
        (paired_dir / "input").mkdir(parents=True)
        for i, original in enumerate(originals):
            name = "p1-public-input.tar.gz" if i else "public-input.tar.gz"
            shutil.copy2(original / "input/public-input.tar.gz", paired_dir / "input" / name)
        pair_pre = seal(pair_plan, (code_root / orchestration).read_bytes(), paired_dir)
    assert pair_pre["samples"] == 634 and pair_pre["gpu_shards"] == 2
    atomic_json(paired_dir / "cpu-preflight.json", {
        **pair_pre, "passed": True, "selection": selected,
        "watchdog_seconds": 50, "memory_fix_commit": source_receipt["validated_memory_repair_commit"],
        "actual_public_inputs": 634, "no_training": True,
        "original_worker_sha256": original_worker_pin,
        "orchestration_worker_sha256": source_pins[orchestration],
    })
    shards = [{**s, "prepared_job": s["job"], "job": paired_job, "account": selected_account,
               "collection_subdir": f"p{s['index']}"} for s in shards]
    record = {"arm": args.arm, "phase": "final", "checkpoint": selected[0]["checkpoint"],
              "source_job": entries[0]["job"], "selection": selected[0], "spec": str(spec_path),
              "asr": asr["name"], "asr_kind": asr["kind"], "asr_source": asr["source"],
              "asr_selected_record": frozen, "watchdog": 50, "shards": shards,
              "paired_session": True, "orchestration_worker_sha256": source_pins[orchestration],
              "prepared_at": datetime.now().astimezone().isoformat(),
              "empty_reference": 53, "ask_reference": 60,
              "memory_fix_commit": source_receipt["validated_memory_repair_commit"]}
    if is_soup:
        record["soup_parent"] = selected[1]
    with locked(manifest_path):
        current = load(manifest_path) if manifest_path.exists() else manifest
        if key in current["arms"]:
            old = current["arms"][key]
            assert old["selection"] == record["selection"] and old["asr_source"] == asr["source"]
            merged = {s["index"]: s for s in old["shards"]}
            merged.update({s["index"]: s for s in shards})
            record = {**old, "shards": [merged[i] for i in sorted(merged)]}
        current["arms"][key] = record
        atomic_json(manifest_path, current)
    return {"arm": args.arm, "manifest_key": key, "checkpoint": selected[0]["checkpoint"],
            "jobs": sorted({s["job"] for s in shards}), "gpu_jobs_launched": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", help="Arm or soup registered in v24A-public-plan.json")
    parser.add_argument("--root", type=Path, default=Path.home() / "Downloads/train+public_test")
    parser.add_argument("--pair", type=int, choices=range(3), default=0)
    parser.add_argument("--account", help="Owned eval account; default first account of the selected pair")
    parser.add_argument("--shard", type=int, choices=[0, 1])
    print(json.dumps(prepare(parser.parse_args())))


if __name__ == "__main__":
    main()
