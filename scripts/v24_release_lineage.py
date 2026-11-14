"""Verify the bounded, immutable retry chain for corrected S1 collection."""

import hashlib
import json
from pathlib import Path


def _load(path):
    return json.loads(Path(path).read_text())


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_corrected_lineage(job, container, jobs=Path("kaggle/jobs"),
                             outputs=Path("outputs/kaggle")):
    """Accept only registered jobs or their recorded second/third attempts."""
    correction_path = container / "source-correction.json"
    correction = _load(correction_path)
    registered = {row["job"] for row in correction["jobs"]}
    preparations = {2: "paired-p1-retry-preparation.json",
                    3: "paired-p1-attempt3-preparation.json"}
    chain = []
    while True:
        assert job not in chain, "Retry cycle"
        chain.append(job)
        pre = _load(jobs / job / "cpu-preflight.json")
        plan = pre["plan"]
        assert pre["job"] == plan["job"] == job
        assert pre["source_commit"] == plan["source_commit"] == correction["source_commit"]
        assert plan["qualified_release_sha256"] == correction["qualified_release_sha256"]
        notebook = jobs / job / "kernel/notebook.ipynb"
        assert _sha(notebook) == pre["notebook_sha256"], "Notebook changed"
        if job in registered:
            assert pre.get("attempt", 1) == 1
            return chain
        attempt = pre["attempt"]
        assert type(attempt) is int and attempt in preparations, "Unapproved attempt"
        retry = _load(container / preparations[attempt])
        assert retry["attempt"] == attempt
        assert retry["job"] == job and retry["retry_of"] == pre["retry_of"]
        assert retry["source_commit"] == correction["source_commit"]
        assert retry["source_correction_sha256"] == _sha(correction_path)
        assert retry["notebook_sha256"] == pre["notebook_sha256"]
        for key in ("hard_wall_seconds", "physical_gpu_hour_cap"):
            assert retry[key] == plan[key]
        parent = retry["retry_of"]
        old = _load(jobs / parent / "cpu-preflight.json")
        assert old.get("attempt", 1) == attempt - 1, "Skipped predecessor"
        assert old["notebook_sha256"] == retry["old_notebook_sha256"]
        assert {k: v for k, v in plan.items() if k != "job"} == {
            k: v for k, v in old["plan"].items() if k != "job"}
        assert pre["datasets"] == old["datasets"] and pre["kernels"] == old["kernels"]
        old_notebook = (jobs / parent / "kernel/notebook.ipynb").read_bytes()
        assert old_notebook.replace(parent.encode(), job.encode()) == notebook.read_bytes()
        retired = _load(outputs / parent / "collected/terminal.json")
        assert retired["job"] == parent and retired["source_commit"] == correction["source_commit"]
        assert retired["remote_status"] in {"CANCELLED", "CANCEL_ACKNOWLEDGED"}
        assert retired["status"] == "CANCELLED_QUEUED_SESSION_COLLECTED"
        assert retired["pre_cancel_status"] == "QUEUED" and retired["notebook_version"] == 1
        job = parent
