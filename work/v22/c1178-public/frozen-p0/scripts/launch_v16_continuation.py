"""Launch an exact private B continuation, optionally moving a gated epoch two."""

import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from kaggle_claims import edit_claims
from kaggle_inputs import sha256_file
from v15_train_core import validate_epoch_gate


def launch_metadata(
    meta, preflight, claims, account, owner, progress, progress_sha, mount_check=None
):
    """Bind destination ownership to a terminal parent without changing sources."""
    layouts = preflight.get("four_layout_preflight", [])
    if (
        preflight.get("synthetic")
        or preflight.get("launch_allowed") is False
        or not preflight.get("dataset_reused")
        or len(layouts) != 4
        or {(r["archive"], r["nested"]) for r in layouts}
        != {(False, False), (False, True), (True, False), (True, True)}
        or not all(r["passed"] for r in layouts)
        or preflight.get("seconds") != 33000
        or meta.get("is_private") is not True
        or meta.get("enable_gpu") is not True
        or len(meta.get("dataset_sources", [])) != 1
    ):
        raise ValueError("Require a real, private, fully preflighted continuation")
    if any(
        c["account"] == account and c["status"] in {"running", "claimed", "unavailable"}
        for c in claims
    ):
        raise ValueError("Destination account is reserved")
    if any(c["job"] == preflight["job"] for c in claims):
        raise ValueError("Preserve an existing job; use a fresh slug")
    parents = [c for c in claims if c["job"] == preflight["parent_job"]]
    if len(parents) != 1:
        raise ValueError("Require one recorded parent")
    parent = parents[0]
    lineage_accounts = {account}
    seen = set()
    ancestor = parent
    while True:
        if ancestor["job"] in seen:
            raise ValueError("Cyclic continuation lineage")
        seen.add(ancestor["job"])
        lineage_accounts.add(ancestor["account"])
        if not ancestor.get("parent_job"):
            break
        previous = [c for c in claims if c["job"] == ancestor["parent_job"]]
        if len(previous) != 1:
            raise ValueError("Incomplete continuation lineage")
        ancestor = previous[0]
    if len(lineage_accounts) > 3:
        raise ValueError("A training lineage may use at most three accounts")
    if (
        parent["status"] != "done"
        or parent.get("last_remote_status") != "COMPLETE"
        or not parent.get("notebook_version") == preflight["parent_version"] == 1
        or meta["kernel_sources"] != [parent["kernel_slug"]]
        or progress_sha != preflight["parent_progress_sha256"]
        or progress["progress"] != preflight["progress"]
        or progress["files_sha256"] != preflight["checkpoint_files_sha256"]
        or progress["provenance"]["bundle_sha256"] != preflight["bundle_sha256"]
    ):
        raise ValueError("Parent identity, checkpoint or source changed")
    epoch = preflight["through_epoch"]
    if epoch not in (1, 2) or progress["progress"]["epoch"] != epoch - 1:
        raise ValueError("Unsupported continuation boundary")
    if epoch == 2:
        gate = preflight.get("epoch_gate") or {}
        validate_epoch_gate(
            gate, progress["provenance"]["config"], preflight["bundle_sha256"]
        )
        if (
            progress["progress"]["cursor"] == 0
            and gate["epoch_checkpoint_sha256"] != progress_sha
        ):
            raise ValueError("T100 gate belongs to another epoch-one checkpoint")
    elif preflight.get("epoch_gate") or parent["account"] != account:
        raise ValueError("Finish epoch one on its original account")
    if parent["account"] != account:
        proof = mount_check or {}
        if (
            not proof.get("passed")
            or proof.get("model_loaded") is not False
            or proof.get("training_started") is not False
            or not any(
                r.get("bundle_sha256") == preflight["bundle_sha256"]
                and r.get("checkpoint_bytes_match") is True
                and r.get("original_bundle_matches") is True
                for r in proof.get("results", [])
            )
        ):
            raise ValueError(
                "Cross-account placement needs a successful CPU mount check"
            )
    result = copy.deepcopy(meta)
    expected_slug = "notebook-zaic26-" + preflight["job"]
    if meta["id"].split("/")[-1] != expected_slug:
        raise ValueError("Destination slug differs from the prepared job")
    result["id"] = owner + "/" + expected_slug
    return result, parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "account", choices=["acc1", "acc2", "acc3", "acc4", "acc6", "acc8"]
    )
    parser.add_argument("job", type=Path)
    parser.add_argument("--parent-progress", type=Path, required=True)
    parser.add_argument("--mount-check", type=Path)
    args = parser.parse_args()
    job = args.job
    preflight = json.loads((job / "preflight.json").read_text())
    meta = json.loads((job / "kernel/kernel-metadata.json").read_text())
    dataset = json.loads((job / "upload/dataset-metadata.json").read_text())
    progress = json.loads(args.parent_progress.read_text())
    progress_sha = sha256_file(args.parent_progress)
    proof = json.loads(args.mount_check.read_text()) if args.mount_check else None
    if (
        preflight["job"] != job.name
        or sha256_file(job / "kernel/notebook.ipynb") != preflight["notebook_sha256"]
        or meta["dataset_sources"] != [dataset["id"]]
    ):
        raise ValueError("Prepared notebook or immutable dataset changed")
    root = Path("outputs/handoff/v16") / (job.name + "-launch")
    root.mkdir(exist_ok=False)

    def now():
        return datetime.datetime.now().astimezone()

    def save(name, value):
        (root / name).write_text(json.dumps(value, indent=2, default=str) + "\n")

    folder = Path(
        json.loads(Path("kaggle/accounts.local.json").read_text())[args.account]
    ).expanduser()
    os.environ["KAGGLE_API_TOKEN"] = (folder / "access_token").read_text().strip()
    os.environ["KAGGLE_CONFIG_DIR"] = str(folder)
    from kaggle.api.kaggle_api_extended import KaggleApi
    from kagglesdk import KaggleClient
    from kagglesdk.security.types.iam_service import GetIamPolicyRequest
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

    sys.path.insert(0, "outputs/kaggle/group-sharing-20261105-01")
    from share_records import metadata

    api = KaggleApi()
    api.authenticate()
    with KaggleClient(api_token=os.environ["KAGGLE_API_TOKEN"]) as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        if not identity.active:
            raise ValueError("Inactive account credential")
        claims = json.loads(Path("outputs/handoff/kaggle-claims.json").read_text())[
            "claims"
        ]
        meta, parent = launch_metadata(
            meta,
            preflight,
            claims,
            args.account,
            identity.username,
            progress,
            progress_sha,
            proof,
        )
        checks = []
        for kind, ref in [
            ("datasets", dataset["id"]),
            ("kernels", parent["kernel_slug"]),
        ]:
            item = metadata(client, {"kind": kind, "ref": ref})
            policy = client.security.iam_client.get_iam_policy(
                GetIamPolicyRequest.from_dict(
                    {
                        "resourceId": {
                            "type": "KAGGLE_RESOURCE_TYPE_" + kind.upper(),
                            "id": item["id"],
                        }
                    }
                )
            ).to_dict()
            groups = [
                m.get("group", {})
                for b in policy.get("bindings", [])
                if b["role"] == "CANONICAL_ROLE_EDITOR"
                for m in b.get("members", [])
            ]
            if not item["isPrivate"] or not any(
                g.get("id") == 5572999
                and g["avatar"]["slug"] == "zalo-ai-challenge-2026"
                for g in groups
            ):
                raise ValueError(
                    "Original source must remain private with ZAIC Editor access"
                )
            checks.append(
                {"kind": kind, "ref": ref, "private": True, "group_editor": True}
            )
        save("source-access.json", {"checks": checks, "checked_at": now().isoformat()})
    if (
        str(api.kernels_status(parent["kernel_slug"]).status).split(".")[-1]
        != "COMPLETE"
    ):
        raise ValueError("Parent is not remotely complete")
    # Read only the exact progress marker through destination credentials. The
    # notebook independently hashes all model/optimizer bytes before loading.
    destination = root / "parent-access"
    if shutil.disk_usage(".").free < 60 * 2**30:
        raise ValueError("Keep at least 60 GiB free before collecting reports")
    destination.mkdir()
    checkpoint = args.parent_progress.parent.name
    files, token = api.kernels_output(
        parent["kernel_slug"] + "/1",
        str(destination),
        file_pattern=rf"^training/{checkpoint}/progress\.json$",
        force=False,
        quiet=True,
        page_size=100,
    )
    marker = destination / "training" / checkpoint / "progress.json"
    if token or not marker.is_file() or sha256_file(marker) != progress_sha:
        raise ValueError("Destination cannot read the exact parent checkpoint marker")
    save(
        "parent-access.json",
        {
            "parent_job": parent["job"],
            "progress_sha256": progress_sha,
            "files": len(files),
            "weights_downloaded": False,
        },
    )
    q = api.quota_view().gpu_quota
    remaining = (
        q.total_time_allowed - q.time_used - q.time_reserved
    ).total_seconds() / 3600
    hours = float(preflight["gpu_hours_estimate"])
    if not 0 < hours <= 12 or remaining < hours + 3:
        raise ValueError("Insufficient quota including the three-hour reserve")
    inventory = []
    for index, entry in enumerate(
        api.kernels_list(mine=True, page_size=100, sort_by="dateRun")
    ):
        last = datetime.datetime.fromisoformat(
            json.loads(entry.to_json())["lastRunTime"].replace("Z", "+00:00")
        )
        if index >= 5 and last < now() - datetime.timedelta(days=2):
            continue
        status = str(api.kernels_status(entry.ref).status).split(".")[-1]
        inventory.append({"ref": entry.ref, "status": status})
        if status not in {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}:
            raise ValueError("Destination account has an active notebook")
    save(
        "inventory.json",
        {
            "checked_at": now().isoformat(),
            "remaining_hours": remaining,
            "kernels": inventory,
        },
    )
    (job / "kernel/kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    claim = {
        "account": args.account,
        "session": "V16",
        "job": job.name,
        "kernel_slug": meta["id"],
        "status": "claimed",
        "claimed_at": now().isoformat(),
        "expected_end": (now() + datetime.timedelta(hours=hours)).isoformat(),
        "gpu_hours_estimate": hours,
        "quota_at_claim": remaining,
        "parent_job": parent["job"],
        "parent_account": parent["account"],
        "note": "Exact saved-state continuation; original private input and runtime preserved.",
    }
    with edit_claims(handoff="research/lifemate/V16-NOW.md") as doc:
        launch_metadata(
            meta,
            preflight,
            doc["claims"],
            args.account,
            identity.username,
            progress,
            progress_sha,
            proof,
        )
        doc["claims"].append(claim)
    save("claim.json", claim)
    save(
        "push-attempt.json",
        {"started": now().isoformat(), "notebook_sha256": preflight["notebook_sha256"]},
    )
    result = api.kernels_push(str(job / "kernel"), acc="NvidiaTeslaT4").to_dict()
    save("push-result.json", result)
    if result.get("versionNumber") != 1:
        raise ValueError(
            "Fresh continuation did not create version one; reconcile before retry"
        )
    stamp = now()
    with edit_claims(handoff="research/lifemate/V16-NOW.md") as doc:
        current = next(c for c in doc["claims"] if c["job"] == job.name)
        current.update(
            status="running",
            submitted_at=stamp.isoformat(),
            notebook_version=1,
            next_status_after=(stamp + datetime.timedelta(minutes=20)).isoformat(),
        )
        source = next(c for c in doc["claims"] if c["job"] == parent["job"])
        source.update(
            released_at=stamp.isoformat(), disposition="Continued by " + job.name
        )
    save(
        "running.json",
        {"account": args.account, "job": job.name, "started": stamp.isoformat()},
    )
    subprocess.run(
        [sys.executable, "outputs/handoff/v15/share_exact.py", "kernels", str(root)],
        check=True,
    )
    print(
        json.dumps(
            {
                "submitted": job.name,
                "account": args.account,
                "private": True,
                "group_editor": True,
            }
        )
    )


if __name__ == "__main__":
    main()
