"""Prepare a weights-free private export notebook using a prior kernel output."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from export_selected_llm_lora import selected_checkpoint
from prepare_p2_llm_continuation import digest
from prepare_p2_llm_recovery import write


def prepare(job_id, train_run, smoke):
    for name in (job_id, train_run):
        if Path(name).name != name or name in {"", ".", ".."}:
            raise ValueError("Use direct job IDs")
    prior = Path("outputs/kaggle") / train_run
    bundle, result = prior / "dataset", prior / "results/lora-epoch"
    record, checkpoint, hashes = selected_checkpoint(result, bundle)
    if record["status"] != "complete" or not record["progress"]["finished"]:
        raise ValueError("Require a completed training epoch")
    output, tracked = Path("outputs/kaggle") / job_id, Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh export job")
    portable = output / "portable"
    shutil.copytree(bundle, portable / "training")
    code = portable / "export-code"
    files = subprocess.check_output(
        ["git", "ls-files", "scripts/*.py", "src/lifemate/*.py"], text=True
    ).splitlines()
    files.append("scripts/kaggle_llm_export.py")
    for name in sorted(set(files)):
        target = code / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(name, target)
    spec = {
        "training_run_sha256": digest(result / "run.json"),
        "checkpoint": checkpoint.name,
        "checkpoint_sha256": hashes,
        "files_sha256": {
            str(p.relative_to(code)): digest(p) for p in code.rglob("*.py")
        },
    }
    write(code / "export-input.json", spec)
    smoke_id = json.loads((bundle / "config.json").read_text())["job_id"]
    base = Path("outputs/kaggle") / smoke_id / "kernel"
    notebook = json.loads((base / "notebook.ipynb").read_text())
    setup = "".join(notebook["cells"][0]["source"]).replace(smoke_id, job_id)
    setup = setup.replace("\nimport math\n", "\n")
    setup += f"""
export_inputs = {{p.resolve() for root in (INPUT, TEMP)
                 for p in root.rglob("export-input.json")
                 if sha256_file(p) == {digest(code / "export-input.json")!r}}}
if len(export_inputs) != 1:
    raise ValueError("Exact export runtime missing or ambiguous")
EXPORT_SPEC = export_inputs.pop()
EXPORT_CODE = EXPORT_SPEC.parent
export_spec = json.loads(EXPORT_SPEC.read_text())
verify_files(EXPORT_CODE, "export-input.json")
sys.path[:0] = [str(EXPORT_CODE / "scripts"), str(EXPORT_CODE / "src")]
from kaggle_llm_export import verify_source
"""
    notebook["cells"][0]["source"] = setup.splitlines(keepends=True)
    install = "".join(notebook["cells"][1]["source"])
    install = "verify_source(INPUT, BUNDLE, export_spec)\n" + install
    install = install.replace("4200 -", ("900" if smoke else "3600") + " -")
    notebook["cells"][1]["source"] = install.splitlines(keepends=True)
    stage = """env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false", PYTHONPATH=str(EXPORT_CODE / "scripts") + os.pathsep + str(EXPORT_CODE / "src"))
command = [sys.executable, str(EXPORT_CODE / "scripts/kaggle_llm_export.py"), "--spec", str(EXPORT_SPEC), "--input-root", str(INPUT), "--bundle", str(BUNDLE), "--base", str(MODEL), "--output", str(WORK / "merged-llm-fp16")]
"""
    if smoke:
        stage += 'command += ["--smoke"]\n'
    stage += """with (WORK / "export.log").open("x") as log:
    run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
run = json.loads((WORK / "merged-llm-fp16/run.json").read_text())
print({key: run.get(key) for key in ("status", "checkpoint", "merged_layers_verified", "saved_tensor_elements", "gpu", "dtype")})
"""
    notebook["cells"] = notebook["cells"][:2] + [
        {
            "cell_type": "code",
            "metadata": {},
            "source": stage.splitlines(keepends=True),
            "outputs": [],
            "execution_count": None,
        }
    ]
    for cell in notebook["cells"]:
        compile("".join(cell["source"]), job_id, "exec")
        cell.update(outputs=[], execution_count=None)
    tracked.mkdir(parents=True)
    write(tracked / "notebook.ipynb", notebook)
    metadata = json.loads((base / "kernel-metadata.json").read_text())
    owner = metadata["id"].split("/")[0]
    metadata = json.loads(json.dumps(metadata).replace(owner + "/", "<KAGGLE_OWNER>/"))
    prior_meta = json.loads((prior / "kernel/kernel-metadata.json").read_text())
    metadata.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[f"<KAGGLE_OWNER>/lifemate-{job_id}"],
        kernel_sources=["<KAGGLE_OWNER>/" + prior_meta["id"].split("/")[-1]],
        is_private=True,
    )
    write(tracked / "kernel-metadata.json", metadata)
    write(
        tracked / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/lifemate-{job_id}",
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    return {
        "job": job_id,
        "smoke": smoke,
        "checkpoint": checkpoint.name,
        "source_run_sha256": spec["training_run_sha256"],
        "model_loaded": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--train-run", required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    print(json.dumps(prepare(args.job_id, args.train_run, args.smoke)))
