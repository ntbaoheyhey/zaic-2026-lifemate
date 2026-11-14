"""Stage and launch sealed lane D jobs after explicit ownership and live admission."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import runpy
import shutil
import sys
import tempfile
import time
import zlib
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_claims import edit_claims, live_admission
from v25_collect import authenticate

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def released(bus, account, *, deadline=None, at=None):
    if not re.fullmatch(r"acc[1-9][0-9]*", account) or account == "acc13":
        raise ValueError("Account is outside lane D's allocation")
    rows = load(bus / "A2D.json")["released_to_D"]
    matches = [row for row in rows if row["account"] == account]
    if len(matches) != 1:
        raise ValueError("Require A's explicit account release before account use")
    if account in {r["account"] for r in load(bus / "D2A.json")["released_to_A"]}:
        raise ValueError("D already returned this account")
    until = matches[0].get("available_until")
    if until is not None:
        expires = datetime.fromisoformat(until)
        stamp = at or datetime.now().astimezone()
        end = datetime.fromisoformat(deadline) if deadline is not None else stamp
        if any(value.tzinfo is None for value in (expires, stamp, end)):
            raise ValueError("Account loan times must include a timezone")
        if stamp >= expires or end > expires:
            raise ValueError("Account loan expires before the requested deadline")


def sealed(launch):
    plan, pre = load(launch / "plan.local.json"), load(launch / "cpu-preflight.json")
    if (
        not re.fullmatch(r"v25d-[a-z0-9-]+", plan["job"])
        or launch.parent.name != plan["job"]
        or not plan["authorization"].startswith("USER-APPROVED v25-D ")
        or pre.get("passed") is not True
        or sha(launch / "plan.local.json") != pre["plan_sha256"]
        or sha(launch / "kernel/notebook.ipynb") != pre["notebook_sha256"]
        or sha(launch / "input/v22-worker.py") != pre["worker_sha256"]
        or zlib.decompress((launch / "input/v22-plan.zlib").read_bytes())
        != (launch / "plan.local.json").read_bytes()
        or not 0 < plan["hard_wall_seconds"] <= 41400
    ):
        raise ValueError("Require an unchanged, tested, bounded lane D plan")
    if any("scoring" in name for name in plan["pins"]):
        raise ValueError("Evaluation labels must remain on the Mac")
    files = {
        name: launch / "input" / name for name in ("v22-plan.zlib", "v22-worker.py")
    }
    for item in plan.get("external_assets", []):
        name = item["name"]
        if Path(name).name != name:
            raise ValueError("External asset name escaped its staging folder")
        path = launch.parent / "shared-assets" / name
        if sha(path) != item["sha256"]:
            raise ValueError("Sealed external asset changed")
        files[name] = path
    return plan, pre, files


def share_owned(api, metadata, principals, kind, ref, owner, receipt):
    """Add the approved group only to the current account's new D resource."""
    if ref.split("/")[0] != owner or "/zaic26-v25d-" not in ref:
        raise ValueError("Cannot change another lane's resource policy")

    from kagglesdk.security.types.iam_service import (
        GetIamPolicyRequest,
        SetIamPolicyRequest,
    )

    with api.build_kaggle_client() as client:
        meta = metadata(client, {"kind": kind, "ref": ref})
        if not meta["isPrivate"]:
            raise ValueError("D resources must remain private")
        request = GetIamPolicyRequest.from_dict(
            {
                "resourceId": {
                    "type": "KAGGLE_RESOURCE_TYPE_" + kind.upper(),
                    "id": meta["id"],
                }
            }
        )
        before = client.security.iam_client.get_iam_policy(request).to_dict()
        if before["owner"]["user"]["avatar"]["userName"] != owner:
            raise ValueError("Resource owner differs from authenticated account")
        bindings = copy.deepcopy(before.get("bindings", []))
        editor = next(
            (b for b in bindings if b["role"] == "CANONICAL_ROLE_EDITOR"), None
        )
        if editor is None:
            editor = {"role": "CANONICAL_ROLE_EDITOR", "members": []}
            bindings.append(editor)
        # Kaggle omits empty repeated fields from serialized IAM bindings.
        editor.setdefault("members", [])
        if not any(m.get("group", {}).get("id") == 5572999 for m in editor["members"]):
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
            or not any(
                m.get("group", {}).get("id") == 5572999
                for b in after["bindings"]
                if b["role"] == "CANONICAL_ROLE_EDITOR"
                for m in b.get("members", [])
            )
        ):
            raise ValueError("Private group sharing verification failed")
        atomic_json(
            receipt,
            {
                "ref": ref,
                "private": True,
                "group_editor_verified": True,
                "before": before,
                "after": after,
            },
        )


