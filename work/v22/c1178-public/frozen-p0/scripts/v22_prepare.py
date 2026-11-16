"""Prepare any JSON-defined v22 arm and the dual-GPU exact-resume smoke."""

from __future__ import annotations

import argparse
import base64
import copy
import json
from pathlib import Path

from v22_data import decode_plan, validate_sources
from v22_jobs import digest, seal
from v22_training import epoch_rows, load_arm, planned_updates
from v208_public_worker import ASR_METADATA_NAMES


def evaluation_assets(baseline):
    return {
        name: base64.b64decode(value)
        for name, value in baseline["files"].items()
        if name.startswith(("g1-evaluation/", "asr/"))
    }


def selected_asr(assets, spec, record_path, metadata_path):
    """Use B's pinned model record without copying any ASR weights to the Mac."""
    record = json.loads(Path(record_path).read_text())
    pins = record["files_sha256"]
    if (
        not record.get("name")
        or record.get("kind") not in {"qwen", "whisper"}
        or "config.json" not in pins
        or not any(name.endswith(".safetensors") for name in pins)
        or any(Path(name).name != name for name in pins)
    ):
        raise ValueError("Selected ASR needs its name, runtime kind and model pins")
    metadata = {}
    for name, expected in pins.items():
        if name in ASR_METADATA_NAMES:
            content = (Path(metadata_path) / name).read_bytes()
            if digest(content) != expected:
                raise ValueError("Selected ASR metadata differs from B's model record")
            metadata["asr/" + name] = content
    result = {
        name: value for name, value in assets.items() if not name.startswith("asr/")
    }
    result.update(metadata)
    spec = copy.deepcopy(spec)
    spec["asr_sha256"] = pins
    return (
        result,
        spec,
        {
            "asr_name": record["name"],
            "asr_kind": record["kind"],
            "asr_source_record_sha256": digest(Path(record_path).read_bytes()),
        },
    )


