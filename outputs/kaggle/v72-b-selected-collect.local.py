"""Collect only selected/resumable checkpoints after confirmed B termination."""

import argparse
import json
import math
import os
import re
import subprocess
import zipfile
from pathlib import Path

from autopilot_state import atomic_write, now, update_state
from count_model_tensors import read_headers
from export_selected_llm_lora import selected_checkpoint
from prepare_p2_llm_continuation import checkpoint_files, verified_checkpoint

TERMINAL = {"COMPLETE", "ERROR", "CANCELLED", "CANCEL_ACKNOWLEDGED"}


def plan(job_id):
    if Path(job_id).name != job_id or job_id in {"", ".", ".."}:
        raise ValueError("Use a direct job ID")
    state = json.loads(Path("outputs/train-state.json").read_text())
    if state["user_paused"]:
        raise ValueError("B is paused")
    job = next(row for row in state["kaggle_jobs"] if row["id"] == job_id)
    if job["status"] not in TERMINAL:
        raise ValueError("Collect only confirmed terminal output")
    root = Path("outputs/kaggle") / job_id
    record = json.loads((root / "results/lora-epoch/run.json").read_text())
    latest = record["checkpoint"]
    selected = record["progress"].get("best_checkpoint")
    names = {latest} | ({selected} if selected else set())
    if any(re.fullmatch(r"checkpoint-\d{6}", name) is None for name in names):
        raise ValueError("Invalid checkpoint path in returned metadata")
    complete = record.get("status") == "complete" and record["progress"]["finished"]
    if job["status"] == "COMPLETE" and not complete:
        raise ValueError("Remote success lacks completed training provenance")
    weights = ({selected} if selected else set()) | (set() if complete else {latest})
    if not weights:
        raise ValueError("Completed epoch lacks a heldout-selected checkpoint")
    files = {f"lora-epoch/{name}/progress.json" for name in names}
    for name in weights:
        files.update(
            f"lora-epoch/{name}/{filename}"
            for filename in (
                "adapter_model.safetensors",
                "adapter_config.json",
                "training.pt",
            )
        )
    return job, root, record, complete, sorted(weights), sorted(files)


def collect(job_id, plan_only=False):
    job, root, record, complete, checkpoints, files = plan(job_id)
    if plan_only:
        print(
            json.dumps(
                {
                    "job": job_id,
                    "completed_epoch": complete,
                    "weight_checkpoints": checkpoints,
                    "file_count": len(files),
                    "model_loaded": False,
                }
            )
        )
        return
    metadata = json.loads((root / "kernel/kernel-metadata.json").read_text())
    assert metadata["is_private"] is True
    assert metadata["id"].split("/")[-1] == job["slug"]
    pattern = r"(?:^|/)(?:" + "|".join(re.escape(name) for name in files) + r")$"
    stamp = now().replace(":", "-")
    accounts = json.loads(Path("kaggle/accounts.local.json").read_text())
    token = Path(accounts[job["account"]]).expanduser() / "access_token"
    env = dict(os.environ, KAGGLE_API_TOKEN=token.read_text().strip())
    with (root / ("selected-download-" + stamp + ".local.log")).open("x") as handle:
        result = subprocess.run(
            [
                str(Path("~/.kaggle-venv/bin/kaggle").expanduser()),
                "kernels",
                "output",
                metadata["id"],
                "-p",
                str(root / "results"),
                "--file-pattern",
                pattern,
                "--page-size",
                "200",
                "--quiet",
            ],
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            timeout=900,
            check=False,
        )
    if result.returncode:
        raise ValueError("Checkpoint download failed; inspect private CLI log")
    result_root = root / "results/lora-epoch"
    if not complete:
        verified_checkpoint(result_root, root / "dataset")
    selection = None
    if record["progress"].get("best_checkpoint"):
        _, selected, hashes = selected_checkpoint(result_root, root / "dataset")
        selection = {"name": selected.name, "sha256": hashes}
    audits = {}
    for name in checkpoints:
        directory = result_root / name
        with zipfile.ZipFile(directory / "training.pt") as archive:
            if archive.testzip() is not None:
                raise ValueError("Optimizer/RNG archive CRC failed")
        tensors, _ = read_headers(directory)
        parameters = sum(math.prod(tensor["shape"]) for tensor in tensors.values())
        if parameters != record["adapter_parameters"]:
            raise ValueError("Adapter tensor count differs from training")
        audits[name] = {
            "files_sha256": checkpoint_files(directory),
            "adapter_parameters": parameters,
            "optimizer_archive_crc": "PASS",
        }
    receipt = {
        "job": job_id,
        "at": now(),
        "completed_epoch": complete,
        "selected": selection,
        "checkpoints": audits,
        "model_loaded": False,
        "base_or_merged_weights_downloaded": False,
    }
    receipt_path = root / ("selected-checkpoints-" + stamp + ".json")
    atomic_write(receipt_path, receipt)

    def change(state):
        current = next(row for row in state["kaggle_jobs"] if row["id"] == job_id)
        current["selected_checkpoint_collection"] = {
            "at": receipt["at"],
            "receipt": str(receipt_path),
            "completed_epoch": complete,
        }
        state["last_update"] = now()
        return state

    update_state("outputs/train-state.json", change)
    print(
        json.dumps(
            {
                "job": job_id,
                "completed_epoch": complete,
                "selected_checkpoint": selection["name"] if selection else None,
                "verified_checkpoints": checkpoints,
                "model_loaded": False,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job")
    parser.add_argument("--plan-only", action="store_true")
    arguments = parser.parse_args()
    collect(arguments.job, arguments.plan_only)