def read_dataset_file(api, metadata, ref, name, pin, destination):
    with api.build_kaggle_client() as client:
        meta = metadata(client, {"kind": "datasets", "ref": ref})
        if not meta["isPrivate"] or meta["currentVersionNumber"] != 1:
            raise ValueError("Require private immutable dataset version1")
    destination.mkdir(parents=True, exist_ok=True)
    api.dataset_download_file(ref, name, path=destination, quiet=True, unzip=True)
    if not any(
        sha(p) == pin for p in destination.rglob(Path(name).name) if p.is_file()
    ):
        raise ValueError("Actual private dataset read differs from its pin")


def dependencies(repo, api, metadata, plan, pre, launch):
    from v25_r1_parent import verify_selection

    selected_source = verify_selection(repo, plan, pre)
    datasets, kernels = [], []
    required = pre.get("required_private_datasets", [])
    for source in pre.get("required_private_kernels", []):
        from v25_collect import owned_claim

        document = load(repo / "outputs/handoff/kaggle-claims.json")
        claim = (
            next(row for row in document["claims"] if row["job"] == source["job"])
            if selected_source == source
            else owned_claim(document, source["job"])
        )
        if (
            claim["status"] not in {"done", "failed"}
            or claim["kernel_slug"] != source["kernel_slug"]
            or claim["notebook_version"] != source["notebook_version"]
            or source["receipt_sha256"] != plan["resume"]["receipt_sha256"]
            or source["job"] != plan["resume"]["parent_job"]
        ):
            raise ValueError("Require the collected lane D exact-state parent")
        ref = source["kernel_slug"]
        with api.build_kaggle_client() as client:
            detail = metadata(client, {"kind": "kernels", "ref": ref})
            if not detail["isPrivate"]:
                raise ValueError("Continuation source must remain private")
            if (
                selected_source == source
                and detail.get("currentVersionNumber") != source["notebook_version"]
            ):
                raise ValueError("Selected parent kernel version changed")
        files, cursor = api.kernels_output(
            ref + "/" + str(source["notebook_version"]),
            str(launch / "source-read/continuation"),
            file_pattern="^" + re.escape(source["receipt_path"]) + "$",
            quiet=True,
            force=False,
            page_size=100,
        )
        # The SDK also returns the notebook log outside file_pattern filtering.
        # Accept only that exact sidecar beside the pinned resume receipt.
        receipt_files = [p for p in files if Path(p).name == "resume-receipt.json"]
        allowed_names = {"resume-receipt.json", ref.split("/")[1] + ".log"}
        if (
            cursor
            or len(receipt_files) != 1
            or any(Path(p).name not in allowed_names for p in files)
            or sha(receipt_files[0]) != source["receipt_sha256"]
        ):
            raise ValueError("Private exact-state source read differs from its pin")
        kernels.append(ref)
    if required:
        from checkpoint_source import transfer_for, verify_dataset
        from v25_dependency_copy import select_mirror, source_spec

        handoff = load(repo / "outputs/handoff/v22/A2B.json")["solution1_llm"]
        transfer = transfer_for(handoff["source_job"], "c00001646")
        if required != [transfer["dataset_ref"]]:
            raise ValueError("Parent attachment differs from the sealed checkpoint")
        name = "fit/checkpoints/c00001646/resume-receipt.json"
        receipt = repo / "outputs/kaggle" / handoff["source_job"] / "collected" / name
        spec = source_spec(repo, "parent")
        mirror = select_mirror(
            repo,
            api,
            metadata,
            transfer["dataset_ref"],
            spec["files"],
            spec["evidence_file"],
            launch / "source-read/parent",
        )
        datasets.append(
            mirror
            or verify_dataset(
                api,
                transfer,
                launch / "source-read/parent",
                name,
                sha(receipt),
                metadata,
            )
        )
    config = plan.get("config", {})
    if "asr_name" in config:
        from friday_public_asr import resolve

        selected = resolve(load(repo / "outputs/handoff/v22/B2A.json"))
        if (
            selected["name"] != config["asr_name"]
            or selected["pins"] != config["evaluation_spec"]["asr_sha256"]
        ):
            raise ValueError("Current ASR differs from sealed evaluation panels")
        source = selected["source"]
        if "dataset" in source:
            from v25_dependency_copy import select_mirror, source_spec

            spec = source_spec(repo, "asr")
            mirror = select_mirror(
                repo,
                api,
                metadata,
                source["dataset"],
                spec["files"],
                source["evidence_file"],
                launch / "source-read/asr",
            )
            if not mirror:
                read_dataset_file(
                    api,
                    metadata,
                    source["dataset"],
                    source["evidence_file"],
                    source["evidence_sha256"],
                    launch / "source-read/asr",
                )
            datasets.append(mirror or source["dataset"])
        else:
            ref = source["kernel"]
            with api.build_kaggle_client() as client:
                if not metadata(client, {"kind": "kernels", "ref": ref})["isPrivate"]:
                    raise ValueError("ASR source must remain private")
            files, cursor = api.kernels_output(
                ref + "/" + str(source["version"]),
                str(launch / "source-read/asr"),
                file_pattern=source["evidence_pattern"],
                quiet=True,
                force=False,
                page_size=100,
            )
            if cursor or not any(sha(p) == source["evidence_sha256"] for p in files):
                raise ValueError("ASR source read failed its pin")
            kernels.append(ref)
    return datasets, kernels


