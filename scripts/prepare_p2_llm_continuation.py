"""Continue a verified five-update QLoRA smoke without changing its provenance."""

import argparse
import hashlib
import json
from pathlib import Path

from prepare_p2_llm_recovery import training_runner_source, write


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verified_checkpoint(result, dataset):
    run = json.loads((result / "run.json").read_text())
    summary = json.loads((result / "summary.json").read_text())
    progress = summary["progress"]
    if progress["optimizer_updates"] != 5 or progress["finished"]:
        raise ValueError("Expected five successful updates and an unfinished epoch")
    checkpoint = (result / run["checkpoint"]).resolve()
    if not checkpoint.is_relative_to(result.resolve()):
        raise ValueError("Checkpoint path escapes result directory")
    saved = json.loads((checkpoint / "progress.json").read_text())
    manifest = json.loads((dataset / "manifest.json").read_text())
    if saved["progress"] != progress or saved["provenance"] != run["provenance"]:
        raise ValueError("Training checkpoint provenance/progress differs")
    if manifest != saved["provenance"]["bundle"]:
        raise ValueError("Training bundle differs from the completed smoke")
    for name, expected in manifest["files_sha256"].items():
        if digest(dataset / name) != expected:
            raise ValueError("Training source/data bytes changed")
    files = ("adapter_model.safetensors", "training.pt", "progress.json")
    if any(not (checkpoint / name).is_file() for name in files):
        raise ValueError("Incomplete optimizer/adapter/RNG checkpoint")
    return checkpoint, {name: digest(checkpoint / name) for name in files}


def prepare(job_id, prior_id):
    prior = Path("outputs/kaggle") / prior_id
    checkpoint, hashes = verified_checkpoint(
        prior / "results/lora-smoke", prior / "dataset"
    )
    output = Path("outputs/kaggle") / job_id
    tracked = Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh continuation job ID")
    output.mkdir(parents=True)
    tracked.mkdir(parents=True)
    notebook = json.loads((prior / "kernel/notebook.ipynb").read_text())
    for cell in notebook["cells"][:2]:
        source = "".join(cell["source"]).replace(prior_id, job_id)
        source = source.replace(
            "3600 - (time.monotonic() - started)",
            "10800 - (time.monotonic() - started)",
        )
        cell["source"] = source.splitlines(keepends=True)
        cell["outputs"] = []
        cell["execution_count"] = None
    stage = """import hashlib
expected = EXPECTED_HASHES
candidates = []
for progress_path in INPUT.rglob("progress.json"):
    parent = progress_path.parent
    if all((parent / name).is_file() for name in expected):
        actual = {}
        for name in expected:
            with (parent / name).open("rb") as handle:
                actual[name] = hashlib.file_digest(handle, "sha256").hexdigest()
        if actual == expected:
            candidates.append(parent)
assert len(candidates) == 1, "Expected exactly one verified source checkpoint"
resume = candidates[0]
env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1",
           TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
for output_name, stop_after in [("lora-stage50", 50), ("lora-epoch", None)]:
    output = WORK / output_name
    command = [sys.executable, str(BUNDLE / "train_lora_cuda.py"), "--bundle", str(BUNDLE),
               "--model", str(MODEL), "--output", str(output), "--resume", str(resume)]
    if stop_after is not None:
        command.extend(["--stop-after", str(stop_after)])
    result = run_training(command, output=output, log_path=WORK / (output_name + ".log"), cwd=BUNDLE, env=env)
    assert result.returncode == 0, "Training stopped; retain all saved boundaries"
    summary = json.loads((output / "summary.json").read_text())
    progress = summary["progress"]
    assert progress["optimizer_updates"] >= (stop_after or 50)
    assert math.isfinite(summary["peak_memory_gib"])
    if stop_after is None:
        assert progress["finished"] and math.isfinite(progress["best_loss"])
    record = json.loads((output / "run.json").read_text())
    resume = output / record["checkpoint"]
    print({"stage": output_name, "optimizer_updates": progress["optimizer_updates"],
           "finished": progress["finished"], "best_loss": progress["best_loss"]})
""".replace("EXPECTED_HASHES", repr(hashes))
    stage = training_runner_source(10800) + "\n" + stage
    notebook["cells"] = notebook["cells"][:2] + [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": stage.splitlines(keepends=True),
        }
    ]
    for cell in notebook["cells"]:
        compile("".join(cell["source"]), job_id, "exec")
    write(tracked / "notebook.ipynb", notebook)
    metadata = json.loads((prior / "kernel/kernel-metadata.json").read_text())
    owner = metadata["id"].split("/")[0]
    prior_kernel = metadata["id"]
    metadata.update(
        id=f"{owner}/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        kernel_sources=[prior_kernel],
    )
    portable = json.loads(json.dumps(metadata).replace(owner + "/", "<KAGGLE_OWNER>/"))
    write(tracked / "kernel-metadata.json", portable)
    print(
        json.dumps(
            {
                "job": job_id,
                "resume_checkpoint": checkpoint.name,
                "gpu_budget_seconds": 10800,
                "training_bundle_unchanged": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--prior-id", required=True)
    args = parser.parse_args()
    prepare(args.job_id, args.prior_id)
