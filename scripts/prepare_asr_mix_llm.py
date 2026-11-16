"""Prepare a fresh smoke by changing only audited ASR training exposure."""

import argparse
import copy
import json
import shutil
from pathlib import Path

from prepare_p2_llm_continuation import digest, verified_checkpoint
from prepare_p2_llm_recovery import write
from render_fewshot_training import asr_training_exposures


def read(path):
    return json.loads(path.read_text())


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def verify_render(dataset, rendered):
    """Prove that heldout and every original prompt/target remain unchanged."""
    manifest = read(dataset / "manifest.json")
    expected = manifest["files_sha256"]
    actual = {p.name for p in dataset.iterdir() if p.is_file()} - {"manifest.json"}
    if actual != set(expected) or any(
        Path(name).name != name or digest(dataset / name) != value
        for name, value in expected.items()
    ):
        raise ValueError("Baseline bundle inventory or bytes changed")
    report = read(rendered / "report.json")
    for partition in ("train", "train-heldout"):
        path = rendered / f"{partition}-ready.jsonl"
        if report["files_sha256"].get(str(path)) != digest(path):
            raise ValueError("Rendered data does not match its report")
    if (
        report["input_sha256"].get("outputs/splits.json")
        != manifest["original_split_sha256"]
    ):
        raise ValueError("Original train partition provenance differs")
    if digest(rendered / "train-heldout-ready.jsonl") != digest(
        dataset / "train-heldout.jsonl"
    ):
        raise ValueError("Heldout must remain byte-identical")
    source = rows(dataset / "train.jsonl")
    copies = report["asr_train_copies"]
    if type(copies) is not int or not 2 <= copies <= 8:
        raise ValueError("Require an increased ASR exposure from two to eight")
    target = rows(rendered / "train-ready.jsonl")
    if not any(r["input_mode"] == "asr" for r in source) or target != (
        asr_training_exposures(source, "train", copies)
    ):
        raise ValueError("Only exact repetitions of audited ASR rows are allowed")
    return manifest, {
        "factor": "ASR training exposure only",
        "asr_train_copies": copies,
        "train_examples": len(target),
        "heldout_examples": len(rows(dataset / "train-heldout.jsonl")),
        "heldout_unchanged": True,
        "renderer_report_sha256": digest(rendered / "report.json"),
    }


def prepare(job_id, prior_id, rendered):
    for value in (job_id, prior_id):
        if Path(value).name != value or value in {"", ".", ".."}:
            raise ValueError("Use direct job IDs")
    if rendered.is_absolute() or ".." in rendered.parts:
        raise ValueError("Use a repository-relative rendered bundle")
    source = Path("outputs/kaggle") / prior_id
    output = Path("outputs/kaggle") / job_id
    tracked = Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh variant job ID")
    dataset = source / "dataset"
    manifest, evidence = verify_render(dataset, rendered)
    result = source / "results/lora-smoke"
    checkpoint, _ = verified_checkpoint(result, dataset)
    progress = read(checkpoint / "progress.json")["progress"]
    if progress["optimizer_updates"] != 5:
        raise ValueError("Select the verified five-update baseline smoke")
    notebook = copy.deepcopy(read(source / "kernel/notebook.ipynb"))
    code = "\n".join("".join(c["source"]) for c in notebook["cells"])
    if "--stop-after" not in code or "--resume" in code:
        raise ValueError("Variant requires a fresh smoke, never an epoch resume")
    for cell in notebook["cells"]:
        text = "".join(cell["source"]).replace(prior_id, job_id)
        if cell["cell_type"] == "code":
            compile(text, job_id, "exec")
            cell.update(outputs=[], execution_count=None)
        cell["source"] = text.splitlines(keepends=True)
    metadata = read(source / "kernel/kernel-metadata.json")
    if metadata.get("is_private") is not True:
        raise ValueError("Baseline notebook must be private")
    owner = metadata["id"].split("/")[0]
    metadata = json.loads(json.dumps(metadata).replace(owner + "/", "<KAGGLE_OWNER>/"))
    metadata.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[f"<KAGGLE_OWNER>/lifemate-{job_id}"],
        kernel_sources=[],
        is_private=True,
    )
    target = output / "dataset"
    shutil.copytree(dataset, target)
    shutil.copy2(rendered / "train-ready.jsonl", target / "train.jsonl")
    config = read(target / "config.json")
    config["job_id"] = job_id
    write(target / "config.json", config)
    manifest.update(
        renderer_report_sha256=evidence["renderer_report_sha256"],
        examples={
            "train": evidence["train_examples"],
            "train-heldout": evidence["heldout_examples"],
        },
        variant={**evidence, "baseline_smoke": prior_id},
    )
    manifest["files_sha256"] = {
        p.name: digest(p)
        for p in target.iterdir()
        if p.is_file() and p.name != "manifest.json"
    }
    write(target / "manifest.json", manifest)
    tracked.mkdir(parents=True)
    write(tracked / "notebook.ipynb", notebook)
    write(tracked / "kernel-metadata.json", metadata)
    write(
        tracked / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/lifemate-{job_id}",
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    return {"job": job_id, "baseline_smoke": prior_id, **evidence}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--prior-smoke", required=True)
    parser.add_argument("--rendered", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.job_id, args.prior_smoke, args.rendered)))