def wait_for_created_input(api, dataset, receipt):
    """Allow bounded status propagation only for our successful creation receipt."""
    if receipt.get("status") != "Ok" or receipt.get("ref") != "/datasets/" + dataset:
        raise ValueError("Dataset creation receipt differs from the owned input")
    observations = []
    for attempt in range(20):
        try:
            status = json.loads(api.dataset_status(dataset, format="json"))["status"]
        except Exception as error:
            if getattr(getattr(error, "response", None), "status_code", None) != 403:
                raise
            # Fresh private creates can briefly return403 even to their owner.
            # Never recreate, alter access, or treat the error as readiness.
            if attempt == 19:
                raise
            observations.append({"attempt": attempt + 1, "http_status": 403})
        else:
            observations.append({"attempt": attempt + 1, "status": status})
            if status == "ready":
                return observations
        if attempt < 19:
            time.sleep(2)
    raise RuntimeError("Private input still processing; resume staging later")


def stage_input(api, metadata, principals, owner, plan, launch, files, stage):
    dataset = owner + "/zaic26-" + plan["job"] + "-input"
    created = launch / "dataset-create.json"
    if created.exists() and load(created).get("ref") != "/datasets/" + dataset:
        try:
            return reuse_private_input(api, metadata, owner, plan, launch, files)
        except Exception as error:
            if getattr(getattr(error, "response", None), "status_code", None) != 403:
                raise
            # Group sharing may grant organisers access without including this
            # team account. Copy our already sealed local bytes, never alter the
            # source ACL or recreate/overwrite the original resource.
            copy_launch = launch / "input-copies" / owner
            copy_launch.mkdir(parents=True, exist_ok=True)
            result = stage_input(
                api,
                metadata,
                principals,
                owner,
                plan,
                copy_launch,
                files,
                stage.parent / ("input-" + owner),
            )
            atomic_json(
                launch / "input-copy.json",
                {
                    "time": datetime.now().astimezone().isoformat(),
                    "source_creation_receipt_sha256": sha(created),
                    "destination": result,
                    "reason": "Destination authenticated source read returned403",
                    "files_sha256": {name: sha(path) for name, path in files.items()},
                    "private_input_read_verified": True,
                    "source_policy_changed": False,
                    "creation_receipt_sha256": sha(copy_launch / "dataset-create.json"),
                },
            )
            return result
    stage.mkdir(parents=True, exist_ok=True)
    for name, path in files.items():
        target = stage / name
        if target.exists():
            if sha(target) != sha(path):
                raise ValueError("Existing upload staging differs")
        else:
            os.link(path, target)
    atomic_json(
        stage / "dataset-metadata.json",
        {
            "id": dataset,
            "title": ("ZAIC26 " + plan["job"] + " private input")[:50],
            "licenses": [{"name": "other"}],
        },
    )
    if not created.exists():
        attempt = launch / "dataset-attempt.json"
        if attempt.exists():
            raise ValueError("Reconcile the existing dataset upload before retry")
        atomic_json(
            attempt, {"ref": dataset, "time": datetime.now().astimezone().isoformat()}
        )
        result = api.dataset_create_new(
            str(stage), public=False, quiet=True, convert_to_csv=False
        ).to_dict()
        atomic_json(created, result)
        if result.get("error"):
            raise ValueError("Private input upload failed; preserve its receipt")
    observations = wait_for_created_input(api, dataset, load(created))
    atomic_json(launch / "dataset-readiness.json", {"observations": observations})
    share_owned(
        api,
        metadata,
        principals,
        "datasets",
        dataset,
        owner,
        launch / "sharing-dataset.json",
    )
    for name in ("v22-plan.zlib", "v22-worker.py"):
        read_dataset_file(
            api, metadata, dataset, name, sha(files[name]), launch / "input-read"
        )
    return dataset


