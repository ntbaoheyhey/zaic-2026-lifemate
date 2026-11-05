"""Private JSON-lines worker; killed by Linux if its watchdog parent disappears."""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import signal
import sys


def bind_parent(parent_pid):
    if sys.platform != "linux":
        raise RuntimeError("Gipformer CUDA worker requires Linux parent-death cleanup")
    # Set before importing Torch. Check again to close the fork/prctl race.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "Cannot bind worker lifetime")
    if os.getppid() != parent_pid:
        raise RuntimeError("Gipformer watchdog parent exited before initialization")


def serve(backend, source, destination):
    def emit(value):
        destination.write(json.dumps(value, ensure_ascii=True) + "\n")
        destination.flush()

    emit({"ready": True, "parameters": backend.parameters, "protocol": 1})
    for line in source:
        request_id = None
        try:
            request = json.loads(line)
            request_id = request["id"]
            if set(request) != {"id", "path", "deadline"}:
                raise ValueError("Unexpected ASR request fields")
            with contextlib.redirect_stdout(sys.stderr):
                text, peak = backend.transcribe(request["path"], request["deadline"])
            emit({"id": request_id, "text": text, "peak_allocated_gib": peak})
        except Exception as error:  # noqa: BLE001 -- IPC boundary; no sample text
            emit({"id": request_id, "error": type(error).__name__})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-pid", type=int, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--icefall", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    bind_parent(args.parent_pid)
    from lifemate.gipformer_runtime import NativeGipformer

    with contextlib.redirect_stdout(sys.stderr):
        backend = NativeGipformer(args.model, args.icefall, args.manifest_sha256)
    serve(backend, sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
