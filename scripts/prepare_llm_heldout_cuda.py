"""Stage verified heldout-selected adapters for a private CUDA comparison."""

import argparse
import json
import shutil
from pathlib import Path

from compare_llm_heldout_cuda import verify_input
from export_selected_llm_lora import selected_checkpoint
from prepare_llm_heldout_comparison import matched_rows
from prepare_p2_llm_continuation import digest
from prepare_p2_llm_recovery import write


def read(path):
    return json.loads(Path(path).read_text())


def prepare(job_id, run_ids, comparison, limit=None):
    for name in (job_id, *run_ids):
        if Path(name).name != name or name in {"", ".", ".."}:
            raise ValueError("Use direct job IDs")
    if not run_ids or len(run_ids) > 2 or len(set(run_ids)) != len(run_ids):
        raise ValueError("Use one smoke candidate or two distinct selected adapters")
    if comparison.is_absolute() or ".." in comparison.parts:
        raise ValueError("Use repository-relative comparison input")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= 2):
        raise ValueError("Smoke evaluates one or two examples")
    output, tracked = Path("outputs/kaggle") / job_id, Path("kaggle/jobs") / job_id
    if output.exists() or tracked.exists():
        raise ValueError("Use a fresh comparison job")
    common = read(comparison / "run.json")
    bundles = [Path(value) for value in common["source_bundles"]]
    rows, evidence = matched_rows(*bundles)
    if any(common[k] != evidence[k] for k in evidence):
        raise ValueError("Common heldout provenance differs")
    for name, expected in common["files_sha256"].items():
        if Path(name).name != name or digest(comparison / name) != expected:
            raise ValueError("Common heldout bytes differ")
    actual_rows = [
        json.loads(line)
        for line in (comparison / "train-heldout.jsonl").read_text().splitlines()
    ]
    if actual_rows != rows:
        raise ValueError("Require the exact common original-train heldout")
    candidates, checkpoints = [], []
    for index, ident in enumerate(run_ids):
        prior = Path("outputs/kaggle") / ident
        bundle, result = prior / "dataset", prior / "results/lora-epoch"
        if digest(bundle / "manifest.json") not in common["source_manifests_sha256"]:
            raise ValueError(
                "Candidate training bundle differs from comparison sources"
            )
        record, selected, hashes = selected_checkpoint(result, bundle)
        if record.get("status") != "complete" or not record["progress"]["finished"]:
            raise ValueError("Candidate must finish its epoch before comparison")
        candidates.append(
            {
                "id": ident,
                "checkpoint": selected.name,
                "adapter_dir": f"candidates/{index}",
                "checkpoint_sha256": hashes,
                "training_run_sha256": digest(result / "run.json"),
                "provenance": record["provenance"],
                "gpu": record["gpu"],
                "native_heldout_loss": record["progress"]["best_loss"],
            }
        )
        checkpoints.append(selected)
    source = Path("outputs/kaggle") / run_ids[0]
    # The source epoch's config job ID identifies its immutable five-update smoke.
    smoke_id = read(source / "dataset/config.json")["job_id"]
    notebook_source = Path("outputs/kaggle") / smoke_id
    notebook = read(notebook_source / "kernel/notebook.ipynb")
    metadata = read(notebook_source / "kernel/kernel-metadata.json")
    if metadata.get("is_private") is not True:
        raise ValueError("Private notebook required")
    if "--resume" in "".join(notebook["cells"][0]["source"]):
        raise ValueError("Use the original smoke setup without resume inputs")
    portable = output / "portable"
    shutil.copytree(source / "dataset", portable / "training")
    directory = portable / "heldout-evaluation"
    directory.mkdir()
    for name in ("train-heldout.jsonl", "partition.json", "original-train-only.json"):
        shutil.copy2(comparison / name, directory / name)
    shutil.copy2(
        Path(__file__).with_name("compare_llm_heldout_cuda.py"),
        directory / "runtime.py",
    )
    for candidate, selected in zip(candidates, checkpoints):
        target = directory / candidate["adapter_dir"]
        target.mkdir(parents=True)
        for name in (
            "adapter_config.json",
            "adapter_model.safetensors",
            "progress.json",
        ):
            shutil.copy2(selected / name, target / name)
    spec = {
        "kind": "original-train-heldout-cuda-input",
        "candidates": candidates,
        "bundle_manifest_sha256": digest(portable / "training/manifest.json"),
        "comparison_run_sha256": digest(comparison / "run.json"),
        "examples": common["examples"],
        "max_seq_length": common["max_seq_length"],
        "files_sha256": {
            str(p.relative_to(directory)): digest(p)
            for p in directory.rglob("*")
            if p.is_file()
        },
    }
    write(directory / "run.json", spec)
    verify_input(directory, portable / "training")
    setup = "".join(notebook["cells"][0]["source"]).replace(smoke_id, job_id)
    setup = setup.replace("\nimport math\n", "\n")
    setup += f"""
evaluation_inputs = {{p.parent.resolve() for root in (INPUT, TEMP) for p in root.rglob("run.json")
                     if p.parent.name == "heldout-evaluation" and sha256_file(p) == {digest(directory / "run.json")!r}}}
if len(evaluation_inputs) != 1:
    raise ValueError("Exact evaluation input missing or ambiguous")
EVALUATION = evaluation_inputs.pop()
evaluation_input = json.loads((EVALUATION / "run.json").read_text())
if sha256_file(EVALUATION / "runtime.py") != evaluation_input["files_sha256"]["runtime.py"]:
    raise ValueError("Evaluation runtime hash differs")
import importlib.util

evaluation_spec = importlib.util.spec_from_file_location("heldout_input_check", EVALUATION / "runtime.py")
evaluation_runtime = importlib.util.module_from_spec(evaluation_spec)
evaluation_spec.loader.exec_module(evaluation_runtime)
evaluation_runtime.verify_input(EVALUATION, BUNDLE)
"""
    notebook["cells"][0]["source"] = setup.splitlines(keepends=True)
    install = "".join(notebook["cells"][1]["source"]).replace(smoke_id, job_id)
    notebook["cells"][1]["source"] = install.splitlines(keepends=True)
    stage = """env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
command = [sys.executable, str(EVALUATION / "runtime.py"), "--input", str(EVALUATION), "--bundle", str(BUNDLE), "--model", str(MODEL), "--output", str(WORK / "heldout-result")]
"""
    if limit is not None:
        stage += f'command += ["--limit", "{limit}"]\n'
    stage += """with (WORK / "heldout.log").open("x") as log:
    run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
print(json.loads((WORK / "heldout-result/summary.json").read_text()))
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
    owner = metadata["id"].split("/")[0]
    metadata = json.loads(json.dumps(metadata).replace(owner + "/", "<KAGGLE_OWNER>/"))
    metadata.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[f"<KAGGLE_OWNER>/lifemate-{job_id}"],
        kernel_sources=[],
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
        "candidates": run_ids,
        "examples": min(limit or common["examples"], common["examples"]),
        "model_loaded": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--run", action="append", required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    print(json.dumps(prepare(args.job_id, args.run, args.comparison, args.limit)))
