"""Private lane-A measurement launch and collection with live quota admission."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import re
import runpy
import shutil
import sys
import zlib
from datetime import datetime, timedelta
from pathlib import Path

from lifemate.run_io import atomic_json

OWNED = frozenset(
    {
        "acc1",
        "acc2",
        "acc3",
        "acc8",
        "acc10",
        "acc11",
        "acc12",
        "acc15",
        "acc21",
        "acc5",
        "acc7",
        "acc9",
    }
)
V27_OWNED = frozenset(f"acc{i}" for i in range(1, 22) if i != 13)
LIGHT = (
    r"^(?:input-provenance|wall-result|g1-spec)[.]json$|^(?:install)[.]log$"
    r"|^p[01]/(?:public|A152)(?:[.](?:traces|run))?[.]jsonl?$"
    r"|^p[01]/(?:public|A152)[.]log$"
    r"|^fit/(?:latest|training-finished|input-provenance)[.]json$"
    r"|^fit/training[.]log$"
    r"|^fit/(?:segment-from-[0-9]+[.]json|training-from-[0-9]+[.]jsonl)$"
    r"|^fit/checkpoints/c[0-9]+/(?:training|resume-receipt|input-provenance)[.]json$"
)


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_account(repo, account, session="V26A"):
    if session == "V27":
        if account not in V27_OWNED:
            raise ValueError("Account is outside V27 ownership")
        return
    if session != "V26A":
        raise ValueError("Unsupported operation session")
    if account not in OWNED:
        raise ValueError("Account is outside A's current allocation")
    if account == "acc1":
        path = Path(repo) / "outputs/handoff/v22/B2A.json"
        released = load(path).get("released_to_A", []) if path.exists() else []
        if not any(
            row.get("account") == account
            and row.get("status") == "RETURNED_TO_A"
            and re.fullmatch(r"[0-9a-f]{64}", row.get("sealed_s1_sha256", ""))
            for row in released
        ):
            raise ValueError("B has not returned acc1 after sealing S1")
    if account in {"acc5", "acc7", "acc9"} and account not in load(
        Path(repo) / "outputs/handoff/v22/D2A.json"
    ).get("released", []):
        raise ValueError("D has not explicitly released this account")


def sealed(launch):
    plan, pre = load(launch / "plan.local.json"), load(launch / "cpu-preflight.json")
    public = pre["panel"] == "public"
    training = pre["panel"] == "G1_TRAIN"
    prefix = "public" if public else "v22"
    if (
        not re.fullmatch(r"v26a-[a-z0-9-]+", plan["job"])
        or launch.parent.name != plan["job"]
        or plan.get("v26_authorization", plan.get("authorization"))
        not in {"USER-APPROVED v26-A A3", "USER-APPROVED v26-A A4"}
        or pre.get("passed") is not True
        or plan.get("training") is not training
        or not 0 < plan["hard_wall_seconds"] <= (14 * 3600 if training else 11520)
        or sha(launch / "plan.local.json") != pre["plan_sha256"]
        or sha(launch / "kernel/notebook.ipynb") != pre["notebook_sha256"]
        or sha(launch / f"input/{prefix}-worker.py") != pre["worker_sha256"]
        or zlib.decompress((launch / f"input/{prefix}-plan.zlib").read_bytes())
        != (launch / "plan.local.json").read_bytes()
        or any(
            "scoring" in n or (not training and n.startswith("pools/"))
            for n in plan["pins"]
        )
    ):
        raise ValueError("Require the unchanged sealed v26 A job")
    files = {
        n: launch / "input" / n for n in (f"{prefix}-plan.zlib", f"{prefix}-worker.py")
    }
    for asset in plan.get("external_assets", []):
        path = launch.parent / "shared-assets" / asset["name"]
        if Path(asset["name"]).name != asset["name"] or sha(path) != asset["sha256"]:
            raise ValueError("Pinned shared input changed")
        files[asset["name"]] = path
    if training:
        from v22_assets import expand_assets
        from v26a_training_worker import validate

        validate(expand_assets(plan, launch.parent / "shared-assets"))
    return plan, pre, files


def validate_g1_a152(plan):
    """Keep the mandated date-only probe distinct from D's public freeze."""
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    flags = {
        "recover_empty_search": False,
        "date_table": True,
        "untranslated_fallback": False,
    }
    if (
        plan.get("g1_measurement") != "date_only_A152"
        or plan.get("training") is not False
        or plan.get("promotion") is not False
        or plan.get("samples") != 152
        or plan.get("hard_wall_seconds") != 5400
        or plan.get("mode") == "public-audio"
        or "paired_shard" in plan
        or "g1-evaluation/manifest.json" not in plan["pins"]
        or plan.get("v26_flags") != flags
        or any(spec["controller"].get(k) is not v for k, v in flags.items())
        or plan["g1_checkpoint"]["mode"] != "mid"
    ):
        raise ValueError("Require the exact standalone G1 mid date-only A152 probe")