def prepare(
    repo,
    root,
    output,
    arm_name,
    *,
    smoke=False,
    init_spec_path=None,
    shared_inputs=None,
    asr_record=None,
    asr_metadata=None,
):
    repo, root, output = map(Path, (repo, root, output))
    code = Path(__file__).resolve().parents[1]
    arm = load_arm(code / "configs/v22-arms.json", arm_name)
    datasets = json.loads((repo / "outputs/handoff/v22/datasets.json").read_text())
    baseline = json.loads(
        (repo / "kaggle/jobs/v22a-c2-baseline-01/plan.local.json").read_text()
    )
    eval_spec = json.loads(base64.b64decode(baseline["files"]["spec.json"]))
    old_plan = repo / "kaggle/jobs/v21-c2-seg01-r02/plan.local.json"
    _, old_config = decode_plan(old_plan)
    if init_spec_path:
        init_spec = json.loads(Path(init_spec_path).read_text())
    elif arm["init"] == "C2-best":
        init_spec = eval_spec
    elif arm["init"] == "I13":
        init_spec = old_config["warm_start_spec"]
    else:
        raise ValueError("Provide the retained checkpoint spec for this initializer")
    old = json.loads(old_plan.read_text())
    probe = json.loads(base64.b64decode(old["files"]["bundle/evaluation/config.json"]))
    manifest = json.loads(
        base64.b64decode(baseline["files"]["g1-evaluation/manifest.json"])
    )
    h20_ids = probe["panels"]["h20"]
    assert set(h20_ids) <= set(manifest["panels"]["H150"])
    files = evaluation_assets(baseline)
    asr = {"asr_name": "ASR2", "asr_kind": "qwen"}
    if (asr_record is None) != (asr_metadata is None):
        raise ValueError("Provide both the selected ASR record and its metadata")
    if asr_record is not None:
        files, eval_spec, asr = selected_asr(files, eval_spec, asr_record, asr_metadata)
    # Code snapshots contain no credentials, local state, weights or outputs.
    for pattern in ("scripts/*.py", "src/lifemate/**/*.py"):
        for path in code.glob(pattern):
            files[str(path.relative_to(code))] = path.read_bytes()
    pools, pins = {}, {}
    for name in arm["datasets"]:
        info = datasets["pools"][name]
        payload = (repo / info["training"]).read_bytes()
        if digest(payload) != info["training_sha256"]:
            raise ValueError("Prepared dataset changed")
        rows = [json.loads(line) for line in payload.splitlines()]
        validate_sources(rows, [], final_all_data=True)
        pools[name] = rows
        files["pools/" + name + ".jsonl"] = payload
        pins[name] = digest(payload)
    # The smoke uses the same sampler and recipe as a real dev arm. Its first
    # 48 sources and next 24 sources belong to one unchanged epoch permutation.
    epoch = epoch_rows(arm, pools, 0, set(datasets["excluded_ancestry"]))
    config = {
        "job": output.name,
        "arm_name": arm_name,
        "arm": arm,
        "pools": {name: "pools/" + name + ".jsonl" for name in pools},
        "pool_pins": pins,
        "excluded_ancestry": datasets["excluded_ancestry"],
        "planned_updates": planned_updates(
            arm, pools, set(datasets["excluded_ancestry"])
        ),
        "evaluation_spec": eval_spec,
        "h20_ids": h20_ids,
        **asr,
        "batch_all_sample_clips": True,
        "watchdog_seconds": 50,
    }
    if smoke:
        config["evaluation_limits"] = {"A152": 12, "H150": 12}
        config["smoke_expected_sources"] = [
            r["dataset"] + ":" + r["id"] for r in epoch[:72]
        ]
    raw = {
        r["id"]: r
        for r in (
            json.loads(line)
            for line in (root / "train/train.jsonl").read_text().splitlines()
        )
    }
    ids = set(manifest["panels"]["H150"]) | set(manifest["panels"]["A152"])
    files["scoring/gold.jsonl"] = "".join(
        json.dumps(
            {
                "id": sid,
                "label": raw[sid]["label"],
                "history": bool(raw[sid].get("history")),
            },
            ensure_ascii=False,
        )
        + "\n"
        for sid in sorted(ids)
    ).encode()
    plan = {
        key: copy.deepcopy(baseline[key])
        for key in ("model", "packages", "template_sha256")
    }
    plan.update(
        job=output.name,
        authorization="USER-APPROVED v22-A",
        training=True,
        hard_wall_seconds=2700 if smoke else 39600,
        smoke=smoke,
        config=config,
        init_spec=init_spec,
        evaluation_labels_private_scoring_only=True,
        files={name: base64.b64encode(value).decode() for name, value in files.items()},
        pins={name: digest(value) for name, value in files.items()},
    )
    if shared_inputs:
        from v22_assets import externalize

        plan = externalize(plan, shared_inputs)
    report = seal(plan, (code / "scripts/v22_worker.py").read_bytes(), output)
    audit = {
        **report,
        "passed": True,
        "training_rows_per_epoch": len(epoch),
        "training_sources_sha256": digest(
            json.dumps([(r["dataset"], r["id"]) for r in epoch]).encode()
        ),
        "training_pool_pins": pins,
        "heldout_ancestry_excluded": not arm["final_all_data"],
        "evaluation_labels_private_scoring_only": True,
        "training_reads_only_pools": True,
        "public_or_private_test_rows": 0,
        "smoke": smoke,
    }
    (output / "cpu-preflight.json").write_text(json.dumps(audit, indent=2) + "\n")
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--init-spec", type=Path)
    parser.add_argument("--shared-inputs", type=Path)
    parser.add_argument("--asr-record", type=Path)
    parser.add_argument("--asr-metadata", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.repo,
                args.root,
                args.output,
                args.arm,
                smoke=args.smoke,
                init_spec_path=args.init_spec,
                shared_inputs=args.shared_inputs,
                asr_record=args.asr_record,
                asr_metadata=args.asr_metadata,
            )
        )
    )


if __name__ == "__main__":
    main()
