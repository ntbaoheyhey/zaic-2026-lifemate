"""Durable paired outputs and strict development-run resume."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_bytes(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def atomic_json(path, value):
    atomic_bytes(
        path,
        (
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ).encode(),
    )


def read_prefix(path, selected_ids, prediction=False):
    """Only an unparsable LAST line is recoverable; never hide middle corruption."""
    path = Path(path)
    lines = path.read_bytes().splitlines(keepends=True) if path.exists() else []
    rows = []
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            if i == len(lines) - 1:
                break
            raise ValueError(f"Corrupt non-final line in {path.name}") from None
        if not isinstance(row, dict) or row.get("id") != (
            selected_ids[i] if i < len(selected_ids) else None
        ):
            raise ValueError(f"Duplicate, unexpected or out-of-order ID in {path.name}")
        if prediction and not {"id", "tool_calls", "state_hash"} <= row.keys():
            raise ValueError(f"Malformed prediction in {path.name}")
        rows.append(row)
    return rows


class RunStore:
    """One writer per output; preserve interrupted attempts before any repair."""

    def __init__(self, output, expected, selected_ids, resume=False):
        self.output = Path(output)
        self.trace = self.output.with_suffix(".traces.jsonl")
        self.meta_path = self.output.with_suffix(".run.json")
        self.asr_path = self.output.with_suffix(".asr.json")
        self.expected, self.ids, self.resume = expected, list(selected_ids), resume
        self.completed, self.transcripts = [], {}
        self.handle = None

    def __enter__(self):
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.output.with_suffix(".lock").open("a")
        try:
            fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.prepare()
        except BaseException:
            self.handle.close()
            raise
        return self

    def __exit__(self, *exc):
        self.handle.close()

    def prepare(self):
        paths = (self.output, self.trace, self.meta_path, self.asr_path)
        if self.resume and self.expected["config"].get("split") != "train":
            raise ValueError(
                "--resume is for train development runs only; test runtime recovery is not established"
            )
        # A fresh development run may use the same resumable command from its
        # first launch. Any existing artifact still requires matching run.json.
        if not self.resume or not any(p.exists() for p in paths):
            if any(p.exists() for p in paths):
                raise ValueError(
                    "Output exists; choose a new name or explicit --resume"
                )
            self.meta = {**self.expected, "created_at": timestamp(), "resumed_at": []}
            atomic_json(self.meta_path, self.meta)
            self.output.touch(exist_ok=False)
            self.trace.touch(exist_ok=False)
            return
        # Interrupted test inference can have already executed actions without a
        # durable trace. Do not silently recreate a test environment to retry it.
        if not self.meta_path.exists():
            raise ValueError("Cannot resume without run.json")
        self.meta = json.loads(self.meta_path.read_text())
        keys = (
            "config",
            "source_sha256",
            "dataset_sha256",
            "models",
            "selection_sha256",
            "manifest_sha256",
            "transcripts_sha256",
        )
        for key in keys:
            if self.meta.get(key) != self.expected.get(key):
                raise ValueError(f"Resume provenance mismatch: {key}")
        pred = read_prefix(self.output, self.ids, prediction=True)
        trace = read_prefix(self.trace, self.ids)
        if abs(len(pred) - len(trace)) > 1:
            raise ValueError("Prediction/trace gap exceeds a single interrupted sample")
        count = min(len(pred), len(trace))
        self.completed = self.ids[:count]
        repairs = []
        for path, rows in ((self.output, pred), (self.trace, trace)):
            clean = b"".join(
                (json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n").encode()
                for r in rows[:count]
            )
            original = path.read_bytes() if path.exists() else b""
            # Canonicalizing complete records is unnecessary; retain bytes if
            # every line is complete, paired and newline-terminated.
            intact = (
                len(rows) == count
                and len(original.splitlines()) == count
                and (not original or original.endswith(b"\n"))
            )
            if not intact:
                backup = path.with_name(path.name + ".interrupted-" + uuid4().hex)
                if path.exists():
                    shutil.copyfile(path, backup)
                atomic_bytes(path, clean)
                repairs.append(
                    {
                        "path": str(path),
                        "backup": str(backup) if backup.exists() else None,
                        "kept_rows": count,
                    }
                )
            elif not path.exists():
                path.touch()
        for row in trace[:count]:
            for segment in row.get("asr_segments", []):
                self.transcripts[segment["audio"]] = segment["text"]
        if self.expected.get("mode") == "live-audio":
            atomic_json(self.asr_path, self.transcripts)
        self.meta.setdefault("resumed_at", []).append(
            {
                "at": timestamp(),
                "completed_samples": count,
                "repairs": repairs,
                "commit": self.expected.get("commit"),
            }
        )
        self.update_metadata({"status": "running"})

    def update_metadata(self, values):
        self.meta.update(values)
        atomic_json(self.meta_path, self.meta)

    def append(self, prediction, trace, mapping=None):
        ident = (
            self.ids[len(self.completed)]
            if len(self.completed) < len(self.ids)
            else None
        )
        if prediction.get("id") != ident or trace.get("id") != ident:
            raise ValueError(
                "Output IDs must follow the selected sequence exactly once"
            )
        # Serialize both before the first append so serialization errors cannot
        # produce a paired-file gap. A process crash can still leave one orphan.
        payloads = [
            (p, (json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n").encode())
            for p, row in ((self.output, prediction), (self.trace, trace))
        ]
        if mapping:
            self.transcripts.update(mapping)
            atomic_json(self.asr_path, self.transcripts)
        for path, payload in payloads:
            with path.open("ab") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
        self.completed.append(ident)