def same_g1_controller_contract(previous, current):
    """Freeze bookkeeping may change while the measured G1 stack stays exact."""
    def contract(record):
        if not isinstance(record, dict) or record.get("status") in {
            "FAIL", "NO-GO", "PENDING", "REVOKED", "CANCELLED"
        } or record.get("revoked") is True:
            return None
        flags = record.get("flags", record.get("controller_flags", {}))
        names = ("recover_empty_search", "date_table", "untranslated_fallback")
        commit = record.get("commit", record.get("controller_commit"))
        if (not isinstance(flags, dict)
                or not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit)
                or record.get("controller_commit", commit) != commit
                or any(type(flags.get(k)) is not bool for k in names)):
            return None
        cap = flags.get("max_recovery_calls", record.get("max_recovery_calls", 3))
        if type(cap) is not int or cap not in (1, 2, 3):
            return None
        return commit, tuple(flags[k] for k in names), cap

    before, after = contract(previous), contract(current)
    return before is not None and before == after


def current_review(repo, plan):
    """Re-read C's final verdict before each staging and GPU admission."""
    if not plan["training"] and "g1_checkpoint" not in plan:
        return
    if "g1_soup" in plan:
        from v27a_soup import checked_soup

        checked_soup(repo, plan)
    if not plan["training"] and "g1_measurement" in plan:
        from v22_assets import expand_assets

        assets = Path(repo) / "outputs/kaggle" / plan["job"] / "shared-assets"
        validate_g1_a152(expand_assets(plan, assets))
    elif not plan["training"]:
        freeze = load(Path(repo) / "outputs/handoff/v22/D2B.json").get(
            "controller_freeze"
        )
        pin = hashlib.sha256(json.dumps(freeze, sort_keys=True).encode()).hexdigest()
        if freeze is None or pin != plan.get("controller_freeze_sha256"):
            path = Path(repo) / "outputs/kaggle" / plan["job"] / "launch/cpu-preflight.json"
            previous = load(path).get("controller_freeze") if path.exists() else None
            previous_pin = hashlib.sha256(json.dumps(previous, sort_keys=True).encode()).hexdigest()
            if (previous_pin != plan.get("controller_freeze_sha256")
                    or not same_g1_controller_contract(previous, freeze)):
                raise ValueError("D's frozen controller changed after public preparation")
        if "g1_matched_public" in plan:
            from v27a_final_a152 import checked_public

            checked_public(repo, plan)
    from v26a_training_plan import approved_review, review_files

    arm = (
        plan["config"]["arm_name"] if plan["training"] else plan["g1_checkpoint"]["arm"]
    )
    request, response, report = review_files(repo, arm)
    review = approved_review(
        request,
        response,
        load(report),
        arm,
        sha(report),
    )
    if any(
        review[k] != plan["g1_review"][k]
        for k in ("arm", "training_sha256", "arms_report_sha256")
    ):
        raise ValueError("Current C approval differs from the sealed G1 arm")


