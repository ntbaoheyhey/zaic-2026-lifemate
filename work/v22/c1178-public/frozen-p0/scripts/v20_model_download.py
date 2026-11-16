"""Honor transient Hub throttling without changing the pinned model or deadline."""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def retry_delay(error, attempt):
    """Hub may wrap the HTTP response in LocalEntryNotFoundError."""
    seen, delays, transient = set(), [], False
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", None)
        if status in (429, 500, 502, 503, 504):
            transient = True
            value = getattr(response, "headers", {}).get("Retry-After")
            if value is not None:
                try:
                    delay = float(value)
                except ValueError:
                    try:
                        delay = (
                            parsedate_to_datetime(value) - datetime.now(timezone.utc)
                        ).total_seconds()
                    except (TypeError, ValueError, OverflowError):
                        delay = 0
                if math.isfinite(delay) and delay >= 0:
                    delays.append(delay)
        # hf-xet raises ConnectionError without an HTTP response object.
        # Accept only its explicit server-status form, never arbitrary digits.
        if status is None and re.search(
            r"HTTP status server error \((?:500|502|503|504)\b", str(error)
        ):
            transient = True
        match = re.search(
            r"Retry after (\d+(?:\.\d+)?) seconds", str(error), re.IGNORECASE
        )
        if match:
            delays.append(float(match.group(1)))
        error = error.__cause__ or error.__context__
    if not transient:
        return None
    return max([min(60, 2**attempt), *delays]) + 1


def download_model(
    model, destination, deadline, *, download=None, clock=None, sleep=None
):
    """Retry only transient HTTP errors, retaining time for work after setup."""
    if download is None:
        from huggingface_hub import snapshot_download

        download = snapshot_download
    clock, sleep = clock or time.monotonic, sleep or time.sleep
    for attempt in range(1, 7):
        if clock() >= deadline:
            raise TimeoutError("Pinned model download exhausted its setup budget")
        try:
            return download(
                model["base_model"],
                revision=model["base_revision"],
                local_dir=destination,
                allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt"],
            )
        except Exception as error:
            delay = retry_delay(error, attempt)
            if delay is None or attempt == 6:
                raise
            if clock() + delay >= deadline:
                raise TimeoutError(
                    "Server Retry-After exceeds the setup budget"
                ) from error
            print(
                json.dumps(
                    {
                        "event": "model_download_retry",
                        "attempt": attempt,
                        "wait_seconds": delay,
                    }
                ),
                flush=True,
            )
            remaining = delay
            while remaining > 0:
                pause = min(60, remaining)
                sleep(pause)
                remaining -= pause
    raise AssertionError("Unreachable download retry state")
