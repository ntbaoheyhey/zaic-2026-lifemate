"""Continue an ASR smoke from its frozen bundle, without regenerating source."""

import argparse
import copy
import json
import shutil
import tarfile
from pathlib import Path

from kaggle_inputs import verify_files
from prepare_kaggle_v5_asr import verified_smoke_checkpoint
from train_asr_lora_cuda import digest, write


def continuation_notebook(document, prior_id, job_id):
    result = copy.deepcopy(document)
    first = "".join(result["cells"][0]["source"])
    if first.count("SMOKE = True") != 1 or first.count("RESUME = False") != 1:
        raise ValueError("Expected an unresumed ASR smoke notebook")
    for index, cell in enumerate(result["cells"]):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"]).replace(prior_id, job_id)
        if index == 0:
            source = source.replace("SMOKE = True", "SMOKE = False").replace(
                "RESUME = False", "RESUME = True"
            )
        compile(source, job_id, "exec")
        cell.update(
            source=source.splitlines(keepends=True), outputs=[], execution_count=None
        )
    return result


def frozen_payload(prior, target):
    payload = prior / "payload"
    manifest = verify_files(payload, "bundle-manifest.json")
    result = prior / "results/asr-lora-result"
    checkpoint = verified_smoke_checkpoint(result, payload, target / "future-output")
    if checkpoint.resolve().parent != result.resolve():
        raise ValueError("Checkpoint path escapes its result directory")
    if (payload / "resume-checkpoint").exists():
        raise ValueError("Expected the original smoke payload")
    destination = target / "payload"
    shutil.copytree(payload, destination)
    shutil.copytree(checkpoint, destination / "resume-checkpoint")
    manifest["files_sha256"].update(
        {
            str(path.relative_to(destination)): digest(path)
            for path in (destination / "resume-checkpoint").rglob("*")
            if path.is_file()
        }
    )
    write(destination / "bundle-manifest.json", manifest)
    verify_files(destination, "bundle-manifest.json")
    return destination, checkpoint


def prepare(job_id, prior_id):
    for name in (job_id, prior_id):
        if name in {"", ".", ".."} or Path(name).name != name:
            raise ValueError("Use direct Kaggle job IDs")
    prior = Path("outputs/kaggle") / prior_id
    output, tracked = Path("outputs/kaggle") / job_id, Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh continuation job ID")
    notebook = continuation_notebook(
        json.loads((prior / "kernel/notebook.ipynb").read_text()), prior_id, job_id
    )
    payload, checkpoint = frozen_payload(prior, output)
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "asr-training.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    tracked.mkdir(parents=True)
    write(tracked / "notebook.ipynb", notebook)
    metadata = json.loads((prior / "kernel/kernel-metadata.json").read_text())
    metadata.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        is_private=True,
        kernel_sources=[],
        dataset_sources=[f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}"],
    )
    write(tracked / "kernel-metadata.json", metadata)
    write(
        tracked / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}",
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    return {
        "job": job_id,
        "resume_checkpoint": checkpoint.name,
        "bundle_unchanged": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--prior-id", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.job_id, args.prior_id)))