def share(api, metadata, principals, kind, ref, owner, receipt):
    from kagglesdk.security.types.iam_service import (
        GetIamPolicyRequest,
        SetIamPolicyRequest,
    )

    if ref.split("/")[0] != owner or "/zaic26-v26a-" not in ref:
        raise ValueError("Only new resources owned by this lane may be shared")
    with api.build_kaggle_client() as client:
        detail = metadata(client, {"kind": kind, "ref": ref})
        if not detail["isPrivate"]:
            raise ValueError("Resource is not private")
        request = GetIamPolicyRequest.from_dict(
            {
                "resourceId": {
                    "type": "KAGGLE_RESOURCE_TYPE_" + kind.upper(),
                    "id": detail["id"],
                }
            }
        )
        before = client.security.iam_client.get_iam_policy(request).to_dict()
        if before["owner"]["user"]["avatar"]["userName"] != owner:
            raise ValueError("Authenticated owner differs")
        bindings = copy.deepcopy(before.get("bindings", []))
        editor = next(
            (b for b in bindings if b["role"] == "CANONICAL_ROLE_EDITOR"), None
        )
        if editor is None:
            editor = {"role": "CANONICAL_ROLE_EDITOR", "members": []}
            bindings.append(editor)
        if not any(
            m.get("group", {}).get("id") == 5572999
            for m in editor.setdefault("members", [])
        ):
            editor["members"].append({"group": {"id": 5572999}})
            client.security.iam_client.set_iam_policy(
                SetIamPolicyRequest.from_dict(
                    {
                        "resourceId": request.to_dict()["resourceId"],
                        "policy": {"bindings": bindings},
                    }
                )
            )
        after = client.security.iam_client.get_iam_policy(request).to_dict()
        if (
            before["owner"] != after["owner"]
            or not principals(before) <= principals(after)
            or not metadata(client, {"kind": kind, "ref": ref})["isPrivate"]
        ):
            raise ValueError("Private sharing changed unrelated access")
        if not any(
            m.get("group", {}).get("id") == 5572999
            for b in after["bindings"]
            if b["role"] == "CANONICAL_ROLE_EDITOR"
            for m in b.get("members", [])
        ):
            raise ValueError("Organizer group sharing was not retained")
    atomic_json(receipt, {"private": True, "group_editor_verified": True, "ref": ref})


def checkpoint_reads(plan, spec):
    """Select actual checkpoint-relative evidence, never the parent's adapter."""
    checkpoint = plan.get("g1_checkpoint")
    if checkpoint is None:
        return {
            "fit/" + spec["adapter_directory"] + "/adapter_config.json": spec[
                "adapter_sha256"
            ]["adapter_config.json"]
        }
    prefix = checkpoint["prefix"]
    count = checkpoint["sources_seen"]
    if (
        not re.fullmatch(r"v26a-[a-z0-9-]+", spec["job"])
        or checkpoint["job"] != spec["job"]
        or type(count) is not int
        or not 0 < count <= 2600
        or prefix != f"fit/checkpoints/c{count:08d}"
        or spec["checkpoint_record"] != "training.json"
        or spec["adapter_directory"] != "adapter"
        or checkpoint["checkpoint_record_sha256"] != spec["checkpoint_record_sha256"]
        or checkpoint["training_provenance_sha256"]
        != spec["training_provenance_sha256"]
    ):
        raise ValueError("G1 checkpoint location differs from its collected evidence")
    return {
        prefix + "/adapter/adapter_config.json": spec["adapter_sha256"][
            "adapter_config.json"
        ],
        prefix + "/training.json": spec["checkpoint_record_sha256"],
        prefix + "/input-provenance.json": spec["training_provenance_sha256"],
    }


