"""Seal C-approved G1 pilots from the exact label-free parent measurement."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
import shutil
from datetime import datetime
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_data import validate_sources
from v22_jobs import seal
from v26a_training_worker import validate

from lifemate.run_io import atomic_json

TRAINING_CODE = (
    "v22_worker.py",
    "v22_training.py",
    "v22_resume.py",
    "v22_evaluate.py",
    "v26a_training_worker.py",
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def review_files(repo, arm):
    """Keep the independent G1f request from replacing the five-arm review."""
    bus = Path(repo) / "outputs/handoff/v22"
    private = arm == "G1f"
    request = load(bus / "A2C.json")["g1f_data_ready" if private else "g1_data_ready"]
    response = load(bus / "C2A.json")
    if private:
        response["g1_leak_verdict"] = response.get("g1f_leak_verdict")
    folder = "arms-g1f-v1" if private else "arms-v1"
    report = bus / "A/g1" / folder / "arms-report.json"
    return request, response, report


def approved_review(request, response, report, arm, report_pin):
    """Only the final C verdict may answer the pending, hash-bound request."""
    verdict = response.get("g1_leak_verdict")
    detail = verdict if isinstance(verdict, dict) else {}
    decision = detail.get("verdict", detail.get("status")) if detail else verdict
    stamp = detail.get("time", response.get("updated_at", response.get("updated")))
    if (
        decision != "GO"
        or not detail
        or detail.get("final_g1_go") is False
        or detail.get("training_authorized") is False
        or arm not in request.get("arms", [])
        or request.get("report_sha256") != report_pin
        or request.get("counts_and_pins", {}).get(arm) != report["arms"][arm]
        or not stamp
    ):
        raise ValueError("Require C's final GO for the pending exact arm files")
    reviewed, requested = (
        datetime.fromisoformat(stamp),
        datetime.fromisoformat(request["time"]),
    )
    if reviewed.tzinfo is None or requested.tzinfo is None or reviewed < requested:
        raise ValueError("C's final verdict predates the exact arm request")
    if (
        detail.get("request_report_sha256", detail.get("arms_report_sha256"))
        != report_pin
        or detail.get("arms_report_sha256", report_pin) != report_pin
        or detail.get("request_time") != request["time"]
    ):
        raise ValueError("C approved a different arm report")
    if "arms" in detail and arm not in detail["arms"]:
        raise ValueError("C's final GO excludes this arm")
    arm_review = (
        detail.get("arms", {}).get(arm, {})
        if isinstance(detail.get("arms"), dict)
        else {}
    )
    if (
        arm_review.get("status", "GO") != "GO"
        or arm_review.get("training_sha256", report["arms"][arm]["training_sha256"])
        != report["arms"][arm]["training_sha256"]
    ):
        raise ValueError("C's arm-specific verdict does not authorize these rows")
    return {
        "verdict": "GO",
        "arm": arm,
        "training_sha256": report["arms"][arm]["training_sha256"],
        "arms_report_sha256": report_pin,
        "reviewed_at": stamp,
        "request_time": request["time"],
        "response_sha256": hashlib.sha256(
            json.dumps(response, sort_keys=True).encode()
        ).hexdigest(),
    }


def training_config(job, arm_name, report, spec):
    record = report["arms"][arm_name]
    return {
        "job": job,
        "arm_name": arm_name,
        "arm": {
            "epochs": 1,
            "learning_rate": 1.25e-5,
            "warmup_ratio": 0.0,
            "time_cap_hours": 14,
            "gradient_accumulation": 4,
            "seed": record["seed"],
            "final_all_data": True,
            "datasets": {"G1_MIX": "all"},
        },
        "pools": {"G1_MIX": "pools/G1_MIX.jsonl"},
        "pool_pins": {"G1_MIX": record["training_sha256"]},
        "excluded_ancestry": [],
        "checkpoint_interval": 360,
        "planned_updates": record["rows"] // 4,
        "initial_loss_scale": 256.0,
        "strict_nonfinite_gradients": True,
        "activation_cpu_offload": True,
        "charged_seconds": 0,
        "evaluation_spec": copy.deepcopy(spec),
        "probe_score_drop_stop": False,
        "pilot_panels": ["A152"],
    }


def validate_rows(path, expected):
    if sha(path) != expected["training_sha256"]:
        raise ValueError("The C-approved training rows changed")
    seen = set()
    with Path(path).open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] in seen:
                raise ValueError("Duplicate training row")
            seen.add(row["id"])
            validate_sources([row], [], final_all_data=True)
            tokens, labels = row["input_ids"], row["labels"]
            if len(tokens) != len(labels) or not 0 < len(tokens) <= 16384:
                raise ValueError("Invalid token count or context limit")
            supervised = set()
            for span in row["spans"]:
                indices = set(range(span["start"], span["end"]))
                if (
                    not indices
                    or min(indices) < 1
                    or supervised.intersection(indices)
                    or max(indices) >= len(tokens)
                ):
                    raise ValueError("Invalid assistant target spans")
                supervised.update(indices)
            if (
                not supervised
                or not any(label != -100 for label in labels)
                or any(
                    label not in (tokens[i], -100) if i in supervised else label != -100
                    for i, label in enumerate(labels)
                )
            ):
                raise ValueError("Only the pinned assistant spans may contribute loss")
    if len(seen) != expected["rows"]:
        raise ValueError("Arm row count changed")
    return len(seen)


def setup_retry_charge(prior_launch, arm):
    """Charge an observed setup failure without repeating any trained sources."""
    prior_launch = Path(prior_launch)
    prior = load(prior_launch / "plan.local.json")
    collected = prior_launch.parent / "collected"
    receipt = load(collected / "collection.json")
    files = receipt["files_sha256"]
    if (
        receipt["remote_status"] != "ERROR"
        or receipt["job"] != prior["job"]
        or prior["mode"] != "pilot"
        or prior["config"]["arm_name"] != arm
        or "wall-result.json" not in files
        or any(n.startswith("fit/") or n == "g1-spec.json" for n in files)
    ):
        raise ValueError(
            "Only a collected pre-training setup error may restart a pilot"
        )
    for name, pin in files.items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != pin:
            raise ValueError("Prior setup-failure evidence changed")
    wall = load(collected / "wall-result.json")
    seconds = wall["elapsed_seconds"] + prior["config"].get("charged_seconds", 0)
    if (
        wall["exit_code"] == 0
        or not math.isfinite(seconds)
        or not 0 < seconds < 14 * 3600
    ):
        raise ValueError("Require a finite failed setup duration inside the arm budget")
    return {
        "job": prior["job"],
        "collection_sha256": sha(collected / "collection.json"),
        "training_sha256": prior["config"]["pool_pins"]["G1_MIX"],
        "init_spec": prior["init_spec"],
        "charged_seconds": seconds,
        "trained_sources": 0,
    }


def oom_retry_charge(prior_launch, arm):
    """Charge a terminal CUDA OOM with no saved checkpoint or pilot verdict."""
    prior_launch = Path(prior_launch)
    prior = load(prior_launch / "plan.local.json")
    collected = prior_launch.parent / "collected"
    receipt = load(collected / "collection.json")
    files = receipt["files_sha256"]
    required = {"wall-result.json", "fit/training.log", "fit/input-provenance.json"}
    if (
        receipt["remote_status"] != "ERROR"
        or receipt["job"] != prior["job"]
        or prior["mode"] != "pilot"
        or prior["config"]["arm_name"] != arm
        or not required <= files.keys()
        or any(
            n.startswith(("fit/checkpoints/", "fit/segment-", "p0/", "p1/"))
            or n in {"g1-spec.json", "fit/latest.json", "fit/training-finished.json"}
            for n in files
        )
    ):
        raise ValueError("Only a collected OOM before the first checkpoint may retry")
    for name, pin in files.items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != pin:
            raise ValueError("Prior OOM evidence changed")
    if (
        "torch.OutOfMemoryError: CUDA out of memory"
        not in (collected / "fit/training.log").read_text()
    ):
        raise ValueError("The observed failure was not a CUDA OOM")
    provenance = load(collected / "fit/input-provenance.json")
    if provenance["job"] != prior["job"] or provenance["file_pins"] != prior["pins"]:
        raise ValueError("Failed training used another sealed source")
    progress = collected / "fit/training-from-00000000.jsonl"
    rows = (
        [json.loads(line) for line in progress.read_text().splitlines()]
        if ("fit/training-from-00000000.jsonl" in files)
        else []
    )
    previous = 0
    for row in rows:
        count = row["sources_seen"]
        if (
            type(count) is not int
            or not previous < count < 360
            or row["epoch"] != 0
            or row["cursor"] != count
            or row["skipped"] is not False
            or not row["losses"]
            or not all(
                math.isfinite(x) for x in [*row["losses"], row["grad_norm"], row["lr"]]
            )
        ):
            raise ValueError("Nonfinite or checkpoint-complete pilots cannot restart")
        previous = count
    wall = load(collected / "wall-result.json")
    seconds = wall["elapsed_seconds"] + prior["config"].get("charged_seconds", 0)
    if (
        wall["exit_code"] == 0
        or not math.isfinite(wall["elapsed_seconds"])
        or wall["elapsed_seconds"] <= 0
        or not math.isfinite(seconds)
        or not 0 < seconds < 14 * 3600
    ):
        raise ValueError(
            "Require a failed OOM duration inside the cumulative arm budget"
        )
    return {
        "job": prior["job"],
        "collection_sha256": sha(collected / "collection.json"),
        "training_sha256": prior["config"]["pool_pins"]["G1_MIX"],
        "init_spec": prior["init_spec"],
        "charged_seconds": seconds,
        "trained_sources": previous,
        "failure_kind": "cuda_oom_before_first_checkpoint",
        "restart_from_original_parent": True,
    }


def prepare(
    repo,
    source,
    arm,
    parent_launch,
    output,
    cap_hours=3.5,
    setup_retry=None,
    oom_retry=None,
):
    repo, source, parent_launch, output = map(
        Path, (repo, source, parent_launch, output)
    )
    if setup_retry is not None and oom_retry is not None:
        raise ValueError("Choose one diagnosed pilot failure")
    if output.exists() or shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve prior outputs and the 80 GiB reserve")
    request, response, report_path = review_files(repo, arm)
    folder = report_path.parent
    report = load(report_path)
    review = approved_review(
        request,
        response,
        report,
        arm,
        sha(report_path),
    )
    training_path = folder / arm / "training.jsonl"
    validate_rows(training_path, report["arms"][arm])
    parent_plan = load(parent_launch / "plan.local.json")
    parent_pre = load(parent_launch / "cpu-preflight.json")
    if (
        parent_plan["training"] is not False
        or parent_pre["panel"] != "A152"
        or parent_pre["variant"] != "date"
        or parent_pre["plan_sha256"] != sha(parent_launch / "plan.local.json")
    ):
        raise ValueError("Require the sealed matched parent date-only A152 plan")
    parent_plan = expand_assets(parent_plan, parent_launch.parent / "shared-assets")
    if (
        parent_plan["pins"]["src/lifemate/grounding_controller.py"]
        != report["formats"]["source_sha256"]
    ):
        raise ValueError("Evaluation controller differs from the training format")
    spec = parent_pre["checkpoint_spec"]
    expected_source = "c00004554" if arm == "G1d" else "c00006188"
    if expected_source not in spec["adapter_directory"]:
        raise ValueError("Wrong initializer for this G1 arm")
    if (
        spec["controller"]
        != json.loads(base64.b64decode(parent_plan["files"]["spec.json"]))["controller"]
        or spec["alpha"] != 1
    ):
        raise ValueError("Parent inference contract changed")
    reference = json.loads(base64.b64decode(parent_plan["files"]["reference.json"]))
    if reference["template_sha256"] != report["template_sha256"]:
        raise ValueError("G1 and parent tokenizers use different chat templates")
    files = copy.deepcopy(parent_plan["files"])
    files["pools/G1_MIX.jsonl"] = base64.b64encode(training_path.read_bytes()).decode()
    for name in TRAINING_CODE:
        files["scripts/" + name] = base64.b64encode(
            (source / "scripts" / name).read_bytes()
        ).decode()
    job = output.parent.name
    plan = {
        "job": job,
        "authorization": "USER-APPROVED v26-A A3",
        "training": True,
        "promotion": False,
        "mode": "pilot",
        "hard_wall_seconds": int(cap_hours * 3600),
        "finish_by": report["budget"]["finish_by"],
        "model": parent_plan["model"],
        "packages": parent_plan["packages"],
        "template_sha256": report["template_sha256"],
        "init_spec": copy.deepcopy(spec),
        "config": training_config(job, arm, report, spec),
        "g1_review": review,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "files": files,
        "pins": {
            n: hashlib.sha256(base64.b64decode(v)).hexdigest() for n, v in files.items()
        },
    }
    if setup_retry is not None or oom_retry is not None:
        retry = (
            setup_retry_charge(setup_retry, arm)
            if setup_retry is not None
            else oom_retry_charge(oom_retry, arm)
        )
        if (
            retry["training_sha256"] != plan["config"]["pool_pins"]["G1_MIX"]
            or retry["init_spec"] != plan["init_spec"]
        ):
            raise ValueError("A pilot retry cannot change the approved data or parent")
        plan["setup_retry" if setup_retry is not None else "oom_retry"] = retry
        plan["config"]["charged_seconds"] = retry["charged_seconds"]
    validate(plan)
    packed = externalize(plan, output.parent / "shared-assets")
    pre = seal(
        packed, (source / "scripts/v26a_training_worker.py").read_bytes(), output
    )
    pre.update(
        passed=True,
        panel="G1_TRAIN",
        variant=arm,
        checkpoint_spec=spec,
        g1_review=review,
        parent_plan_sha256=sha(parent_launch / "plan.local.json"),
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
    )
    atomic_json(output / "cpu-preflight.json", pre)
    return {k: pre[k] for k in ("job", "panel", "variant", "estimate_hours")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "source", "parent-launch", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--arm", choices=["G1" + s for s in "abcdef"], required=True)
    p.add_argument("--cap-hours", type=float, default=3.5)
    retry = p.add_mutually_exclusive_group()
    retry.add_argument("--setup-retry", type=Path)
    retry.add_argument("--oom-retry", type=Path)
    print(json.dumps(prepare(**vars(p.parse_args()))))


if __name__ == "__main__":
    main()
