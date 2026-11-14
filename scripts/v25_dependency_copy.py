"""Mirror pinned model dependencies using released D accounts, without local tensors."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def source_spec(repo, kind):
    """Only the already selected parent and ASR may enter the transport."""
    if kind == "parent":
        from checkpoint_source import transfer_for

        handoff = load(repo / "outputs/handoff/v22/A2B.json")["solution1_llm"]
        transfer = transfer_for(handoff["source_job"], "c00001646")
        files = {}
        for row in transfer["files"]:
            name = transfer["storage_paths"][row["file"]]
            value = {"sha256": row["sha256"], "bytes": row["bytes"]}
            if name in files and files[name] != value:
                raise ValueError("Flattened source filenames conflict")
            files[name] = value
        ref = transfer["dataset_ref"]
        evidence = "resume-receipt.json"
    elif kind == "asr":
        from friday_public_asr import resolve

        bus = load(repo / "outputs/handoff/v22/B2A.json")
        selected = bus.get("asr_final") or bus["asr_for_eval"]
        source = resolve(bus)
        ref = source["source"]["dataset"]
        files = {
            name: {"sha256": pin, "bytes": selected["files_bytes"][name]}
            for name, pin in source["pins"].items()
        }
        evidence = source["source"]["evidence_file"]
    else:
        raise ValueError("Unsupported dependency")
    if any(
        Path(name).name != name or not 0 < item["bytes"] < 12 * 2**30
        for name, item in files.items()
    ):
        raise ValueError("Invalid pinned dependency layout")
    return {"source": ref, "version": 1, "files": files, "evidence_file": evidence}


class RangeReader:
    """Hash ordered reads while bounding memory and retrying source ranges only."""

    def __init__(self, response, length, *, get=requests.get):
        if (
            response.status_code != 200
            or int(response.headers.get("Content-Length", 0)) != length
            or response.headers.get("Content-Encoding", "identity") != "identity"
        ):
            raise ValueError("Raw source size or encoding differs from its pin")
        self.url, self.length, self.get = response.url, length, get
        self.etag = response.headers.get("ETag")
        self.position, self.buffer = 0, b""
        self.digest = hashlib.sha256()

    def __len__(self):
        return self.length

    def read(self, amount=-1):
        if amount == 0 or self.position == self.length:
            return b""
        amount = min(amount, 2**20) if amount is not None and amount > 0 else 2**20
        if not self.buffer:
            start, end = self.position, min(self.position + 4 * 2**20, self.length) - 1
            headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
            if self.etag:
                headers["If-Match"] = self.etag
            for attempt in range(3):
                try:
                    with self.get(
                        self.url, headers=headers, stream=True, timeout=(30, 60)
                    ) as part:
                        if (
                            part.status_code != 206
                            or part.headers.get("Content-Range")
                            != f"bytes {start}-{end}/{self.length}"
                            or (self.etag and part.headers.get("ETag") != self.etag)
                            or int(part.headers.get("Content-Length", 0))
                            != end - start + 1
                            or part.headers.get("Content-Encoding", "identity")
                            != "identity"
                        ):
                            raise ValueError(
                                "Source byte range, ETag or length changed"
                            )
                        self.buffer = part.content
                        if len(self.buffer) != end - start + 1:
                            raise ValueError("Source byte range body is incomplete")
                    break
                except requests.RequestException:
                    if attempt == 2:
                        raise RuntimeError("Source range retries exhausted") from None
                    time.sleep(attempt + 1)
        chunk, self.buffer = self.buffer[:amount], self.buffer[amount:]
        self.position += len(chunk)
        self.digest.update(chunk)
        return chunk


def check_upload(reader, expected, status):
    if (
        status not in {200, 201}
        or reader.position != expected["bytes"]
        or reader.digest.hexdigest() != expected["sha256"]
    ):
        raise ValueError("Streamed dependency failed length, hash or upload status")
    return {**expected, "upload_status": status, "local_weight_file_written": False}


def validate_mirror(record, source, files):
    if (
        record.get("source") != source
        or record.get("source_version") != 1
        or record.get("files") != files
        or record.get("private") is not True
        or record.get("group_editor_verified") is not True
        or record.get("local_weight_file_written") is not False
        or record.get("source_policy_changed") is not False
        or "/zaic26-v25d-dependency-" not in record.get("destination", "")
        or not isinstance(record.get("dataset_id"), int)
    ):
        raise ValueError("Dependency mirror differs from the selected source")
    return record["destination"]


def select_mirror(repo, api, metadata, source, files, evidence, destination):
    """Use a verified D mirror only when the authenticated destination can read it."""
    from v25_launch import read_dataset_file

    for path in sorted(
        (repo / "outputs/handoff/v22/v25D-dependencies").glob("*/mirror.json")
    ):
        record = load(path)
        if record.get("source") != source:
            continue
        ref = validate_mirror(record, source, files)
        try:
            with api.build_kaggle_client() as client:
                info = metadata(client, {"kind": "datasets", "ref": ref})
                if info["id"] != record["dataset_id"]:
                    raise ValueError("Mirror resource identity changed")
            read_dataset_file(
                api, metadata, ref, evidence, files[evidence]["sha256"], destination
            )
        except Exception as error:
            if getattr(getattr(error, "response", None), "status_code", None) == 403:
                continue
            raise
        atomic_json(
            destination / "mirror-read.json",
            {"source": source, "mirror": ref, "verified": True},
        )
        return ref
    return None


def copy_dependency(repo, kind, source_account, destination_account):
    from kagglesdk.blobs.types.blob_api_service import (
        ApiBlobType,
        ApiStartBlobUploadRequest,
    )
    from kagglesdk.datasets.types.dataset_api_service import (
        ApiCreateDatasetRequest,
        ApiDatasetNewFile,
        ApiDownloadDatasetRequest,
    )
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
    from share_records import metadata, principals
    from v25_collect import authenticate
    from v25_launch import (
        read_dataset_file,
        released,
        share_owned,
        wait_for_created_input,
    )

    bus = repo / "outputs/handoff/v22"
    for account in (source_account, destination_account):
        released(bus, account)
    spec = source_spec(repo, kind)
    source_api = authenticate(repo, source_account)
    api = authenticate(repo, destination_account)
    with source_api.build_kaggle_client() as client:
        info = metadata(client, {"kind": "datasets", "ref": spec["source"]})
        if not info["isPrivate"] or info["currentVersionNumber"] != 1:
            raise ValueError("Require an immutable private source")
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        if not identity.active:
            raise ValueError("Inactive destination account")
        owner = identity.username
    root = bus / "v25D-dependencies" / (destination_account + "-" + kind)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    ref = owner + "/zaic26-v25d-dependency-" + kind
    spec = {**spec, "destination": ref, "destination_account": destination_account}
    spec_path = root / "source.json"
    if spec_path.exists() and load(spec_path) != spec:
        raise ValueError("Preserve the previous transport source")
    atomic_json(spec_path, spec)
    token_path = root / "upload-tokens.private.json"
    tokens = load(token_path) if token_path.exists() else {}
    if not set(tokens) <= set(spec["files"]):
        raise ValueError("Unexpected retained blob")
    created = root / "dataset-create.json"
    for name, expected in sorted(spec["files"].items()):
        if name in tokens:
            row = tokens[name]["receipt"]
            if row != {
                **expected,
                "upload_status": row["upload_status"],
                "local_weight_file_written": False,
            } or row["upload_status"] not in {200, 201}:
                raise ValueError("Retained upload receipt differs")
            continue
        if created.exists():
            raise ValueError("Created mirror lacks a verified upload receipt")
        request = ApiDownloadDatasetRequest()
        request.owner_slug, request.dataset_slug = spec["source"].split("/")
        request.dataset_version_number, request.file_name, request.raw = 1, name, True
        with source_api.build_kaggle_client() as client:
            response = client.datasets.dataset_api_client.download_dataset(request)
            try:
                reader = RangeReader(response, expected["bytes"])
            finally:
                response.close()
        request = ApiStartBlobUploadRequest()
        request.type, request.name = ApiBlobType.DATASET, name
        request.content_length = expected["bytes"]
        request.last_modified_epoch_seconds = int(time.time())
        with api.build_kaggle_client() as client:
            upload = client.blobs.blob_api_client.start_blob_upload(request)
        print(
            json.dumps({"file": name, "bytes": len(reader), "state": "streaming"}),
            flush=True,
        )
        try:
            with requests.put(
                upload.create_url,
                data=reader,
                headers={"Content-Length": str(len(reader))},
                timeout=(30, 300),
            ) as result:
                receipt = check_upload(reader, expected, result.status_code)
        except requests.RequestException:
            raise RuntimeError(
                "Dependency upload interrupted; no dataset published"
            ) from None
        tokens[name] = {"token": upload.token, "receipt": receipt}
        atomic_json(token_path, tokens)
        token_path.chmod(0o600)
        print(
            json.dumps(
                {"file": name, "sha256": receipt["sha256"], "state": "verified"}
            ),
            flush=True,
        )
    if not created.exists():
        attempt = root / "dataset-attempt.json"
        if attempt.exists():
            raise ValueError("Reconcile prior dataset creation before retry")
        released(bus, destination_account)
        request = ApiCreateDatasetRequest()
        request.title = "ZAIC26 D private " + kind + " dependency"
        request.slug, request.owner_slug = ref.split("/")[1], owner
        request.is_private, request.license_name = True, "other"
        request.description = (
            "Byte-identical selected dependency for D; no evaluation data."
        )
        request.files = []
        for name in sorted(tokens):
            item = ApiDatasetNewFile()
            item.token = tokens[name]["token"]
            request.files.append(item)
        atomic_json(
            attempt, {"ref": ref, "time": datetime.now().astimezone().isoformat()}
        )
        with api.build_kaggle_client() as client:
            atomic_json(
                created,
                client.datasets.dataset_api_client.create_dataset(request).to_dict(),
            )
    wait_for_created_input(api, ref, load(created))
    share_owned(
        api, metadata, principals, "datasets", ref, owner, root / "sharing.json"
    )
    evidence = spec["evidence_file"]
    read_dataset_file(
        api, metadata, ref, evidence, spec["files"][evidence]["sha256"], root / "read"
    )
    with api.build_kaggle_client() as client:
        info = metadata(client, {"kind": "datasets", "ref": ref})
    record = {
        "source": spec["source"],
        "source_version": 1,
        "destination": ref,
        "dataset_id": info["id"],
        "files": spec["files"],
        "private": True,
        "group_editor_verified": True,
        "local_weight_file_written": False,
        "source_policy_changed": False,
        "time": datetime.now().astimezone().isoformat(),
    }
    validate_mirror(record, spec["source"], spec["files"])
    atomic_json(root / "mirror.json", record)
    return {
        "kind": kind,
        "files": len(tokens),
        "private": True,
        "local_weight_file_written": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("parent", "asr"))
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source-account", required=True)
    parser.add_argument("--destination-account", required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    os.chdir(repo)
    sys.path.extend(
        str(repo / p)
        for p in ("work/v23a", "work/v22", "outputs/kaggle/group-sharing-20261105-01")
    )
    print(
        json.dumps(
            copy_dependency(
                repo, args.kind, args.source_account, args.destination_account
            )
        )
    )


if __name__ == "__main__":
    main()