def dependencies(repo, api, metadata, plan, pre, launch, original_launch):
    from v25_launch import read_dataset_file

    spec = pre["checkpoint_spec"]
    claims = load(repo / "outputs/handoff/kaggle-claims.json")["claims"]
    claim = next(c for c in claims if c["job"] == spec["job"])
    if claim["status"] != "done" or claim["last_remote_status"] != "COMPLETE":
        raise ValueError("Selected checkpoint is not collected and complete")
    ref = claim["kernel_slug"]
    with api.build_kaggle_client() as client:
        detail = metadata(client, {"kind": "kernels", "ref": ref})
        if (
            not detail["isPrivate"]
            or detail["currentVersionNumber"] != claim["notebook_version"]
        ):
            raise ValueError("Selected checkpoint source changed")
    destination = launch / "source-read/checkpoint"
    destination.mkdir(parents=True, exist_ok=True)
    for name, expected in checkpoint_reads(plan, spec).items():
        paths, cursor = api.kernels_output(
            ref + "/" + str(claim["notebook_version"]),
            str(destination),
            file_pattern="^" + re.escape(name) + "$",
            quiet=True,
            force=False,
            page_size=100,
        )
        if cursor or not any(sha(p) == expected for p in paths):
            raise ValueError("Pinned checkpoint file read failed")
    origin = load(original_launch / "kernel-metadata.json")
    datasets = []
    for dataset in origin["dataset_sources"]:
        if dataset.endswith("-input"):
            if pre["panel"] != "public":
                continue
            expected = plan["input_manifest_sha256"]
            name = "public-input/manifest.json"
        else:
            expected = spec["asr_sha256"]["config.json"]
            name = "config.json"
        read_dataset_file(
            api,
            metadata,
            dataset,
            name,
            expected,
            launch / ("source-read/" + str(len(datasets))),
        )
        datasets.append(dataset)
    kernels = [ref]
    if "g1_soup" in plan:
        from v27a_soup import checked_soup

        second_plan, second = checked_soup(repo, plan)
        second_claim = next(c for c in claims if c["job"] == second["job"])
        if second_claim["status"] != "done" or second_claim["last_remote_status"] != "COMPLETE":
            raise ValueError("Second soup checkpoint is not collected and complete")
        second_ref = second_claim["kernel_slug"]
        with api.build_kaggle_client() as client:
            detail = metadata(client, {"kind": "kernels", "ref": second_ref})
        if not detail["isPrivate"] or detail["currentVersionNumber"] != second_claim["notebook_version"]:
            raise ValueError("Second soup checkpoint source changed")
        destination = launch / "source-read/soup-checkpoint"
        destination.mkdir(parents=True, exist_ok=True)
        for name, expected in checkpoint_reads(second_plan, second).items():
            paths, cursor = api.kernels_output(
                second_ref + "/" + str(second_claim["notebook_version"]), str(destination),
                file_pattern="^" + re.escape(name) + "$", quiet=True, force=False, page_size=100,
            )
            if cursor or not any(sha(p) == expected for p in paths):
                raise ValueError("Pinned second soup checkpoint file read failed")
        kernels.append(second_ref)
    if plan.get("resume"):
        resume = plan["resume"]
        prior = next(c for c in claims if c["job"] == resume["parent_job"])
        from v27a_timecap import checked_recovery

        recovery = checked_recovery(repo, plan, prior)
        if (
            prior["session"] not in {"V26A", "V27"}
            or (not recovery and (prior["status"] != "done"
                                  or prior["last_remote_status"] != "COMPLETE"))
        ):
            raise ValueError("The G1 resume source is not complete and collected")
        resume_ref = prior["kernel_slug"]
        with api.build_kaggle_client() as client:
            detail = metadata(client, {"kind": "kernels", "ref": resume_ref})
        if (
            not detail["isPrivate"]
            or detail["currentVersionNumber"] != prior["notebook_version"]
        ):
            raise ValueError("The G1 resume source changed")
        count = resume["next_position"]["sources_seen"]
        name = f"fit/checkpoints/c{count:08d}/resume-receipt.json"
        destination = launch / "source-read/resume"
        destination.mkdir(parents=True, exist_ok=True)
        paths, cursor = api.kernels_output(
            resume_ref + "/" + str(prior["notebook_version"]),
            str(destination),
            file_pattern="^" + re.escape(name) + "$",
            quiet=True,
            force=False,
            page_size=100,
        )
        if cursor or not any(sha(p) == resume["receipt_sha256"] for p in paths):
            raise ValueError("Pinned exact-resume receipt cannot be read")
        kernels.append(resume_ref)
    atomic_json(
        launch / "source-access.json",
        {
            "private": True,
            "actual_pinned_reads": True,
            "datasets": datasets,
            "kernel": ref,
            "kernels": kernels,
            "weights_downloaded": False,
        },
    )
    return datasets, kernels


