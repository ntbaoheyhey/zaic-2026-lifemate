"""Prepare an isolated private QLoRA retry without changing CUDA session files."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from p2_train_lora_cuda import quantization_mode


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def training_runner_source(budget_seconds):
    if type(budget_seconds) is not int or not 0 < budget_seconds <= 43200:
        raise ValueError("Invalid Kaggle training budget")
    return """def run_training(command, *, output, log_path, cwd, env):
    seen = 0
    def report_updates():
        nonlocal seen
        path = output / "updates.jsonl"
        if not path.exists():
            return
        lines = path.read_text().splitlines()
        for line in lines[seen:]:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                break
            print({"training_progress": {key: event.get(key) for key in
                   ("step", "optimizer_updates", "loss", "loss_scale", "seconds",
                    "optimizer_update_skipped", "peak_gib_per_device")}}, flush=True)
            seen += 1
    with log_path.open("x") as log:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                   stderr=subprocess.STDOUT)
        while process.poll() is None:
            report_updates()
            if time.monotonic() - started >= BUDGET_SECONDS:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                report_updates()
                raise TimeoutError("Training budget ended; saved checkpoints retained")
            time.sleep(5)
        report_updates()
        return process
""".replace("BUDGET_SECONDS", str(budget_seconds))


def prepare(job_id, linear_backend="torch", max_seq_length=6144, budget_seconds=3600):
    observer_source = training_runner_source(budget_seconds)
    if linear_backend not in {"torch", "fla"} or max_seq_length not in {6144, 8072}:
        raise ValueError("Unsupported recovery backend or audited sequence cap")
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
    if linear_backend == "fla":
        trainer = dataset / "train_lora_cuda.py"
        source_text = trainer.read_text()
        marker = "from p2_training_runtime import"
        if source_text.count(marker) != 1:
            raise ValueError("Unexpected training-runtime import")
        trainer.write_text(source_text.replace(marker, "from p2_fla_runtime import", 1))
        shutil.copy2("scripts/p2_fla_runtime.py", dataset / "p2_fla_runtime.py")
        with (dataset / "requirements.txt").open("a") as handle:
            handle.write("flash-linear-attention==0.6.0\nfla-core==0.6.0\n")
    config = json.loads((dataset / "config.json").read_text())
    config.update(
        job_id=job_id,
        cuda_attention="memory-efficient",
        initial_loss_scale=128,
        max_seq_length=max_seq_length,
    )
    if linear_backend == "fla":
        config["linear_attention_backend"] = "fla-0.6.0"
    quantization_mode(config)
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
            "900 - (time.monotonic() - started)",
            f"{budget_seconds} - (time.monotonic() - started)",
        )
        cell["source"] = source_text.splitlines(keepends=True)
        cell["outputs"] = []
        cell["execution_count"] = None
        compile(source_text, job_id, "exec")
    old = """with (WORK / "smoke.log").open("x") as log:
    result = run_stage(
        command, cwd=BUNDLE, env=env, stdout=log, stderr=subprocess.STDOUT, check=False
    )"""
    stage = "".join(notebook["cells"][-1]["source"])
    if old not in stage:
        raise ValueError("Unexpected notebook training invocation")
    stage = (
        observer_source
        + "\n"
        + stage.replace(
            old,
            'result = run_training(command, output=OUTPUT, log_path=WORK / "smoke.log", cwd=BUNDLE, env=env)',
            1,
        )
    )
    notebook["cells"][-1]["source"] = stage.splitlines(keepends=True)
    compile(stage, job_id, "exec")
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
                "budget_seconds": budget_seconds,
                "dataset": str(dataset),
                "training_examples_unchanged": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument(
        "--linear-attention-backend", choices=["torch", "fla"], default="torch"
    )
    parser.add_argument(
        "--max-seq-length", choices=[6144, 8072], type=int, default=6144
    )
    parser.add_argument("--budget-seconds", type=int, default=3600)
    args = parser.parse_args()
    prepare(
        args.job_id,
        args.linear_attention_backend,
        args.max_seq_length,
        args.budget_seconds,
    )
