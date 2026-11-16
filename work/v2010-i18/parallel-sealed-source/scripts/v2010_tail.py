"""A guarded fresh-optimizer tail fit from the immutable retained I13 adapter."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import random
from pathlib import Path

PARALLEL_LAUNCH = "DECIDED v20.5/v20.6: independent pilot after S3 CONTINUE"


def coverage(config):
    support = config["prefix_support"]
    full = support["full_source_ids"]
    seen = support["seen_source_ids"]
    remaining = config["source_ids"]
    order = list(full)
    random.Random(2026).shuffle(order)
    if (
        len(full) != len(set(full))
        or len(full) != 3267
        or len(seen) != 1546
        or seen != order[:1546]
        or len(remaining) != len(set(remaining))
        or remaining != order[1546:]
        or support.get("parent_job") != "v20-i13-lr-b-01"
        or support.get("parent_status") != "INCOMPLETE"
        or support.get("parent_g1_pass") is not False
    ):
        raise ValueError(
            "I18 requires the exact retained prefix and disjoint full tail"
        )
    spec = config["warm_start_spec"]
    if (
        spec.get("job") != support["parent_job"]
        or spec.get("checkpoint_complete") is not False
        or spec.get("checkpoint_record") != "fit/training.json"
        or spec.get("adapter_directory") != "fit/adapter"
        or spec.get("checkpoint_record_sha256") != support["training_sha256"]
        or spec.get("adapter_sha256") != support["adapter_sha256"]
        or not {"adapter_config.json", "adapter_model.safetensors"}
        <= set(spec["adapter_sha256"])
    ):
        raise ValueError("I18 must retain the exact incomplete I13 initialization")
    if set(full) & set(config["excluded_ancestry"]):
        raise ValueError("Held-out ancestry entered the parent or remaining tail")


def recipe(config, rows):
    from v2010_stable import AUTHORIZATION, GUARD

    expected = {
        "authorization": AUTHORIZATION,
        "initiative": "I18",
        "variant": "G1",
        "fit_arm": "I18",
        "epochs": 1,
        "rank": 64,
        "supervision": "all",
        "parallelism": "single",
        "compact_json": False,
        "lora_input_autocast": True,
        "learning_rate": 2.5e-5,
        "gradient_accumulation": 4,
        "grad_clip": 1.0,
        "warmup_ratio": 0.05,
        "collapse_guard": GUARD,
        "attempt_cap_seconds": 43200,
    }
    if any(config.get(k) != value for k, value in expected.items()):
        raise ValueError("The registered I18 recipe or fixed guard changed")
    coverage(config)
    ids = [row["id"] for row in rows]
    excluded = set(config["excluded_ancestry"])
    if ids != config["source_ids"] or any(
        row.get("parent_id") in excluded for row in rows
    ):
        raise ValueError("I18 source coverage or held-out ancestry changed")
    if (
        not 0 < config.get("hard_wall_seconds", 0) <= 14400
        or config["controller"].get("timeout") != 30
        or config["model"].get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
    ):
        raise ValueError("I18 must retain the base, watchdog and short segment cap")
    return {
        "epochs": 1,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "schedule_total_updates": math.ceil(len(rows) / 4),
    }


def validate_parent(config, training):
    coverage(config)
    support = config["prefix_support"]
    parent = training["source_config"]
    if (
        training["attempts"] != 1546
        or parent.get("initiative") != "I13"
        or parent["source_ids"][:1546] != support["seen_source_ids"]
        or parent["parent_source_ids"] != support["full_source_ids"]
        or parent["excluded_ancestry"] != config["excluded_ancestry"]
        or training["adapter_sha256"] != support["adapter_sha256"]
    ):
        raise ValueError("The mounted I13 source differs from the approved tail")


def require_launch_verdicts(s2, s3, *, policy=None):
    """Require measured first guards and the explicit scheduling decision."""
    if policy not in (None, PARALLEL_LAUNCH):
        raise ValueError("Unknown I18 launch scheduling policy")
    for report, arm in ((s2, "S2"), (s3, "S3")):
        if (
            report.get("arm") != arm
            or report.get("epoch") != 1
            or report.get("epoch_complete") is not False
        ):
            raise ValueError("I18 requires the measured first guards")
        if arm == "S3" and policy == PARALLEL_LAUNCH:
            probe = report.get("h20", {})
            if (
                report.get("guard_status") != "CONTINUE"
                or report.get("continuation_eligible") is not True
                or report.get("sources_seen", 0) < 800
                or report.get("loss_guard_stop") is not False
                or probe.get("complete") is not True
                or not math.isfinite(probe.get("score", float("nan")))
                or probe["score"] < 30
                or not 0 <= probe.get("timeouts", 21) <= 4
                or probe.get("execution_errors") != 0
            ):
                raise ValueError("Parallel I18 requires the actual passing S3 guard")
        elif (
            report.get("guard_status") not in {"STOP", "INCOMPLETE_STOP", "BUDGET_STOP"}
            or report.get("continuation_eligible") is not False
        ):
            raise ValueError(
                "I18 GPU launch waits for both noncontinuable first guards"
            )


def validate_start(plan, config):
    """Refuse conditional CPU plans before downloading or allocating a model."""
    if config.get("initiative") != "I18" or plan.get("initiative") != "I18":
        raise ValueError("Wrong retained-prefix initiative")
    approvals = plan.get("i18_launch_guards", {})
    if set(approvals) != {"S2", "S3"}:
        raise ValueError("I18 GPU launch waits for both noncontinuable first guards")
    require_launch_verdicts(
        approvals["S2"], approvals["S3"], policy=plan.get("i18_launch_policy")
    )
    if plan["hard_wall_seconds"] != config["hard_wall_seconds"]:
        raise ValueError("I18 segment budget differs from its sealed configuration")


def prepare(repo, output, *, source_repo=None):
    """Reuse the completed coverage receipt; create an unlaunchable CPU plan."""
    from v208_prepare import seal
    from v2010_stable import sha

    repo, output = Path(repo), Path(output)
    source_repo = Path(source_repo) if source_repo is not None else repo
    load = lambda path: json.loads(Path(path).read_text())
    proof = load(repo / "work/v2010-i18/coverage.json")
    parent_path = repo / "kaggle/jobs/v20-g1-b-02/plan.local.json"
    pilot_path = repo / "kaggle/jobs/v20-i13-lr-b-01/plan.local.json"
    collected = repo / "outputs/kaggle/v20-i13-lr-b-01/collected"
    remaining = repo / "work/v2010-i18/remaining-messages.jsonl"
    paths = {
        "full_plan_sha256": parent_path,
        "parent_plan_sha256": pilot_path,
        "parent_training_sha256": collected / "fit/training.json",
        "parent_steps_sha256": collected / "fit/steps.jsonl",
        "parent_verdict_sha256": repo
        / "outputs/handoff/v20/i13-lr-b-01-verdict/report.json",
        "remaining_messages_sha256": remaining,
    }
    if proof["status"] != "PASS_CPU_COVERAGE" or any(
        sha(path) != proof[key] for key, path in paths.items()
    ):
        raise ValueError("Retained I18 coverage evidence changed")
    parent, pilot = load(parent_path), load(pilot_path)
    decode = lambda plan, name: json.loads(base64.b64decode(plan["files"][name]))
    pcfg = decode(pilot, "bundle/config.json")
    parent_config = decode(parent, "bundle/config.json")
    i15 = load(repo / "kaggle/jobs/v20-i15-heldout-01/plan.local.json")
    spec = decode(i15, "spec.json")
    spec.pop("gold_reuse")
    spec.pop("diagnostic")
    template = load(repo / "kaggle/jobs/v20-s1-seg01-r02/plan.local.json")
    config = decode(template, "bundle/config.json")
    config.update(
        job=output.name,
        initiative="I18",
        fit_arm="I18",
        epochs=1,
        learning_rate=2.5e-5,
        gradient_accumulation=4,
        hard_wall_seconds=14400,
        source_ids=proof["remaining_source_ids"],
        messages_sha256=proof["remaining_messages_sha256"],
        warm_start_spec=spec,
        prefix_support={
            "parent_job": proof["parent_job"],
            "parent_status": proof["parent_status"],
            "parent_g1_pass": False,
            "full_source_ids": parent_config["source_ids"],
            "seen_source_ids": pcfg["source_ids"][: proof["parent_sources"]],
            "training_sha256": proof["parent_training_sha256"],
            "adapter_sha256": proof["adapter_sha256"],
            "coverage_sha256": sha(repo / "work/v2010-i18/coverage.json"),
        },
    )
    data = remaining.read_bytes()
    recipe(config, [json.loads(line) for line in data.splitlines()])
    validate_parent(config, load(collected / "fit/training.json"))
    files = {name: base64.b64decode(raw) for name, raw in template["files"].items()}
    for name in files:
        if name.startswith(("scripts/", "src/")):
            files[name] = (source_repo / name).read_bytes()
    for module in ("v2010_tail", "v208_g1_eval_worker"):
        name = "scripts/" + module + ".py"
        files[name] = (source_repo / name).read_bytes()
    files["bundle/config.json"] = json.dumps(config).encode()
    files["bundle/messages.jsonl"] = data
    plan = {
        key: copy.deepcopy(template[key])
        for key in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G1",
        initiative="I18",
        stability_segment=True,
        hard_wall_seconds=14400,
        training_seconds=12800,
        i18_launch_guards={},
        files={name: base64.b64encode(raw).decode() for name, raw in files.items()},
        pins={name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()},
    )
    return seal(plan, (source_repo / "scripts/v20_g0_worker.py").read_bytes(), output)


def authorize(repo, prepared, guards, output, *, parallel=False):
    """Bind actual guards; a scheduling revision refreshes only this validator."""
    from v208_prepare import seal
    from v2010_stable import sha

    repo, prepared, output = Path(repo), Path(prepared), Path(output)
    if output.exists():
        raise ValueError("Never overwrite an authorized I18 plan")
    plan = json.loads((prepared / "plan.local.json").read_text())
    approvals = {}
    for arm in ("S2", "S3"):
        directory = Path(guards[arm])
        report = json.loads((directory / "report.json").read_text())
        source = repo / "kaggle/jobs" / report["job"] / "plan.local.json"
        receipt = (
            repo
            / "outputs/kaggle"
            / report["job"]
            / "collected/fit/resume-receipt.json"
        )
        if (
            report["arm"] != arm
            or report["plan_sha256"] != sha(source)
            or report["receipt_sha256"] != sha(receipt)
            or report["quality_sha256"] != sha(directory / "h20.json")
        ):
            raise ValueError("I18 launch support differs from the saved first guard")
        approvals[arm] = report
    policy = PARALLEL_LAUNCH if parallel else None
    require_launch_verdicts(approvals["S2"], approvals["S3"], policy=policy)
    config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
    config["job"] = output.name
    data = json.dumps(config).encode()
    plan["job"] = output.name
    plan["i18_launch_guards"] = approvals
    if parallel:
        plan["i18_launch_policy"] = policy
        name = "scripts/v2010_tail.py"
        source = Path(__file__).read_bytes()
        plan["files"][name] = base64.b64encode(source).decode()
        plan["pins"][name] = hashlib.sha256(source).hexdigest()
    plan["files"]["bundle/config.json"] = base64.b64encode(data).decode()
    plan["pins"]["bundle/config.json"] = hashlib.sha256(data).hexdigest()
    validate_start(plan, config)
    # Keep all trainer/inference source, wrapper and messages unchanged.
    return seal(plan, (prepared / "input/fit-worker.py").read_bytes(), output)