def stage_input(repo, api, metadata, principals, owner, plan, launch, files):
    from v25_launch import read_dataset_file, wait_for_created_input

    dataset = owner + "/zaic26-" + plan["job"] + "-input"
    stage = repo / "kaggle/jobs" / plan["job"] / "input"
    stage.mkdir(parents=True, exist_ok=True)
    for name, source in files.items():
        target = stage / name
        if target.exists():
            if sha(target) != sha(source):
                raise ValueError("Immutable input staging changed")
        else:
            os.link(source, target)
    atomic_json(
        stage / "dataset-metadata.json",
        {
            "id": dataset,
            "title": ("ZAIC26 " + plan["job"] + " private input")[:50],
            "licenses": [{"name": "other"}],
        },
    )
    created = launch / "dataset-create.json"
    if not created.exists():
        if (launch / "dataset-attempt.json").exists():
            raise ValueError("Reconcile the prior dataset attempt before retry")
        atomic_json(
            launch / "dataset-attempt.json",
            {"ref": dataset, "time": datetime.now().astimezone().isoformat()},
        )
        result = api.dataset_create_new(
            str(stage), public=False, quiet=True, convert_to_csv=False
        ).to_dict()
        atomic_json(created, result)
        if result.get("error"):
            raise ValueError("Private input create failed; preserve its receipt")
    observations = wait_for_created_input(api, dataset, load(created))
    atomic_json(launch / "dataset-readiness.json", {"observations": observations})
    share(
        api,
        metadata,
        principals,
        "datasets",
        dataset,
        owner,
        launch / "sharing-dataset.json",
    )
    for name, path in files.items():
        if name.endswith(("-plan.zlib", "-worker.py")):
            read_dataset_file(
                api, metadata, dataset, name, sha(path), launch / "input-read"
            )
    return dataset


def push(
    repo,
    account,
    api,
    metadata,
    principals,
    owner,
    plan,
    pre,
    launch,
    kernel,
    deadline,
    *,
    session="V26A",
):
    from kaggle_claims import edit_claims, live_admission

    require_account(repo, account, session)
    if (launch / "push-attempt.json").exists():
        raise ValueError("Account is not owned or push already attempted")
    current_review(repo, plan)
    if plan.get("finish_by"):
        deadline = min(
            datetime.fromisoformat(deadline),
            datetime.fromisoformat(plan["finish_by"]),
        ).isoformat()
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(repo / "outputs/handoff/v22/A-NOW.md"),
    ) as document:
        if any(c["job"] == plan["job"] for c in document["claims"]):
            raise ValueError("Preserve the existing claim")
        observation = live_admission(
            api,
            metadata,
            document,
            session,
            account,
            pre["estimate_hours"],
            next_deadline=deadline,
            new_kernel=kernel["id"],
            concurrency_path=repo / "outputs/handoff/kaggle-concurrency.json",
        )
        stamp = datetime.now().astimezone()
        claim = {
            "job": plan["job"],
            "session": session,
            "account": account,
            "kernel_slug": kernel["id"],
            "status": "claimed",
            "claimed_at": stamp.isoformat(),
            "expected_end": (
                stamp + timedelta(seconds=plan["hard_wall_seconds"])
            ).isoformat(),
            "gpu_hours_estimate": pre["estimate_hours"],
            "quota_at_claim": observation["gpu_hours_remaining"],
            "quota_shared": bool(observation["inventory_gpu_jobs"]),
            "concurrent_job_ids": observation["inventory_gpu_jobs"],
            "authorization": "USER-APPROVED v26-A A3",
            "attempt": 1,
            "finish_by": deadline,
        }
        document["claims"].append(claim)
        atomic_json(launch / "inventory.json", observation)
        atomic_json(launch / "claim.json", claim)
    atomic_json(launch / "push-attempt.json", {"time": stamp.isoformat()})
    result = api.kernels_push(
        str(launch / "kernel"),
        timeout=str(plan["hard_wall_seconds"]),
        acc="NvidiaTeslaT4",
    ).to_dict()
    atomic_json(launch / "push-result.json", result)
    if result.get("versionNumber") != 1 or any(
        result.get(k)
        for k in ("error", "invalidDatasetSources", "invalidKernelSources")
    ):
        raise ValueError("Push did not create clean version1; reconcile before retry")
    actual = result["ref"].removeprefix("/code/")
    if actual.split("/")[0] != owner:
        raise ValueError("Push owner differs")
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(repo / "outputs/handoff/v22/A-NOW.md"),
    ) as document:
        entry = next(c for c in document["claims"] if c["job"] == plan["job"])
        entry.update(
            status="running",
            kernel_slug=actual,
            notebook_version=1,
            submitted_at=datetime.now().astimezone().isoformat(),
            next_status_after=(
                datetime.now().astimezone() + timedelta(minutes=15)
            ).isoformat(),
        )
    share(
        api,
        metadata,
        principals,
        "kernels",
        actual,
        owner,
        launch / "sharing-kernel.json",
    )
    with api.build_kaggle_client() as client:
        detail = metadata(client, {"kind": "kernels", "ref": actual})
    if (
        not detail["isPrivate"]
        or not detail["enableGpu"]
        or set(detail["datasetDataSources"]) != set(kernel["dataset_sources"])
        or set(detail["kernelDataSources"]) != set(kernel["kernel_sources"])
    ):
        raise ValueError("Remote attachments differ from the sealed launch")
    atomic_json(
        launch / "privacy.json",
        {"private": True, "group_editor_verified": True, "attachments_verified": True},
    )
    shutil.rmtree(repo / "kaggle/jobs" / plan["job"])
    return {
        "job": plan["job"],
        "account": account,
        "submitted": True,
        "cap_hours": pre["estimate_hours"],
    }


