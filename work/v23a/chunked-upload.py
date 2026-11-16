"""Bound resumable Kaggle transfers without changing dataset contents."""

import os

import requests
from kaggle.api.kaggle_api_extended import ResumableUploadResult


def upload_complete(path, url, quiet, resume=False):
    total = os.path.getsize(path)
    chunk_size = 8 * 1024 * 1024
    try:
        with requests.Session() as session:
            response = session.put(
                url,
                headers={"Content-Length": "0", "Content-Range": f"bytes */{total}"},
                timeout=(15, 45),
            )
            if response.status_code in (200, 201):
                return ResumableUploadResult.COMPLETE
            if response.status_code == 404:
                return ResumableUploadResult.EXPIRED
            if response.status_code != 308:
                return ResumableUploadResult.INCOMPLETE
            acknowledged = response.headers.get("Range")
            offset = int(acknowledged.split("-")[-1]) + 1 if acknowledged else 0
            with open(path, "rb") as handle:
                while offset < total:
                    handle.seek(offset)
                    chunk = handle.read(min(chunk_size, total - offset))
                    end = offset + len(chunk) - 1
                    response = session.put(
                        url,
                        data=chunk,
                        headers={
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {offset}-{end}/{total}",
                        },
                        timeout=(15, 45),
                    )
                    if response.status_code in (200, 201):
                        assert end + 1 == total
                        print(f"UPLOAD {os.path.basename(path)} {total}/{total}", flush=True)
                        return ResumableUploadResult.COMPLETE
                    if response.status_code != 308:
                        return ResumableUploadResult.INCOMPLETE
                    acknowledged = response.headers.get("Range")
                    next_offset = int(acknowledged.split("-")[-1]) + 1 if acknowledged else 0
                    if not offset < next_offset <= end + 1:
                        return ResumableUploadResult.INCOMPLETE
                    offset = next_offset
                    print(f"UPLOAD {os.path.basename(path)} {offset}/{total}", flush=True)
    except requests.RequestException as error:
        # Requests exception strings can contain signed URLs.
        print(f"UPLOAD_RETRY {type(error).__name__}", flush=True)
        return ResumableUploadResult.INCOMPLETE
    return ResumableUploadResult.INCOMPLETE
