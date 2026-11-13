"""Copy final model files from Kaggle output into scoped Kaggle upload slots.

The Mac obtains these one-file upload URLs through start_blob_upload and retains
the dataset-create tokens locally. This CPU worker never receives an API token
or downloads weights to the Mac. It does not create or share a dataset itself.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from requests.exceptions import RequestException


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def upload_file(path, url, session, deadline):
    """Use Kaggle's documented upload_complete PUT/resume protocol."""
    path = Path(path)
    if urlsplit(url).scheme != "https":
        raise ValueError("Require a scoped HTTPS upload slot")
    size, offset = path.stat().st_size, 0
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Final model publication reached its wall budget")
        if attempt:
            response = session.put(
                url,
                headers={"Content-Length": "0", "Content-Range": f"bytes */{size}"},
                timeout=min(60, remaining),
            )
            if response.status_code in (200, 201):
                return
            if response.status_code != 308:
                raise RuntimeError(
                    f"Upload resume failed with HTTP {response.status_code}"
                )
            received = response.headers.get("Range", "")
            if received:
                match = re.fullmatch(r"bytes=0-(\d+)", received)
                if not match or not 0 <= int(match[1]) < size:
                    raise ValueError("Invalid upload acknowledgement")
                offset = int(match[1]) + 1
            else:
                offset = 0
        headers = {"Content-Length": str(size - offset)}
        if offset:
            headers["Content-Range"] = f"bytes {offset}-{size - 1}/{size}"
        with path.open("rb") as handle:
            handle.seek(offset)
            try:
                response = session.put(
                    url,
                    data=handle,
                    headers=headers,
                    timeout=min(120, max(1, deadline - time.monotonic())),
                )
            except RequestException as error:
                # A requests exception may contain the signed URL; never print it.
                print(f"Model stream interrupted: {type(error).__name__}", flush=True)
                continue
        if response.status_code in (200, 201):
            return
        if response.status_code not in (308, 500, 502, 503, 504):
            raise RuntimeError(f"Model upload failed with HTTP {response.status_code}")
    raise RuntimeError("Model upload did not finish after three bounded attempts")


def verify_export(root, plan):
    root = Path(root).resolve()
    if digest(root / "export.json") != plan["export_sha256"]:
        raise ValueError("Final export receipt changed")
    export = json.loads((root / "export.json").read_text())
    expected = export["files_sha256"]
    if set(plan["uploads"]) != set(expected):
        raise ValueError("Publish exactly the frozen inference model files")
    for name, pin in expected.items():
        path = (root / name).resolve()
        if (
            not path.is_relative_to(root)
            or path.suffix not in {".json", ".txt", ".jinja", ".safetensors", ".md"}
            or digest(path) != pin
            or path.stat().st_size != export["files_bytes"][name]
        ):
            raise ValueError("Frozen model file changed or unexpected payload")
    sanity = root.parent / "public-sanity/sanity.json"
    if digest(sanity) != plan["reviewed_sanity_sha256"]:
        raise ValueError("Require the locally reviewed public sanity receipt")
    receipt = json.loads(sanity.read_text())
    if (
        receipt["clips"] != 20
        or receipt["empty"] != 0
        or receipt["export_sha256"] != plan["export_sha256"]
        or plan.get("vietnamese_review_passed") is not True
    ):
        raise ValueError("Final ASR sanity review is incomplete")
    return export


def run(inputs, plan_path, output, seconds=1800):
    import requests

    plan_path, output = Path(plan_path), Path(output)
    if output.exists() or not 60 <= seconds <= 1800:
        raise ValueError("Require a fresh, bounded publication receipt")
    plan = json.loads(plan_path.read_text())
    matches = [
        p
        for p in Path(inputs).rglob("export.json")
        if digest(p) == plan["export_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Require one exact completed final ASR export")
    root = matches[0].parent
    export = verify_export(root, plan)
    deadline = time.monotonic() + seconds
    with requests.Session() as session:
        for name in sorted(export["files_sha256"]):
            try:
                upload_file(root / name, plan["uploads"][name], session, deadline)
            except (OSError, ValueError, RuntimeError, RequestException) as error:
                raise RuntimeError(
                    f"Scoped model transfer failed: {type(error).__name__}"
                ) from None
    result = {
        "status": "UPLOADED_DATASET_CREATE_PENDING",
        "export_sha256": plan["export_sha256"],
        "files_sha256": export["files_sha256"],
        "files_bytes": export["files_bytes"],
        "api_credentials_received": False,
        "weights_downloaded_to_mac": False,
    }
    output.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "plan", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    run(args.inputs, args.plan, args.output)