def record_observation(repo, claim, row):
    """Commit an observation, including a cached terminal receipt, under lock."""
    from kaggle_claims import edit_claims, observe_remote_status

    path = repo / "outputs/handoff/kaggle-claims.json"
    stamp = datetime.fromisoformat(row["time"])
    if stamp.tzinfo is None:
        raise ValueError("The observation must have a timezone")
    status = row["remote_status"]
    with edit_claims(
        path, timeout=30, handoff=str(repo / "outputs/handoff/v22/A-NOW.md")
    ) as document:
        entry = next(c for c in document["claims"] if c["job"] == claim["job"])
        if any(
            entry.get(key) != claim.get(key)
            for key in ("session", "account", "kernel_slug", "notebook_version")
        ):
            raise ValueError("Claim identity changed during collection")
        if "files_sha256" not in row and entry.get("collected_at"):
            return  # A delayed running observation cannot reopen a collected job.
        observe_remote_status(entry, status, at=stamp)
        entry.update(
            last_remote_status=status,
            last_verified_at=stamp.isoformat(),
            next_status_after=(stamp + timedelta(minutes=15)).isoformat(),
        )
        if "files_sha256" in row:
            entry.update(
                status="done" if status == "COMPLETE" else "failed",
                collected_at=stamp.isoformat(),
                quota_remaining_after=row["quota_remaining_after"],
            )


