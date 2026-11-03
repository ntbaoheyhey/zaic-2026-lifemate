"""Prepare an isolated private QLoRA retry without changing CUDA session files."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def prepare(job_id):
    previous_id = "k3-e5-nf4-s5-v51-01"
    source = Path("outputs/kaggle") / previous_id
    output = Path("outputs/kaggle") / job_id
    tracked = Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a new job ID; existing outputs are immutable")
    dataset = output / "dataset"
    shutil.copytree(source / "dataset", dataset)
    shutil.copy2("scripts/p2_train_lora_cuda.py", dataset / "train_lora_cuda.py")
    shutil.copy2("scripts/p2_training_runtime.py", dataset / "p2_training_runtime.py")
    config = json.loads((dataset / "config.json").read_text())
    config.update(
        job_id=job_id, cuda_attention="memory-efficient", initial_loss_scale=128
    )
    write(dataset / "config.json", config)
    manifest = json.loads((dataset / "manifest.json").read_text())
    manifest["files_sha256"] = {
        p.name: digest(p)
        for p in dataset.iterdir()
        if p.is_file() and p.name != "manifest.json"
    }
    write(dataset / "manifest.json", manifest)
    notebook = json.loads((source / "kernel/notebook.ipynb").read_text())
    for cell in notebook["cells"]:
        source_text = "".join(cell["source"]).replace(previous_id, job_id)
        source_text = source_text.replace(
            "900 - (time.monotonic() - started)", "3600 - (time.monotonic() - started)"
        )
        cell["source"] = source_text.splitlines(keepends=True)
        cell["outputs"] = []
        cell["execution_count"] = None
        compile(source_text, job_id, "exec")
    tracked.mkdir(parents=True)
    write(tracked / "notebook.ipynb", notebook)
    metadata = json.loads((source / "kernel/kernel-metadata.json").read_text())
    metadata.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[f"<KAGGLE_OWNER>/lifemate-{job_id}"],
    )
    write(tracked / "kernel-metadata.json", metadata)
    dataset_meta = json.loads((source / "upload/dataset-metadata.json").read_text())
    dataset_meta.update(
        id=f"<KAGGLE_OWNER>/lifemate-{job_id}",
        title="LifeMate " + job_id,
    )
    write(tracked / "dataset-metadata.json", dataset_meta)
    print(
        json.dumps(
            {
                "job_id": job_id,
                "smoke_updates": 5,
                "budget_seconds": 3600,
                "dataset": str(dataset),
                "training_examples_unchanged": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    prepare(parser.parse_args().job_id)