def reuse_private_input(api, metadata, owner, plan, launch, files):
    """Move an unsubmitted kernel without recreating its shared immutable input."""
    created = load(launch / "dataset-create.json")
    sharing = load(launch / "sharing-dataset.json")
    ref = created.get("ref", "").removeprefix("/datasets/")
    if (
        (launch / "push-attempt.json").exists()
        or created.get("status") != "Ok"
        or created.get("error")
        or not re.fullmatch(
            r"[A-Za-z0-9_-]+/zaic26-" + re.escape(plan["job"]) + "-input", ref
        )
        or created.get("ref") != "/datasets/" + ref
        or sharing.get("ref") != ref
        or sharing.get("private") is not True
        or sharing.get("group_editor_verified") is not True
    ):
        raise ValueError("Require an unsubmitted job's exact private shared input")
    # The destination account is authenticated and explicitly released by main.
    # Each read checks current privacy/version and the actual returned bytes.
    reads = launch / "input-read"
    reads.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="relocated-", dir=reads) as directory:
        for name in ("v22-plan.zlib", "v22-worker.py"):
            read_dataset_file(
                api, metadata, ref, name, sha(files[name]), Path(directory)
            )
    atomic_json(
        launch / "input-reuse.json",
        {
            "time": datetime.now().astimezone().isoformat(),
            "source": ref,
            "destination_owner": owner,
            "creation_receipt_sha256": sha(launch / "dataset-create.json"),
            "sharing_receipt_sha256": sha(launch / "sharing-dataset.json"),
            "files_sha256": {name: sha(files[name]) for name in files},
            "private_input_read_verified": True,
            "source_policy_changed": False,
            "dataset_created": False,
        },
    )
    return ref


