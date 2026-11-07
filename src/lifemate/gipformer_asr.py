"""Keep Gipformer's native ABI isolated from the frozen LLM Python environment."""

from __future__ import annotations

import json
import math
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

from .gipformer_runtime import PARAMETERS


class GipformerASR:
    def __init__(
        self, model_path, *, python, icefall, manifest_sha256, startup_timeout=180
    ):
        worker = Path(__file__).with_name("gipformer_worker.py")
        self.process = subprocess.Popen(
            [
                str(python),
                "-u",
                str(worker),
                "--parent-pid",
                str(os.getpid()),
                "--model",
                str(model_path),
                "--icefall",
                str(icefall),
                "--manifest-sha256",
                manifest_sha256,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env={
                **os.environ,
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "OMP_NUM_THREADS": "2",
                "PYTHONPATH": str(worker.parents[1]),
            },
        )
        self.responses = queue.Queue()
        self.request_id, self.peak_allocated_gib = 0, 0.0

        def read_lines():
            try:
                for line in self.process.stdout:
                    self.responses.put(line)
            finally:
                self.responses.put(None)

        self.reader = threading.Thread(target=read_lines, daemon=True)
        self.reader.start()
        try:
            ready = self._receive(time.monotonic() + startup_timeout)
            if ready != {"ready": True, "parameters": PARAMETERS, "protocol": 1}:
                raise RuntimeError(
                    "Gipformer worker failed its count/protocol handshake"
                )
            self.parameters = ready["parameters"]
        except BaseException:
            self.close()
            raise

    def _receive(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("ASR deadline exceeded")
        try:
            line = self.responses.get(timeout=remaining)
        except queue.Empty as error:
            raise TimeoutError("ASR deadline exceeded") from error
        if line is None:
            raise RuntimeError("Gipformer worker exited")
        value = json.loads(line)
        if not isinstance(value, dict):
            raise RuntimeError("Invalid Gipformer response")
        return value

    def _transcribe(self, path, deadline, allow_empty):
        deadline = time.monotonic() + 30 if deadline is None else deadline
        if time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        self.request_id += 1
        request = {
            "id": self.request_id,
            "path": str(Path(path).resolve()),
            "deadline": deadline,
        }
        try:
            self.process.stdin.write(json.dumps(request) + "\n")
            self.process.stdin.flush()
            response = self._receive(deadline)
            if response.get("id") != self.request_id:
                raise RuntimeError("Gipformer response belongs to a different request")
            if response.get("error") == "TimeoutError":
                raise TimeoutError("ASR deadline exceeded")
            if response.get("error"):
                raise RuntimeError("Gipformer inference failed: " + response["error"])
            text, peak = response.get("text"), response.get("peak_allocated_gib")
            if (
                not isinstance(text, str)
                or not isinstance(peak, (int, float))
                or not math.isfinite(peak)
                or peak < 0
            ):
                raise RuntimeError("Invalid Gipformer transcript or memory measurement")
            if time.monotonic() >= deadline:
                raise TimeoutError("ASR deadline exceeded")
            self.peak_allocated_gib = max(self.peak_allocated_gib, peak)
        except BaseException:
            # A late response must never become the next sample's transcript.
            self.close()
            raise
        if not text.strip() and not allow_empty:
            raise ValueError("Empty ASR transcript; no gold fallback allowed")
        return text.strip()

    @property
    def healthy(self):
        return self.process.poll() is None

    def transcribe(self, path, deadline=None, context=""):
        if context:
            raise ValueError("This Gipformer control has no contextual decoding")
        return self._transcribe(path, deadline, allow_empty=False)

    def warmup(self, path, deadline=None):
        # Silence is valid warmup, even when a real request must be nonempty.
        return self._transcribe(path, deadline, allow_empty=True)

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=5)
        self.process.stdin.close()
        self.reader.join(timeout=5)
        self.process.stdout.close()
