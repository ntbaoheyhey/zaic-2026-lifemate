"""Seal matched I17 arms from accepted pairs and already-retained visible inputs."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
from pathlib import Path

from v208_prepare import seal
from v2010_preference import recipe
from v2010_stable import sha


def prepare(repo, code, arm, output):
    repo, code, output = map(Path, (repo, code, output))
    if output.exists():
        raise ValueError("Never overwrite a prepared or launched preference arm")
    load = lambda path: json.loads(Path(path).read_text())
    accepted = repo / "work/v2010-i17"
    verdict = load(accepted / "audit-verdict.json")
    raw = (accepted / "pairs.jsonl").read_bytes()
    if (
        verdict["status"] != "PASS_DATA_ELIGIBILITY"
        or hashlib.sha256(raw).hexdigest() != verdict["pairs_sha256"]
    ):
        raise ValueError("The exact accepted preference data is required")
    rows = [json.loads(l) for l in raw.splitlines()]
    parent = load(repo / "kaggle/jobs/v20-f1-b-01/plan.local.json")
    sources = [
        load(repo / ("kaggle/jobs/" + job + "/plan.local.json"))
        for job in (
            "v20-i12-rejection-b-01",
            "v20-f1-i10-eval-01",
            "v20-f1-a152-02",
        )
    ]
    decode = lambda plan, name: base64.b64decode(plan["files"][name])
    cfg = json.loads(decode(parent, "bundle/config.json"))
    spec = json.loads(decode(sources[2], "spec.json"))
    fit_gate = load(repo / "outputs/handoff/v20/f1-i10-eval-01-verdict/report.json")
    if (
        fit_gate["status"] != "PASS"
        or spec["adapter_directory"] != "epoch-006/fit/adapter"
    ):
        raise ValueError("Warm start must retain the passed F1 epoch-six checkpoint")
    cfg.update(
        job=output.name,
        initiative="I17",
        authorization="USER PRE-APPROVED v20.6",
        fit_arm=arm,
        epochs=1,
        learning_rate=2e-5,
        gradient_accumulation=4,
        warmup_ratio=0.05,
        grad_clip=1.0,
        rank=64,
        supervision="all",
        parallelism="single",
        compact_json=False,
        lora_input_autocast=True,
        hard_wall_seconds=7200,
        preference_beta=2.0,
        preference_margin=1.0,
        preference_weight=0.1 if arm == "I17-P" else 0.0,
        source_ids=[r["id"] for r in rows],
        messages_sha256=hashlib.sha256(raw).hexdigest(),
        data_verdict_sha256=sha(accepted / "audit-verdict.json"),
        warm_start_spec=spec,
    )
    cfg["excluded_ancestry"] = json.loads(decode(sources[0], "bundle/config.json"))[
        "excluded_ancestry"
    ]
    recipe(cfg, rows)
    files = {}
    for source in [parent, *sources]:
        for name in source["files"]:
            if name.startswith(("src/", "scripts/")):
                files[name] = (code / name).read_bytes()
    for module in (
        "v2010_preference",
        "v2010_preference_runtime",
        "v2010_stable",
        "v20_model_download",
    ):
        name = "scripts/" + module + ".py"
        files[name] = (code / name).read_bytes()
    ec = json.loads(decode(sources[1], "bundle/evaluation/config.json"))
    parents = sorted({r["parent_id"] for r in rows})
    ec["panels"] = {"train45": parents, "h50": ec["panels"]["h50"]}
    wanted = set(parents) | set(ec["panels"]["h50"])
    ec["initial_state_hashes"] = {}
    visible = {}
    for source in sources[:2]:
        source_ec = json.loads(decode(source, "bundle/evaluation/config.json"))
        ec["initial_state_hashes"].update(
            {k: v for k, v in source_ec["initial_state_hashes"].items() if k in wanted}
        )
        for name in source["files"]:
            if not name.startswith("bundle/evaluation/") or name.endswith(
                "/config.json"
            ):
                continue
            if (
                "/train_environment/" in name
                and name.split("/train_environment/")[1].split("/")[0] not in wanted
            ):
                continue
            data = decode(source, name)
            if name.endswith("/train/train.jsonl"):
                for row in map(json.loads, data.splitlines()):
                    if row["id"] in wanted:
                        if set(row) - {
                            "id",
                            "context",
                            "history",
                            "audio_text",
                            "audio",
                        }:
                            raise ValueError("Evaluation inputs contain hidden fields")
                        row.pop("audio", None)
                        visible[row["id"]] = row
                continue
            if name in files and files[name] != data:
                raise ValueError("Retained evaluation runtime or environment differs")
            files[name] = data
    if set(visible) != wanted or set(ec["initial_state_hashes"]) != wanted:
        raise ValueError("The complete train45/H50 visible panel is required")
    files["bundle/evaluation/data/train/train.jsonl"] = b"".join(
        json.dumps(visible[s]).encode() + b"\n" for s in sorted(wanted)
    )
    files["bundle/evaluation/config.json"] = json.dumps(ec).encode()
    files["bundle/config.json"] = json.dumps(cfg).encode()
    files["bundle/messages.jsonl"] = raw
    plan = {
        k: copy.deepcopy(parent[k]) for k in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G0",
        initiative="I17",
        parent_job=parent["job"],
        hard_wall_seconds=7200,
        training_seconds=3600,
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    )
    return seal(plan, (code / "scripts/v20_g0_worker.py").read_bytes(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "code", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--arm", choices=("I17-P", "I17-S"), required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.repo, args.code, args.arm, args.output)))


if __name__ == "__main__":
    main()
