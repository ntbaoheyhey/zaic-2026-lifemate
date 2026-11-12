"""Conditional public-selected G3-lite contracts; dev probes are diagnostic."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import datetime

from v21_training import AUTHORIZATION, PROBE_RULE

START = "2026-11-13T08:00:00+07:00"
DECISION_DEADLINE = "2026-11-13T12:00:00+07:00"
KINDS = {"gold": 1545, "program": 5225, "wording": 37, "teacher": 134}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def public_support(support, spec):
    """Bind the user-reported public measurement to its validated submission."""
    score, baseline = support.get("public_score"), support.get("baseline_public")
    if (
        support.get("reported_by_user") is not True
        or support.get("validated_samples") != 634
        or support.get("s2_disaster_pass") is not True
        or support.get("spec_digest") != digest(spec)
        or len(support.get("submission_sha256", "")) != 64
        or not all(
            type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100
            for value in (score, baseline)
        )
        or score < baseline + 0.6
        or datetime.fromisoformat(support["reported_at"])
        > datetime.fromisoformat(DECISION_DEADLINE)
    ):
        raise ValueError("G3-lite requires a qualifying reported public measurement")


def validate_start(plan, config, *, now=None):
    if (
        plan.get("phase") != "G3"
        or plan.get("authorization") != AUTHORIZATION
        or config.get("fit_arm") != "G3-lite"
        or config.get("authorization") != AUTHORIZATION
    ):
        raise ValueError("Wrong v21 G3-lite launch contract")
    public_support(config["public_support"], config["warm_start_spec"])
    now = now or datetime.now().astimezone()
    if "continuation" not in plan and now < datetime.fromisoformat(START):
        raise ValueError("G3-lite starts on 13 November at 08:00 VN")


def recipe(config, rows):
    spec = config["warm_start_spec"]
    public_support(config["public_support"], spec)
    parent = config["parent_recipe"]
    expected = {
        "authorization": AUTHORIZATION,
        "variant": "G3",
        "fit_arm": "G3-lite",
        "epochs": 1,
        "rank": 64,
        "supervision": "all",
        "parallelism": "single",
        "compact_json": False,
        "lora_input_autocast": True,
        "grad_clip": 1.0,
        "warmup_ratio": 0.05,
        "collapse_guard": PROBE_RULE,
        "attempt_cap_seconds": 21600,
        "excluded_ancestry": [],
        "selection_metric": "public",
    }
    if (
        any(config.get(k) != v for k, v in expected.items())
        or config.get("learning_rate") != parent["learning_rate"] / 2
        or config.get("gradient_accumulation") != parent["gradient_accumulation"]
        or config.get("model") != parent["model"]
        or config.get("controller") != parent["controller"]
        or spec.get("job") != parent["job"]
        or spec.get("controller") != config["controller"]
        or config["model"].get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
        or config["controller"].get("timeout") != 30
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or spec.get("alpha") not in (0.35, 0.5, 0.7, 1.0)
        or not 0 < config.get("hard_wall_seconds", 0) <= 21600
        or parent["learning_rate"] <= 0
        or type(parent["gradient_accumulation"]) is not int
        or parent["gradient_accumulation"] <= 0
    ):
        raise ValueError("G3-lite must retain the winning recipe at half LR for <=6h")
    ids = [r["id"] for r in rows]
    gold = {r["id"] for r in rows if r.get("kind") == "gold"}
    manifest = config["g3_manifest"]
    if (
        len(ids) != 6941
        or len(set(ids)) != len(ids)
        or ids != config["source_ids"]
        or dict(Counter(r.get("kind") for r in rows)) != KINDS
        or any(
            str(r.get(key, "")).startswith(("public_", "private_"))
            for r in rows
            for key in ("id", "parent_id")
        )
        or not all(sid.startswith("train_") for sid in gold)
        or manifest.get("sources") != 6941
        or manifest.get("kinds") != KINDS
        or manifest.get("messages_sha256") != config["messages_sha256"]
        or manifest.get("g1_eligible") is not False
        or manifest.get("contains_train_split_dev_ancestors") is not True
        or len(set(config["probe_ids"])) != 20
        or not set(config["probe_ids"]) <= gold
    ):
        raise ValueError(
            "G3-lite requires accepted G2 plus all train gold, no test data"
        )
    return {
        "epochs": 1,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "schedule_total_updates": math.ceil(
            len(rows) / config["gradient_accumulation"]
        ),
    }


def scale_initial_delta(model, alpha):
    """Bake WiSE into B once, so normal LoRA save/resume preserves the blend."""
    import torch
    from peft.tuners.lora.layer import LoraLayer

    if alpha not in (0.35, 0.5, 0.7, 1.0):
        raise ValueError("Unsupported measured WiSE initialization")
    layers = [layer for layer in model.modules() if isinstance(layer, LoraLayer)]
    if not layers or any(
        set(layer.lora_A) != {"default"}
        or set(layer.lora_B) != {"default"}
        or layer.lora_embedding_A
        or any(layer.use_dora.values())
        for layer in layers
    ):
        raise ValueError("Require the complete standard linear LoRA adapter")
    with torch.no_grad():
        for layer in layers:
            layer.lora_B["default"].weight.mul_(alpha)
    return len(layers)


def require_final(reference, spec):
    """A partial time-capped fit can reach public; H20 is never an audio gate."""
    support = reference["g3_lite_support"]
    config, checkpoint = support["config"], support["checkpoint"]
    recipe(config, support["source_rows"])
    selection = support["selection"]
    selected = [selection["best_probe"]["job"]]
    second = selection.get("second_probe")
    if second and selection["best_probe"]["score"] - second["score"] <= 3:
        selected.append(second["job"])
    if (
        reference.get("final_training") != "G3-lite"
        or reference.get("training") is not False
        or reference.get("promotion") is not False
        or reference.get("s2_disaster_pending") is not True
        or reference.get("quality")
        != {
            "status": "V21_G3_LITE_PUBLIC_CANDIDATE",
            "public_candidate": True,
            "heldout_reused_for_final_training": True,
            "selection_metric": "public",
        }
        or spec.get("job") != config["job"]
        or spec["job"] not in selected
        or spec.get("alpha") != 1.0
        or spec.get("adapter_sha256") != checkpoint["adapter_sha256"]
        or spec.get("checkpoint_record_sha256") != support["checkpoint_record_sha256"]
        or spec.get("training_provenance_sha256") != support["provenance_sha256"]
        or spec.get("controller") != config["controller"]
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or reference.get("fit_receipt") != digest(spec)
        or any(
            spec.get(key) != config["warm_start_spec"][key]
            for key in ("base_sha256", "asr_sha256", "asr_manifest_sha256")
        )
    ):
        raise ValueError("G3-lite public must use the exact probe-selected final fit")


def prepare_public_reference(parent_plan, collected, selection, repo, output):
    """Prepare a final public reference without reusing dev accuracy as selection."""
    import base64
    import copy
    from pathlib import Path

    from v20_g1_evaluate import sha, verify_files
    from v2010_stable import fingerprint

    from lifemate.run_io import atomic_json

    parent_plan, collected, selection, repo, output = map(
        Path, (parent_plan, collected, selection, repo, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a G3-lite public preparation")
    load = lambda path: json.loads(path.read_text())
    plan = load(parent_plan)
    files = {name: base64.b64decode(data) for name, data in plan["files"].items()}
    if {name: hashlib.sha256(data).hexdigest() for name, data in files.items()} != plan[
        "pins"
    ]:
        raise ValueError("G3-lite plan files changed")
    config = json.loads(files["bundle/config.json"])
    rows = [json.loads(line) for line in files["bundle/messages.jsonl"].splitlines()]
    recipe(config, rows)
    provenance = load(collected / "input-provenance.json")
    training = load(collected / "fit/training.json")
    receipt = load(collected / "fit/resume-receipt.json")
    report = load(selection / "report.json")
    collection = load(collected / "collection.json")
    saved = {
        k: v
        for k, v in training["source_config"].items()
        if k not in {"resume_directory", "warm_start_directory"}
    }
    if (
        plan.get("phase") != "G3"
        or plan.get("authorization") != AUTHORIZATION
        or saved != config
        or provenance["job"] != plan["job"]
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != plan["pins"]
        or report["quality_sha256"] != sha(selection / "h20.json")
        or report.get("arm") != "G3-lite"
        or report.get("probe_scope") != "training_diagnostic"
        or training["guard"]["fingerprint"] != fingerprint(config)
        or receipt["fingerprint"] != fingerprint(config)
        or receipt["next_position"] != training["next_position"]
        or receipt["files_sha256"]["training.json"]
        != sha(collected / "fit/training.json")
        or collection["job"] != plan["job"]
        or any(
            sha(collected / name) != value
            for name, value in collection["files_sha256"].items()
        )
        or any(
            receipt["files_sha256"].get("adapter/" + name) != value
            for name, value in training["adapter_sha256"].items()
        )
    ):
        raise ValueError("G3-lite selection or retained checkpoint provenance changed")
    spec = copy.deepcopy(config["warm_start_spec"])
    for key in (
        "evaluation_manifest_sha256",
        "diagnostic",
        "gold_reuse",
        "epoch_guard_reuse",
    ):
        spec.pop(key, None)
    spec.update(
        job=plan["job"],
        adapter_directory="fit/adapter",
        checkpoint_record="fit/training.json",
        alpha=1.0,
        checkpoint_record_sha256=sha(collected / "fit/training.json"),
        adapter_sha256=training["adapter_sha256"],
        training_provenance_sha256=sha(collected / "input-provenance.json"),
        base_sha256=provenance["base_pins"],
        checkpoint_complete=training["complete"],
        skipped_steps=training["skipped_steps"],
    )
    source = {
        k: v for k, v in plan["pins"].items() if k.startswith(("scripts/", "src/"))
    }
    reference = {
        "final_training": "G3-lite",
        "training": False,
        "promotion": False,
        "s2_disaster_pending": True,
        "model": plan["model"],
        "packages": plan["packages"],
        "template_sha256": plan["template_sha256"],
        "source_sha256": source,
        "fit_receipt": digest(spec),
        "quality": {
            "status": "V21_G3_LITE_PUBLIC_CANDIDATE",
            "public_candidate": True,
            "heldout_reused_for_final_training": True,
            "selection_metric": "public",
        },
        "g3_lite_support": {
            "config": config,
            "source_rows": [
                {k: r[k] for k in ("id", "parent_id", "kind") if k in r} for r in rows
            ],
            "checkpoint": {"adapter_sha256": training["adapter_sha256"]},
            "checkpoint_record_sha256": spec["checkpoint_record_sha256"],
            "provenance_sha256": spec["training_provenance_sha256"],
            "selection": {k: report[k] for k in ("best_probe", "second_probe")},
        },
    }
    require_final(reference, spec)
    verify_files(repo, source)
    output.mkdir(parents=True)
    atomic_json(output / "spec.json", spec)
    reference["spec_sha256"] = sha(output / "spec.json")
    atomic_json(output / "reference.json", reference)
    return reference


def prepare(
    parent_plan, collected, public_spec, public_measurement, candidate, repo, output
):
    """Build once after public selection; no GPU operation or upload is performed."""
    import base64
    import copy
    from pathlib import Path

    from v20_g1_evaluate import sha
    from v208_prepare import seal

    parent_plan, collected, public_spec, public_measurement, candidate, repo, output = (
        map(
            Path,
            (
                parent_plan,
                collected,
                public_spec,
                public_measurement,
                candidate,
                repo,
                output,
            ),
        )
    )
    if output.exists():
        raise ValueError("Never overwrite G3-lite training preparation")
    load = lambda path: json.loads(path.read_text())
    parent, spec = load(parent_plan), load(public_spec)
    support = load(public_measurement)
    public_support(support, spec)
    files = {k: base64.b64decode(v) for k, v in parent["files"].items()}
    if {k: hashlib.sha256(v).hexdigest() for k, v in files.items()} != parent["pins"]:
        raise ValueError("Winning training plan changed")
    cfg = json.loads(files["bundle/config.json"])
    provenance = load(collected / "input-provenance.json")
    record_path = (collected / spec["checkpoint_record"]).resolve()
    if not record_path.is_relative_to(collected.resolve()):
        raise ValueError("Checkpoint path escapes its collection")
    checkpoint = load(record_path)
    if (
        spec["job"] != parent["job"]
        or spec["controller"] != cfg["controller"]
        or spec["adapter_sha256"] != checkpoint["adapter_sha256"]
        or spec["checkpoint_record_sha256"] != sha(record_path)
        or spec["training_provenance_sha256"]
        != sha(collected / "input-provenance.json")
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != parent["pins"]
        or provenance["base_pins"] != spec["base_sha256"]
    ):
        raise ValueError("Public-selected checkpoint differs from retained training")
    original = {
        k: copy.deepcopy(cfg[k])
        for k in (
            "job",
            "learning_rate",
            "gradient_accumulation",
            "model",
            "controller",
        )
    }
    manifest = load(candidate / "manifest.json")
    messages = (candidate / "messages.jsonl").read_bytes()
    if sha(candidate / "messages.jsonl") != manifest["messages_sha256"]:
        raise ValueError("Accepted G3-lite data changed")
    rows = [json.loads(line) for line in messages.splitlines()]
    parent_rows = [
        json.loads(line) for line in files["bundle/messages.jsonl"].splitlines()
    ]
    if not any(r.get("function_masked") for r in parent_rows):
        from v2010_prepare import unmask

        rows = [unmask(row) for row in rows]
        messages = b"".join(
            json.dumps(row, ensure_ascii=False).encode() + b"\n" for row in rows
        )
    manifest = dict(
        manifest,
        messages_sha256=hashlib.sha256(messages).hexdigest(),
        g3_frozen=True,
        launch_authorized=True,
    )
    evaluation = json.loads(files["bundle/evaluation/config.json"])
    probe_ids = evaluation["panels"]["h20"]
    # The noisy-text probe is descriptive during R1; P4 uses the fixed H20 alarm.
    evaluation["panels"] = {"h20": probe_ids}
    evaluation.pop("asr20_scope", None)
    cfg.update(
        job=output.name,
        authorization=AUTHORIZATION,
        initiative="V21",
        variant="G3",
        fit_arm="G3-lite",
        epochs=1,
        learning_rate=cfg["learning_rate"] / 2,
        collapse_guard=PROBE_RULE,
        attempt_cap_seconds=21600,
        hard_wall_seconds=5400,
        excluded_ancestry=[],
        source_ids=[r["id"] for r in rows],
        messages_sha256=manifest["messages_sha256"],
        g3_manifest=manifest,
        warm_start_spec=spec,
        public_support=support,
        parent_recipe=original,
        probe_ids=probe_ids,
        selection_metric="public",
    )
    for key in (
        "prefix_support",
        "epoch_one_gate",
        "g1_support",
        "g3_projection",
        "launch_cutoff",
        "resume_directory",
        "warm_start_directory",
    ):
        cfg.pop(key, None)
    recipe(cfg, rows)
    for name in list(files):
        if name.startswith(("scripts/", "src/")):
            files[name] = (repo / name).read_bytes()
        elif not name.startswith("bundle/evaluation/"):
            del files[name]
    for module in (
        "v21_training",
        "v21_g3_lite",
        "v21_probe_recovery",
        "v2010_runtime",
        "v2010_stable",
        "v208_g1_eval_worker",
        "v208_public",
    ):
        name = "scripts/" + module + ".py"
        files[name] = (repo / name).read_bytes()
    files["bundle/evaluation/config.json"] = json.dumps(evaluation).encode()
    files["bundle/config.json"] = json.dumps(cfg).encode()
    files["bundle/messages.jsonl"] = messages
    plan = {
        k: copy.deepcopy(parent[k]) for k in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G3",
        authorization=AUTHORIZATION,
        initiative="V21",
        training=True,
        hard_wall_seconds=5400,
        training_seconds=3800,
        stability_segment=True,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    )
    validate_start(plan, cfg)
    result = seal(
        plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output, embedded=False
    )
    result.update(
        worker_file="fit-worker.py",
        required_quota_hours=result["estimate_hours"],
        heldout_overlap=len(
            {sid for ids in cfg["heldout_panels"].values() for sid in ids}
        ),
        heldout_reused_for_final_training=True,
        clean_heldout_evaluation_available=False,
        public_acceptance_pending=True,
    )
    (output / "preflight.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
