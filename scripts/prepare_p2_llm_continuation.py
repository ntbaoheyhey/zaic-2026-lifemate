"""Resume a verified QLoRA boundary, retaining its best checkpoint and provenance."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from prepare_p2_llm_recovery import training_runner_source, write

CHECKPOINT_FILES = (
    "adapter_model.safetensors",
    "adapter_config.json",
    "training.pt",
    "progress.json",
)


def checkpoint_files(checkpoint):
    if any(not (checkpoint / name).is_file() for name in CHECKPOINT_FILES):
        raise ValueError("Incomplete optimizer/adapter/RNG checkpoint")
    return {name: digest(checkpoint / name) for name in CHECKPOINT_FILES}


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verified_checkpoint(result, dataset):
    run = json.loads((result / "run.json").read_text())
    checkpoint = (result / run["checkpoint"]).resolve()
    if checkpoint.parent != result.resolve():
        raise ValueError("Checkpoint path escapes result directory")
    saved = json.loads((checkpoint / "progress.json").read_text())
    progress = saved["progress"]
    if progress["optimizer_updates"] < 1 or progress["finished"]:
        raise ValueError("Expected a successful boundary in an unfinished epoch")
    manifest = json.loads((dataset / "manifest.json").read_text())
    observed = run.get("progress", progress)
    if (
        observed["cursor"] < progress["cursor"]
        or observed["optimizer_updates"] < progress["optimizer_updates"]
        or observed.get("finished")
        or saved["provenance"] != run["provenance"]
    ):
        raise ValueError("Training checkpoint provenance/progress differs")
    if manifest != saved["provenance"]["bundle"]:
        raise ValueError("Training bundle differs from the completed smoke")
    for name, expected in manifest["files_sha256"].items():
        if digest(dataset / name) != expected:
            raise ValueError("Training source/data bytes changed")
    return checkpoint, checkpoint_files(checkpoint)


def verified_best(result, checkpoint):
    saved = json.loads((checkpoint / "progress.json").read_text())
    progress = saved["progress"]
    name = progress.get("best_checkpoint")
    if not name:
        if progress.get("best_loss") is not None:
            raise ValueError("Best loss exists without a selected checkpoint")
        return None, None
    best = (result / name).resolve()
    if best.parent != result.resolve() or best.name != name:
        raise ValueError("Best checkpoint path escapes result directory")
    record = json.loads((best / "progress.json").read_text())
    if (
        record["provenance"] != saved["provenance"]
        or record["progress"].get("best_checkpoint") != name
        or record["progress"]["best_loss"] != progress["best_loss"]
        or record["progress"]["optimizer_updates"] > progress["optimizer_updates"]
    ):
        raise ValueError("Selected best checkpoint differs from resumed progress")
    return name, checkpoint_files(best)


def prepare(job_id, prior_id, result_name="lora-smoke", budget_seconds=39600):
    if type(budget_seconds) is not int or not 600 <= budget_seconds <= 39600:
        raise ValueError("Use a 10-minute to 11-hour session budget")
    for name in (job_id, prior_id, result_name):
        if name in {"", ".", ".."} or Path(name).name != name:
            raise ValueError("Job and result names must be direct children")
    prior = Path("outputs/kaggle") / prior_id
    result = prior / "results" / result_name
    checkpoint, hashes = verified_checkpoint(result, prior / "dataset")
    best_name, best_hashes = verified_best(result, checkpoint)
    output = Path("outputs/kaggle") / job_id
    tracked = Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh continuation job ID")
    output.mkdir(parents=True)
    tracked.mkdir(parents=True)
    notebook = json.loads((prior / "kernel/notebook.ipynb").read_text())
    for cell in notebook["cells"][:2]:
        source = "".join(cell["source"]).replace(prior_id, job_id)
        source = re.sub(
            r"\d+ - \(time\.monotonic\(\) - started\)",
            f"{budget_seconds} - (time.monotonic() - started)",
            source,
        )
        cell["source"] = source.splitlines(keepends=True)
        cell["outputs"] = []
        cell["execution_count"] = None
    stage = (
        """import hashlib
import shutil
def locate(expected):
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
    assert candidates, "Verified source checkpoint missing"
    return sorted(candidates)[0]
resume = locate(EXPECTED_HASHES)
output = WORK / "lora-epoch"
best_hashes = BEST_HASHES
if best_hashes:
    best = locate(best_hashes)
    shutil.copytree(best, output / BEST_NAME)
env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1",
           TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
command = [sys.executable, str(BUNDLE / "train_lora_cuda.py"), "--bundle", str(BUNDLE),
               "--model", str(MODEL), "--output", str(output), "--resume", str(resume)]
result = run_training(command, output=output, log_path=WORK / "lora-epoch.log", cwd=BUNDLE, env=env)
assert result.returncode == 0, "Training stopped; retain all saved boundaries"
summary = json.loads((output / "summary.json").read_text())
progress = summary["progress"]
assert math.isfinite(summary["peak_memory_gib"])
assert progress["finished"] and math.isfinite(progress["best_loss"])
assert (output / progress["best_checkpoint"] / "adapter_model.safetensors").is_file()
print({"optimizer_updates": progress["optimizer_updates"], "finished": progress["finished"], "best_loss": progress["best_loss"]})
""".replace("EXPECTED_HASHES", repr(hashes))
        .replace("BEST_HASHES", repr(best_hashes))
        .replace("BEST_NAME", repr(best_name))
    )
    stage = training_runner_source(budget_seconds) + "\n" + stage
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
                "gpu_budget_seconds": budget_seconds,
                "training_bundle_unchanged": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--prior-id", required=True)
    parser.add_argument("--result-name", default="lora-smoke")
    parser.add_argument("--budget-seconds", type=int, default=39600)
    args = parser.parse_args()
    prepare(args.job_id, args.prior_id, args.result_name, args.budget_seconds)
