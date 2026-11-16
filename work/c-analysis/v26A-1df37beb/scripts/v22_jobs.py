"""Seal a v22 notebook input without arm-specific recipe contracts."""

import hashlib
import inspect
import json
import zlib
from datetime import datetime
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finish_timestamp(value):
    """Require an unambiguous calendar deadline when a plan supplies one."""
    deadline = datetime.fromisoformat(value)
    if deadline.tzinfo is None:
        raise ValueError("A finish_by deadline requires a timezone")
    return deadline.timestamp()


def seal(plan, worker, output):
    output = Path(output)
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    cap = plan["hard_wall_seconds"]
    finish = finish_timestamp(plan["finish_by"]) if plan.get("finish_by") else None
    shared = ""
    if plan.get("external_assets"):
        from v22_assets import expand_assets

        shared = inspect.getsource(expand_assets)
        shared += "\nraw=json.dumps(expand_assets(json.loads(raw),Path('/kaggle/input'))).encode()\n"
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
budget={cap}
finish={finish!r}
if finish is not None:budget=min(budget,finish-time.time())
if budget<=40:raise RuntimeError('Calendar deadline expired before worker setup')
matches=[p for p in Path('/kaggle/input').rglob('v22-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={digest(packed)!r}]
if len(matches)!=1:raise ValueError('Require the sealed private input')
raw=zlib.decompress(matches[0].read_bytes())
worker_bytes=(matches[0].parent/'v22-worker.py').read_bytes()
if hashlib.sha256(raw).hexdigest()!={digest(raw)!r}:raise ValueError('Plan changed')
if hashlib.sha256(worker_bytes).hexdigest()!={digest(worker)!r}:raise ValueError('Worker changed')
{shared}
plan=Path('/kaggle/working/v22-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/v22-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,budget-40-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap},'effective_budget_seconds':budget,'finish_by':{plan.get("finish_by")!r}}}))
if code:raise RuntimeError('Preserve partial v22 evidence')
"""
    compile(code, "v22-notebook", "exec")
    compile(worker, "v22-worker", "exec")
    (output / "input").mkdir(parents=True, exist_ok=False)
    (output / "kernel").mkdir()
    (output / "input/v22-plan.zlib").write_bytes(packed)
    (output / "input/v22-worker.py").write_bytes(worker)
    (output / "plan.local.json").write_bytes(raw)
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": code.splitlines(True),
            }
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    notebook_bytes = (json.dumps(notebook, indent=2) + "\n").encode()
    (output / "kernel/notebook.ipynb").write_bytes(notebook_bytes)
    report = {
        "job": plan["job"],
        "authorization": plan["authorization"],
        "training": plan["training"],
        "hard_wall_seconds": cap,
        "finish_by": plan.get("finish_by"),
        "estimate_hours": cap / 3600,
        "required_quota_hours": cap / 3600,
        "plan_sha256": digest(raw),
        "worker_sha256": digest(worker),
        "notebook_sha256": digest(notebook_bytes),
        "worker_file": "v22-worker.py",
        "file_pins": len(plan["pins"]),
        "single_gpu_per_process": True,
        "external_assets": plan.get("external_assets", []),
    }
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
