"""Prepare scoped CPU publication and a private final-ASR dataset request."""

import base64
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from v22_release_selected_asr import validate


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reviewed_export(export_path, sanity_path, vietnamese_review_passed):
    export = json.loads(Path(export_path).read_text())
    sanity = json.loads(Path(sanity_path).read_text())
    validate(export)
    if (
        export.get("status") != "EXPORTED_SANITY_PENDING"
        or sanity.get("clips") != 20
        or sanity.get("empty") != 0
        or sanity.get("export_sha256") != digest(export_path)
        or vietnamese_review_passed is not True
    ):
        raise ValueError("Require the completed final export and Vietnamese review")
    pins, sizes = export["files_sha256"], export["files_bytes"]
    if set(pins) != set(sizes):
        raise ValueError("Export names and sizes differ")
    for name, pin in pins.items():
        if (
            Path(name).name != name
            or Path(name).suffix
            not in {".json", ".txt", ".jinja", ".safetensors", ".md"}
            or not re.fullmatch(r"[0-9a-f]{64}", pin)
            or type(sizes[name]) is not int
            or sizes[name] <= 0
        ):
            raise ValueError("Invalid frozen inference file")
    return export


def allocate(api, export_path, sanity_path, slots_path, *, vietnamese_review_passed):
    """Persist one-file upload tokens locally; expose only scoped URLs remotely."""
    from kagglesdk.blobs.types.blob_api_service import (
        ApiBlobType,
        ApiStartBlobUploadRequest,
    )

    export = reviewed_export(export_path, sanity_path, vietnamese_review_passed)
    slots_path = Path(slots_path)
    pin = digest(export_path)
    slots = (
        json.loads(slots_path.read_text())
        if slots_path.exists()
        else {"export_sha256": pin, "files": {}}
    )
    if slots["export_sha256"] != pin or not set(slots["files"]) <= set(
        export["files_sha256"]
    ):
        raise ValueError("Existing upload slots belong to a different export")
    for name in sorted(export["files_sha256"]):
        if name in slots["files"]:
            continue
        request = ApiStartBlobUploadRequest()
        request.type = ApiBlobType.DATASET
        request.name = name
        request.content_length = export["files_bytes"][name]
        request.last_modified_epoch_seconds = int(time.time())
        with api.build_kaggle_client() as client:
            response = client.blobs.blob_api_client.start_blob_upload(request)
        if urlsplit(response.create_url).scheme != "https" or not response.token:
            raise ValueError("Missing scoped HTTPS upload URL or creation token")
        slots["files"][name] = {
            "url": response.create_url,
            "token": response.token,
        }
        temporary = slots_path.with_suffix(".tmp")
        with temporary.open("w") as handle:
            temporary.chmod(0o600)
            json.dump(slots, handle)
            handle.write("\n")
        temporary.replace(slots_path)
    slots_path.chmod(0o600)
    return {
        "export_sha256": pin,
        "reviewed_sanity_sha256": digest(sanity_path),
        "vietnamese_review_passed": True,
        "uploads": {name: record["url"] for name, record in slots["files"].items()},
    }


def notebook(worker, plan):
    """The private CPU notebook receives no account or dataset-creation token."""
    if set(plan) != {
        "export_sha256",
        "reviewed_sanity_sha256",
        "vietnamese_review_passed",
        "uploads",
    }:
        raise ValueError("Only the scoped worker plan may enter the notebook")
    payloads = {
        "worker.py": bytes(worker),
        "plan.json": json.dumps(plan, sort_keys=True).encode(),
    }
    encoded = {name: base64.b64encode(data).decode() for name, data in payloads.items()}
    source = (
        "import base64,json,os,subprocess,sys\n"
        "from pathlib import Path\n"
        "root=Path('/kaggle/working/publication-stage')\n"
        "root.mkdir(mode=0o700,exist_ok=False)\n"
        f"encoded={encoded!r}\n"
        "for name,content in encoded.items():\n"
        " p=root/name\n"
        " p.write_bytes(base64.b64decode(content,validate=True))\n"
        " p.chmod(0o600)\n"
        "try:\n"
        " subprocess.run([sys.executable,str(root/'worker.py'),'--inputs',"
        "'/kaggle/input','--plan',str(root/'plan.json'),'--output',"
        "'/kaggle/working/publication.json'],check=True,timeout=1800)\n"
        "finally:\n"
        " (root/'plan.json').unlink(missing_ok=True)\n"
    )
    compile(source, "publication-notebook", "exec")
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": [
            {
                "cell_type": "code",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": source.splitlines(keepends=True),
            }
        ],
    }


def dataset_request(owner, slug, export_path, slots_path, receipt):
    """Build the final private request only after the frozen upload completes."""
    from kagglesdk.datasets.types.dataset_api_service import (
        ApiCreateDatasetRequest,
        ApiDatasetNewFile,
    )

    export = json.loads(Path(export_path).read_text())
    slots = json.loads(Path(slots_path).read_text())
    validate(export)
    if (
        receipt.get("status") != "UPLOADED_DATASET_CREATE_PENDING"
        or receipt.get("export_sha256") != digest(export_path)
        or slots["export_sha256"] != digest(export_path)
        or receipt.get("files_sha256") != export["files_sha256"]
        or receipt.get("files_bytes") != export["files_bytes"]
        or set(slots["files"]) != set(export["files_sha256"])
        or receipt.get("api_credentials_received") is not False
        or receipt.get("weights_downloaded_to_mac") is not False
        or not re.fullmatch(r"[a-z0-9-]{6,50}", slug)
        or not re.fullmatch(r"[a-zA-Z0-9_-]+", owner)
    ):
        raise ValueError(
            "Require matching scoped-upload completion and dataset identity"
        )
    request = ApiCreateDatasetRequest()
    request.owner_slug = owner
    request.slug = slug
    request.title = "ZAIC26 final ASR " + export["name"]
    request.license_name = "other"
    request.description = (
        "Private inference-ready final ASR for Zalo AI Challenge 2026. "
        f"Original model licence: {export['licence']}. "
        f"Frozen export SHA256: {digest(export_path)}."
    )
    request.is_private = True
    request.files = []
    for name in sorted(slots["files"]):
        item = ApiDatasetNewFile()
        item.token = slots["files"][name]["token"]
        if not item.token:
            raise ValueError("Missing dataset-creation token")
        request.files.append(item)
    return request
