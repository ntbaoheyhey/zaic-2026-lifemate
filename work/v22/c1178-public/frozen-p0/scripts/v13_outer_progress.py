"""Flushed outer-stage telemetry that preserves POSIX subprocess behavior."""

from __future__ import annotations

import contextlib
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path


class Progress:
    """Operational records are separate from authoritative child evidence."""

    def __init__(
        self,
        stream=None,
        *,
        interval=30.0,
        journal_path=None,
        follow_path=None,
        follow_paths=(),
        echo=True,
    ):
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("Progress interval must be positive")
        self.stream = sys.stdout if stream is None else stream
        self.echo = echo
        self.interval = interval
        self.lock = threading.Lock()
        self.errors = []
        self.sequence = 0
        self.journal_path = Path(journal_path) if journal_path is not None else None
        paths = list(follow_paths)
        if follow_path is not None:
            paths.append(follow_path)
        self.followers = {Path(path): {"offset": 0, "index": 0} for path in paths}

    def emit(self, event, *, stage, started, mode=None, pid=None, **fields):
        with self.lock:
            record = {
                "schema": "lifemate.outer-progress.v1",
                "index": self.sequence,
                "event": event,
                "stage": stage,
                "mode": mode,
                "pid": pid,
                "parent_pid": os.getpid(),
                "elapsed_seconds": max(0.0, time.monotonic() - started),
                **fields,
            }
            self.sequence += 1
            try:
                line = json.dumps(record, sort_keys=True) + "\n"
                if self.echo:
                    self.stream.write(line)
                    self.stream.flush()
            except Exception as error:  # noqa: BLE001 - observational sink
                self.errors.append(
                    {"type": type(error).__name__, "message": str(error)}
                )
            try:
                if self.journal_path is not None:
                    self.journal_path.parent.mkdir(parents=True, exist_ok=True)
                    with self.journal_path.open("a", encoding="utf-8") as output:
                        output.write(line)
                        output.flush()
            except Exception as error:  # noqa: BLE001 - telemetry must not alter child semantics
                self.errors.append(
                    {
                        "event": record,
                        "type": type(error).__name__,
                        "message": str(error),
                    }
                )

    def forward(self, *, stage, started):
        """Read only complete operational records from the observed pair parent."""
        for path, cursor in self.followers.items():
            self.forward_one(path, cursor, stage=stage, started=started)

    def forward_one(self, path, cursor, *, stage, started):
        try:
            if not path.is_file():
                return
            with path.open("rb") as source:
                source.seek(cursor["offset"])
                while True:
                    position = source.tell()
                    line = source.readline()
                    if not line.endswith(b"\n"):
                        break
                    record = json.loads(line)
                    if (
                        record.get("schema") != "lifemate.outer-progress.v1"
                        or type(record.get("index")) is not int
                        or record.get("index") != cursor["index"]
                    ):
                        raise ValueError("Observed progress schema or sequence differs")
                    self.emit(
                        "observed_child_progress",
                        stage=stage,
                        started=started,
                        mode=record.get("mode"),
                        pid=record.get("pid"),
                        observed=record,
                        observed_stream=str(path),
                    )
                    cursor["offset"] = position + len(line)
                    cursor["index"] += 1
        except Exception as error:  # noqa: BLE001 - non-authoritative telemetry
            self.errors.append({"type": type(error).__name__, "message": str(error)})

    @contextlib.contextmanager
    def stage(self, name, *, mode=None, pid=None):
        started = time.monotonic()
        stop = threading.Event()
        self.emit("stage_start", stage=name, started=started, mode=mode, pid=pid)

        def periodic():
            while not stop.wait(self.interval):
                self.forward(stage=name, started=started)
                self.emit("active", stage=name, started=started, mode=mode, pid=pid)

        timer = threading.Thread(
            target=periodic, name="lifemate-outer-progress", daemon=True
        )
        running = False
        try:
            timer.start()
            running = True
        except RuntimeError as caught:
            self.errors.append({"type": type(caught).__name__, "message": str(caught)})
        error = None
        try:
            yield started
        except BaseException as caught:
            error = type(caught).__name__
            raise
        finally:
            stop.set()
            if running:
                timer.join()
            self.forward(stage=name, started=started)
            self.emit(
                "stage_end",
                stage=name,
                started=started,
                mode=mode,
                pid=pid,
                completed=error is None,
                error_type=error,
            )

    def run(
        self,
        *popenargs,
        input=None,
        capture_output=False,
        timeout=None,
        check=False,
        stage="subprocess",
        mode=None,
        **kwargs,
    ):
        """The POSIX subprocess.run communication and failure contract, unchanged."""
        if os.name != "posix":
            raise ValueError("T052 adapter is reviewed for POSIX only")
        if input is not None:
            if kwargs.get("stdin") is not None:
                raise ValueError("stdin and input arguments may not both be used.")
            kwargs["stdin"] = subprocess.PIPE
        if capture_output:
            if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
                raise ValueError(
                    "stdout and stderr arguments may not be used with capture_output."
                )
            kwargs["stdout"] = subprocess.PIPE
            kwargs["stderr"] = subprocess.PIPE
        if (
            mode is None
            and popenargs
            and isinstance(popenargs[0], (list, tuple))
            and "--mode" in popenargs[0]
        ):
            arguments = popenargs[0]
            position = arguments.index("--mode")
            if position + 1 < len(arguments):
                mode = str(arguments[position + 1])
        started = time.monotonic()
        self.emit("child_launch_start", stage=stage, started=started, mode=mode)
        try:
            with subprocess.Popen(*popenargs, **kwargs) as process:
                self.emit(
                    "child_launch",
                    stage=stage,
                    started=started,
                    mode=mode,
                    pid=process.pid,
                )
                try:
                    with self.stage(stage, mode=mode, pid=process.pid):
                        try:
                            stdout, stderr = process.communicate(input, timeout=timeout)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                            raise
                        except BaseException:
                            process.kill()
                            raise
                        retcode = process.poll()
                        if check and retcode:
                            raise subprocess.CalledProcessError(
                                retcode, process.args, output=stdout, stderr=stderr
                            )
                finally:
                    self.emit(
                        "child_exit",
                        stage=stage,
                        started=started,
                        mode=mode,
                        pid=process.pid,
                        returncode=process.returncode,
                    )
            return subprocess.CompletedProcess(process.args, retcode, stdout, stderr)
        except BaseException as error:
            self.emit(
                "child_failure",
                stage=stage,
                started=started,
                mode=mode,
                error_type=type(error).__name__,
            )
            raise