def push(
    repo, account, api, metadata, principals, owner, plan, pre, launch, kernel, deadline
):
    bus = repo / "outputs/handoff/v22"
    from v25_r1_parent import verify_selection

    verify_selection(repo, plan, pre)
    released(bus, account, deadline=deadline)
    if (launch / "push-attempt.json").exists():
        raise ValueError("Reconcile an existing push; never submit the job twice")
    stamp = datetime.now().astimezone()
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(bus / "D-NOW.md"),
    ) as document:
        released(bus, account, deadline=deadline)
        if any(c["job"] == plan["job"] for c in document["claims"]):
            raise ValueError("Preserve every existing job claim")
        observation = live_admission(
            api,
            metadata,
            document,
            "V25D",
            account,
            pre["estimate_hours"],
            next_deadline=deadline,
            new_kernel=kernel["id"],
            concurrency_path=repo / "outputs/handoff/kaggle-concurrency.json",
        )
        for claim in document["claims"]:
            if claim["job"] in observation["inventory_gpu_jobs"]:
                claim["quota_shared"] = True
        claim = {
            "account": account,
            "session": "V25D",
            "job": plan["job"],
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
            "authorization": plan["authorization"],
            "attempt": 1,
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
        raise RuntimeError(
            "Push did not create a clean version1; reconcile before retry"
        )
    actual = result["ref"].removeprefix("/code/")
    if actual.split("/")[0] != owner:
        raise ValueError("Submitted notebook has an unexpected owner")
    with edit_claims(
        repo / "outputs/handoff/kaggle-claims.json",
        timeout=30,
        handoff=str(bus / "D-NOW.md"),
    ) as document:
        entry = next(c for c in document["claims"] if c["job"] == plan["job"])
        entry.update(
            status="running",
            kernel_slug=actual,
            notebook_version=1,
            submitted_at=datetime.now().astimezone().isoformat(),
        )
    share_owned(
        api,
        metadata,
        principals,
        "kernels",
        actual,
        owner,
        launch / "sharing-kernel.json",
    )
    with api.build_kaggle_client() as client:
        attached = metadata(client, {"kind": "kernels", "ref": actual})
    if (
        not attached["isPrivate"]
        or not attached["enableGpu"]
        or set(attached["datasetDataSources"]) != set(kernel["dataset_sources"])
        or set(attached["kernelDataSources"]) != set(kernel["kernel_sources"])
    ):
        raise ValueError("Remote private attachments differ from preflight")
    atomic_json(
        launch / "privacy.json",
        {"private": True, "group_editor_verified": True, "attachments_verified": True},
    )
    shutil.rmtree(repo / "kaggle/jobs" / plan["job"])
    return {
        "job": plan["job"],
        "account": account,
        "submitted": True,
        "private_shared": True,
        "cap_hours": pre["estimate_hours"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "push"))
    parser.add_argument("account")
    parser.add_argument("job")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--deadline", required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    os.chdir(repo)
    bus = repo / "outputs/handoff/v22"
    released(bus, args.account, deadline=args.deadline)
    launch = repo / "outputs/kaggle" / args.job / "launch"
    plan, pre, files = sealed(launch)
    if (launch / "push-attempt.json").exists():
        raise ValueError("Reconcile the existing push before any further staging")
    if args.account == "acc5" and plan["authorization"] != "USER-APPROVED v25-D KB":
        raise ValueError("acc5 is reserved for KB segment1")
    if shutil.disk_usage(repo).free < 80 * 2**30:
        raise ValueError("Preserve the80GiB free disk floor")
    sys.path.extend(
        str(repo / p)
        for p in ("outputs/kaggle/group-sharing-20261105-01", "work/v23a", "work/v22")
    )
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
    from share_records import metadata, principals

    api = authenticate(repo, args.account)
    api.upload_complete = runpy.run_path(str(repo / "work/v23a/chunked-upload.py"))[
        "upload_complete"
    ]
    api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        if not identity.active:
            raise ValueError("Account token is inactive")
        owner = identity.username
    datasets, kernels = dependencies(repo, api, metadata, plan, pre, launch)
    dataset = stage_input(
        api,
        metadata,
        principals,
        owner,
        plan,
        launch,
        files,
        repo / "kaggle/jobs" / plan["job"] / "input",
    )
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
            "plan_sha256": pre["plan_sha256"],
            "notebook_sha256": pre["notebook_sha256"],
            "private_input_read_verified": True,
            "weights_downloaded": False,
        },
    )
    result = {
        "job": args.job,
        "account": args.account,
        "status": "KERNEL_PREPARED",
        "submitted": False,
    }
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
        )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
