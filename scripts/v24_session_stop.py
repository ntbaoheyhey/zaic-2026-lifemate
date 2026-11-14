"""Stop an explicitly registered lane-A session at its calendar deadline."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from autopilot_state import locked
from kaggle_claims import edit_claims

from lifemate.run_io import atomic_json

TERMINAL = {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}
IDENTITY = ("job", "account", "session", "kernel_slug", "notebook_version")


def redirect_session_id(status, location):
    """Read the exact session from the public output-download redirect only."""
    url = urlsplit(location)
    if status not in {301, 302, 303, 307, 308} or url.hostname not in {
        None,
        "kaggle.com",
        "www.kaggle.com",
        "api.kaggle.com",
    }:
        raise ValueError("Unexpected session redirect")
    match = re.fullmatch(
        r"/(?:api/)?v1/kernels/output/download_zip/([1-9][0-9]*)", url.path
    )
    if not match:
        raise ValueError("Redirect does not identify a kernel session")
    return int(match[1])


class Backend:
    def __init__(self, client):
        self.client = client
        self.api = client.kernels.kernels_api_client

    def request(self, kind, claim):
        request = kind()
        request.user_name, request.kernel_slug = claim["kernel_slug"].split("/")
        if hasattr(request, "version_label"):
            request.version_label = "v" + str(claim["notebook_version"])
        return request

    def status(self, claim):
        from kagglesdk.kernels.types.kernels_api_service import (
            ApiGetKernelSessionStatusRequest,
        )

        value = self.api.get_kernel_session_status(
            self.request(ApiGetKernelSessionStatusRequest, claim)
        )
        return str(value.status).split(".")[-1]

    def session_id(self, claim):
        from kagglesdk.kernels.types.kernels_api_service import (
            ApiDownloadKernelOutputRequest,
            ApiGetKernelRequest,
        )

        metadata = self.api.get_kernel(
            self.request(ApiGetKernelRequest, claim)
        ).metadata.to_dict()
        if (
            metadata.get("ref") != claim["kernel_slug"]
            or metadata.get("currentVersionNumber") != claim["notebook_version"]
        ):
            raise ValueError("Notebook identity or version changed")
        request = ApiDownloadKernelOutputRequest()
        request.owner_slug, request.kernel_slug = claim["kernel_slug"].split("/")
        request.version_number = claim["notebook_version"]
        http = self.client.http_client()
        prepared = http._prepare_request(
            "kernels.KernelsApiService", "DownloadKernelOutput", request
        )
        with http._session.send(
            prepared, allow_redirects=False, stream=True, timeout=20
        ) as response:
            return redirect_session_id(
                response.status_code, response.headers.get("Location", "")
            )

    def cancel(self, session_id):
        from kagglesdk.kernels.types.kernels_api_service import (
            ApiCancelKernelSessionRequest,
        )

        request = ApiCancelKernelSessionRequest()
        request.kernel_session_id = session_id
        response = self.api.cancel_kernel_session(request)
        if response.error_message:
            raise RuntimeError("Kaggle refused the registered session cancellation")


def guard(receipt, claim, at, backend):
    if (
        receipt.get("session") not in {"V23A", "V24A"}
        or any(receipt.get(key) != claim.get(key) for key in IDENTITY)
        or type(receipt.get("kernel_session_id")) is not int
        or receipt["kernel_session_id"] <= 0
    ):
        raise ValueError("Require the registered lane-A claim and exact session")
    start = datetime.fromisoformat(receipt["stop_at"])
    deadline = datetime.fromisoformat(receipt["stop_before"])
    if (
        any(value.tzinfo is None for value in (at, start, deadline))
        or start >= deadline
    ):
        raise ValueError("Require a timezone-aware stop window")
    if claim.get("status") not in {"running", "claimed"}:
        return {"status": "CLAIM_ALREADY_TERMINAL", "cancel_called": False}
    if at < start:
        return {"status": "NOT_DUE", "cancel_called": False}
    status = backend.status(claim)
    if status in TERMINAL:
        return {"status": status, "cancel_called": False}
    if status not in {"RUNNING", "QUEUED"}:
        raise ValueError("Unknown remote status; cancellation refused")
    if receipt.get("cancel_requested_at"):
        return {"status": "CANCEL_REQUESTED", "cancel_called": False}
    if backend.session_id(claim) != receipt["kernel_session_id"]:
        raise ValueError("Live session differs from the registered session")
    backend.cancel(receipt["kernel_session_id"])
    return {
        "status": "CANCEL_REQUESTED",
        "cancel_called": True,
        "cancel_requested_at": at.isoformat(),
        "deadline_missed": at >= deadline,
    }


def stop(repo, receipt_path):
    """Invoked by the existing collection loop; does not create a scheduler."""
    from kagglesdk import KaggleClient

    repo, receipt_path = Path(repo), Path(receipt_path)
    with locked(receipt_path):
        receipt = json.loads(receipt_path.read_text())
        with edit_claims(
            repo / "outputs/handoff/kaggle-claims.json",
            timeout=30,
            handoff=str(repo / "outputs/handoff/v22/A-NOW.md"),
        ) as document:
            claim = next(c for c in document["claims"] if c["job"] == receipt["job"])
            mapping = json.loads((repo / "kaggle/accounts.local.json").read_text())
            folder = Path(mapping[claim["account"]]).expanduser()
            token = (folder / "access_token").read_text().strip()
            at = datetime.now().astimezone()
            with KaggleClient(api_token=token) as client:
                result = guard(receipt, claim, at, Backend(client))
            if result.get("cancel_requested_at"):
                claim["cancel_requested_at"] = result["cancel_requested_at"]
                claim["next_status_after"] = at.isoformat()
            receipt.update(result, checked_at=at.isoformat())
            atomic_json(receipt_path, receipt)
    return {"job": receipt["job"], **result, "stop_at": receipt["stop_at"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(stop(args.repo, args.receipt)))


if __name__ == "__main__":
    main()