def collect(repo, job, api):
    path = repo / "outputs/handoff/kaggle-claims.json"
    claim = next(c for c in load(path)["claims"] if c["job"] == job)
    if (
        claim["session"] not in {"V26A", "V27"}
        or claim["account"] not in (V27_OWNED if claim["session"] == "V27" else OWNED)
        or not re.fullmatch(r"v26a-[a-z0-9-]+", job)
    ):
        raise ValueError("Only this lane's v26 jobs may be collected")
    destination = repo / "outputs/kaggle" / job / "collected"
    if (destination / "collection.json").exists():
        result = load(destination / "collection.json")
        if (
            result["job"] != job
            or result["kernel_slug"] != claim["kernel_slug"]
            or result["notebook_version"] != claim["notebook_version"]
            or result["remote_status"]
            not in {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}
            or result["weights_downloaded"] is not False
        ):
            raise ValueError(
                "Cached collection names a different job or is not terminal"
            )
        for name, pin in result["files_sha256"].items():
            file = (destination / name).resolve()
            if not file.is_relative_to(destination.resolve()) or sha(file) != pin:
                raise ValueError("Collection changed or escaped its root")
        record_observation(repo, claim, result)
        return {
            "job": job,
            "status": "ALREADY_COLLECTED",
            "remote_status": result["remote_status"],
            "claim_reconciled": True,
        }
    status = str(api.kernels_status(claim["kernel_slug"]).status).split(".")[-1]
    stamp = datetime.now().astimezone()
    row = {"job": job, "time": stamp.isoformat(), "remote_status": status}
    if status in {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}:
        destination.mkdir(parents=True, exist_ok=True)
        cursor, seen, paths = None, set(), set()
        while True:
            files, cursor = api.kernels_output(
                claim["kernel_slug"] + "/" + str(claim["notebook_version"]),
                str(destination),
                file_pattern=LIGHT,
                quiet=True,
                force=False,
                page_size=100,
                page_token=cursor,
            )
            for item in files:
                p = Path(item).resolve()
                if not p.is_relative_to(destination.resolve()):
                    raise ValueError("Collection path escaped its root")
                name = str(p.relative_to(destination.resolve()))
                if name != claim["kernel_slug"].split("/")[
                    1
                ] + ".log" and not re.fullmatch(LIGHT, name):
                    raise ValueError("Non-evidence file rejected")
                paths.add(p)
            if not cursor:
                break
            if cursor in seen:
                raise ValueError("Repeated output page")
            seen.add(cursor)
        quota = api.quota_view().gpu_quota
        remaining = (
            quota.total_time_allowed - quota.time_used - quota.time_reserved
        ).total_seconds() / 3600
        row.update(
            kernel_slug=claim["kernel_slug"],
            notebook_version=claim["notebook_version"],
            weights_downloaded=False,
            quota_remaining_after=remaining,
            gpu_hours_actual=None,
            files_sha256={
                str(p.relative_to(destination.resolve())): sha(p) for p in sorted(paths)
            },
        )
        atomic_json(destination / "collection.json", row)
    record_observation(repo, claim, row)
    return {k: v for k, v in row.items() if k != "files_sha256"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("prepare", "push", "collect"))
    p.add_argument("account")
    p.add_argument("job")
    for name in ("repo", "operations-source"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--original-launch", type=Path)
    p.add_argument("--session", choices=("V26A", "V27"), default="V26A")
    p.add_argument("--deadline", default="2026-11-16T08:00:00+07:00")
    args = p.parse_args()
    if not re.fullmatch(r"v26a-[a-z0-9-]+", args.job):
        p.error("Require a v26 A account and job")
    repo = args.repo.resolve()
    require_account(repo, args.account, args.session)
    sys.path[:0] = [
        str(args.operations_source),
        str(repo / "outputs/kaggle/group-sharing-20261105-01"),
    ]
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
    from share_records import metadata, principals
    from v25_collect import authenticate

    api = authenticate(repo, args.account)
    if args.mode == "collect":
        claim = next(
            c
            for c in load(repo / "outputs/handoff/kaggle-claims.json")["claims"]
            if c["job"] == args.job
        )
        if claim["account"] != args.account:
            raise ValueError("Collector account differs from claim")
        print(json.dumps(collect(repo, args.job, api)))
        return
    if args.original_launch is None:
        p.error("Launch requires --original-launch")
    launch = repo / "outputs/kaggle" / args.job / "launch"
    plan, pre, files = sealed(launch)
    current_review(repo, plan)
    if (launch / "push-attempt.json").exists():
        raise ValueError("Reconcile an existing push; never submit twice")
    if shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve the 80 GiB disk floor")
    api.upload_complete = runpy.run_path(str(repo / "work/v23a/chunked-upload.py"))[
        "upload_complete"
    ]
    api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
    with api.build_kaggle_client() as client:
        req = IntrospectTokenRequest()
        req.token = client.api_token
        identity = client.security.oauth_client.introspect_token(req)
        if not identity.active:
            raise ValueError("Inactive account")
        owner = identity.username
    datasets, kernels = dependencies(
        repo, api, metadata, plan, pre, launch, args.original_launch
    )
    dataset = stage_input(repo, api, metadata, principals, owner, plan, launch, files)
    kernel = {
        "id": owner + "/zaic26-" + plan["job"],
        "title": "ZAIC26 " + plan["job"],
        "code_file": "notebook.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [*datasets, dataset],
        "competition_sources": [],
        "kernel_sources": kernels,
    }
    atomic_json(launch / "kernel/kernel-metadata.json", kernel)
    atomic_json(
        launch / "kernel-ready.json",
        {
            "account": args.account,
            "private_pinned_reads_verified": True,
            "plan_sha256": pre["plan_sha256"],
        },
    )
    result = {"job": plan["job"], "account": args.account, "prepared": True}
    if args.mode == "push":
        result = push(
            repo,
            args.account,
            api,
            metadata,
            principals,
            owner,
            plan,
            pre,
            launch,
            kernel,
            args.deadline,
            session=args.session,
        )
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
