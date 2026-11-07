"""Prepare user-authorized main-FT public inference from frozen PIPELINE-01."""

import argparse
import ast
import copy
import hashlib
import json
import re
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from cuda_llm_handoff import export_binding
from stage_kaggle_llm import staged_manifest

from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

ASR_SOURCE = "thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01"
ASR_SUFFIX = "asr-lora-result/merged-asr/model.safetensors"
DISCLAIMER = "Main checkpoint000200 + ASR2 + E5: chưa được đánh giá trên dev-A Kaggle; submission theo yêu cầu trực tiếp người dùng, không phải BEST."


def json_digest(value):
    return hashlib.sha256(
        (
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ).encode()
    ).hexdigest()


def prepare_setup(previous, setup):
    """Keep direct-script imports consistent with audited ASR and LLM support."""
    shutil.copytree(previous, setup)
    for name in (
        "materialize_cuda_package.py",
        "cuda_asr_handoff.py",
        "cuda_llm_handoff.py",
    ):
        shutil.copy2(Path("scripts") / name, setup / name)


def selected_ids(ids, part):
    if len(ids) != 634 or len(set(ids)) != 634:
        raise ValueError("Require all 634 unique official public IDs")
    if part == "smoke":
        return ids[:5]
    index = int(part)
    if index not in (0, 1, 2):
        raise ValueError("Select smoke or one of three shards")
    return ids[len(ids) * index // 3 : len(ids) * (index + 1) // 3]


def prepare_selection(root, target, part):
    source = root / "public_test"
    rows = read_jsonl(source / "public_test.jsonl")
    ids = selected_ids([r["id"] for r in rows], part)
    chosen = [r for r in rows if r["id"] in set(ids)]
    for row in chosen:
        if {"label", "final_state", "audio_text"} & row.keys():
            raise ValueError("Public supervision is forbidden")
        for turn in row.get("history", []):
            if {"label", "final_state"} & turn.keys() or (
                turn.get("role") == "user" and {"text", "audio_text"} & turn.keys()
            ):
                raise ValueError("Public history supervision is forbidden")
    folder = target / "public_test"
    folder.mkdir(parents=True)
    (folder / "public_test.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in chosen)
    )
    for name in ("public_test_tools_catalog.json", "sample_submission.jsonl"):
        shutil.copy2(source / name, folder / name)
    shutil.copytree(
        source / "zaic_tools",
        folder / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for ref in sorted({ref for row in chosen for ref in audio_references(row)}):
        audio = audio_path(root, "public_test", ref)
        destination = folder / ref
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(audio, destination)
    for sid in ids:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            raise ValueError("Unsafe public ID")
        shutil.copytree(
            source / "public_test_environment" / sid,
            folder / "public_test_environment" / sid,
        )
    return {
        "part": part,
        "index": None if part == "smoke" else int(part),
        "count": 3,
        "samples": len(ids),
        "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "dataset_sha256": digest(folder / "public_test.jsonl"),
        "original_dataset_sha256": digest(source / "public_test.jsonl"),
    }


def prepare(root, output, owner, part, job_id):
    if output.exists() or not re.fullmatch(r"[a-z0-9-]{1,45}", job_id):
        raise ValueError("Require a fresh output and safe job ID")
    previous = Path("outputs/kaggle/v7-a-pub-asr2-trial-01/payload")
    original = json.loads((previous / "package/package.json").read_text())
    original_notebook = Path("notebooks/pipeline-01/lifemate-pipeline-01.ipynb")
    notebook = json.loads(original_notebook.read_text())
    setup_source = "".join(notebook["cells"][1]["source"])
    assignments = {
        n.targets[0].id: n.value
        for n in ast.parse(setup_source).body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
    }
    pins = json.loads(ast.literal_eval(assignments["PINS"].args[0]))
    if digest(previous / "package/package.json") != pins["template_sha256"]:
        raise ValueError("Frozen PIPELINE-01 template changed")
    requests = json.loads(Path("outputs/handoff/candidates.json").read_text())[
        "submission_requests"
    ]
    request = next(r for r in requests if r["id"] == "user-main-ft-submission-01")
    verified = request["verified_export"]
    export = Path(verified["metadata_directory"])
    record = json.loads((export / "run.json").read_text())
    download = json.loads((export / "download-manifest.json").read_text())
    if (
        digest(export / "run.json") != verified["run_sha256"]
        or digest(export / "download-manifest.json")
        != verified["download_manifest_sha256"]
        or record != download["conversion"]
        or record["saved_tensor_elements"] != 4539265536
        or record["combined_with_declared_asr"] >= 6000000000
        or verified["kaggle_source"]["private"] is not True
    ):
        raise ValueError("Selected private export evidence differs")
    best = {
        "llm": {
            "model_key": original["model_key"],
            "precision": "float16",
            "adapter": None,
            "fine_tuned": True,
            "base_model": record["base_model"],
            "base_revision": record["base_revision"],
            "training_run": request["target_training_run"],
            "training_run_sha256": record["training_run_sha256"],
            "selected_checkpoint": "checkpoint-000200",
            "handoff_id": "llm-ft-main-01",
            "export_run_sha256": verified["run_sha256"],
        }
    }
    spec = export_binding(best, original, record, verified["download_manifest_sha256"])
    payload = output / "payload"
    package = payload / "package"
    for name, expected in original["files_sha256"].items():
        if name.endswith(".safetensors"):
            continue
        source_file = previous / "package" / name
        if digest(source_file) != expected:
            raise ValueError("Frozen inference source changed: " + name)
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, target)
    meta = copy.deepcopy(original)
    meta["best_id"] = "sub-main-e5-01-user-request-not-BEST"
    meta["merged_checkpoints"]["model"] = spec
    for name in ("cuda_llm_handoff.py", "stage_kaggle_llm.py", "cuda_asr_handoff.py"):
        shutil.copy2(Path("scripts") / name, package / "scripts" / name)
        meta["files_sha256"]["scripts/" + name] = digest(package / "scripts" / name)
    atomic_json(package / "package.json", meta)
    setup = payload / "setup"
    prepare_setup(previous / "setup", setup)
    staged = staged_manifest(meta)
    sealed = copy.deepcopy(staged)
    sealed["requires_model_download"] = False
    sealed["template_sha256"] = json_digest(staged)
    sealed["files_sha256"] = dict(sorted(sealed["files_sha256"].items()))
    atomic_json(output / "expected-package.json", sealed)
    selection = prepare_selection(root, payload / "public-input", part)
    plan = json.loads((previous / "public-plan.json").read_text())
    plan.update(
        job_id=job_id,
        selection=selection,
        smoke_only=part == "smoke",
        best_id=meta["best_id"],
        quality_gate_passed=False,
        disclaimer=DISCLAIMER,
        trial_authorization={
            "user_approved": True,
            "request_id": request["id"],
            "scope": "public5-then-three-shards",
            "promote_best": False,
        },
    )
    atomic_json(payload / "public-plan.json", plan)
    external = {
        "package/models/asr/model.safetensors": {
            "source_suffix": ASR_SUFFIX,
            "sha256": pins["asr_checkpoint_sha256"],
        }
    }
    manifest = {
        "kind": "public-main-e5-S",
        "files_sha256": {
            str(p.relative_to(payload)): digest(p)
            for p in sorted(payload.rglob("*"))
            if p.is_file()
        },
    }
    manifest["files_sha256"].update(
        {name: value["sha256"] for name, value in external.items()}
    )
    atomic_json(payload / "kaggle-manifest.json", manifest)
    pins.update(
        template_sha256=json_digest(meta),
        package_sha256=json_digest(sealed),
        model_sha256={
            k: v
            for k, v in sealed["files_sha256"].items()
            if k.endswith(".safetensors")
        },
        llm_export_run_sha256=verified["run_sha256"],
        llm_checkpoint="checkpoint-000200",
    )
    notebook = build_notebook(
        notebook, setup_source, assignments, pins, external, job_id, part
    )
    kernel, dataset = output / "kernel", output / "dataset"
    kernel.mkdir()
    dataset.mkdir()
    atomic_json(kernel / "notebook.ipynb", notebook)
    dataset_id = owner + "/data-" + job_id
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": owner + "/" + job_id,
            "title": job_id,
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [dataset_id],
            "kernel_sources": [ASR_SOURCE, verified["kaggle_source"]["ref"]],
            "competition_sources": [],
        },
    )
    atomic_json(
        dataset / "dataset-metadata.json",
        {
            "id": dataset_id,
            "title": "data-" + job_id,
            "licenses": [{"name": "other"}],
            "description": DISCLAIMER
            + " Private public inputs/audio/environments; no labels, final states, dev-B or validation. Weights remain on Kaggle.",
        },
    )
    with tarfile.open(dataset / "sub-main-bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    result = {
        "id": job_id,
        "session": "S",
        "status": "prepared",
        "selection": selection,
        "pins": pins,
        "config": meta["config"],
        "backend": plan["backend"],
        "model": spec,
        "notebook_sha256": digest(kernel / "notebook.ipynb"),
        "archive_sha256": digest(dataset / "sub-main-bundle.tar.gz"),
        "pipeline_notebook_sha256": digest(original_notebook),
        "disclaimer": DISCLAIMER,
        "gpu": "Tesla T4 x2",
        "dtype": "float16",
        "wall_limit_seconds": 12600,
        "model_loaded_on_mac": False,
        "llm_weights_downloaded_to_mac": False,
    }
    atomic_json(output / "run.json", result)
    return result


def build_notebook(notebook, source, assignments, pins, external, job_id, part):
    prefix = Path("scripts/kaggle_inputs.py").read_text()
    prefix += "\nimport types\n_input_module = types.ModuleType('kaggle_inputs')\n_input_module.__dict__.update(globals())\nsys.modules['kaggle_inputs'] = _input_module\n"
    public_source = Path("scripts/submission_public_input.py").read_text()
    prefix += "\n\n".join(
        ast.get_source_segment(public_source, node)
        for node in ast.parse(public_source).body
        if isinstance(node, ast.FunctionDef)
    )
    prefix += f"""\nimport time
STARTED = time.monotonic()
WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / {job_id!r}
prepared = prepare_public_input(INPUT, TEMP, {external!r})
BUNDLE = prepared["bundle"]
config = prepared["config"]
plan = json.loads((BUNDLE / "public-plan.json").read_text())
assert plan["trial_authorization"]["user_approved"] is True
"""
    tail = source[source.index("PINS = json.loads") :]
    old_pins = ast.get_source_segment(source, assignments["PINS"])
    tail = tail.replace(old_pins, repr(pins), 1)
    tail = tail.replace(
        "SMOKE_LIMIT = None", "SMOKE_LIMIT = " + ("5" if part == "smoke" else "None")
    )
    tail = tail.replace(
        'GATE_STATUS = "chưa qua cổng timeout"', "GATE_STATUS = " + repr(DISCLAIMER)
    )
    notebook["cells"][0]["source"] = ["# lifemate-sub-main-e5\n", DISCLAIMER + "\n"]
    notebook["cells"][1]["source"] = (
        (prefix + tail)
        .replace("PIPELINE-01", "lifemate-sub-main-e5")
        .splitlines(keepends=True)
    )
    notebook["cells"][1]["metadata"]["tags"] = ["lifemate-preflight"]
    execute = "".join(notebook["cells"][2]["source"])
    execute = execute.replace(
        "from kaggle_submission_job import inference_command, stage\n",
        "from kaggle_submission_job import inference_command\n",
    )
    marker = 'requirements = [f"{name}=={version}" for name, version in device["packages"].items()]'
    bounded_stage = """import signal
import subprocess

def stage(command, log, env):
    remaining = 12600 - (time.monotonic() - STARTED)
    if remaining <= 0:
        raise TimeoutError("Shard wall limit reached")
    with log.open("x") as handle:
        process = subprocess.Popen(command, env=env, stdout=handle,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            status = process.wait(timeout=remaining)
        except BaseException:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
    if status:
        raise RuntimeError(f"Stage {log.name} failed with exit {status}")

"""
    if marker not in execute:
        raise ValueError("Unsupported pipeline installation cell")
    execute = execute.replace(marker, bounded_stage + marker, 1)
    marker = 'stage(\n    [\n        sys.executable,\n        str(prepared["setup"] / "materialize_cuda_package.py"),'
    staging = """stage(
    [sys.executable, str(PACKAGE / "scripts/stage_kaggle_llm.py"),
     "--package", str(PACKAGE), "--input-root", str(INPUT)],
    WORK / "main-staging.log", env,
)
"""
    if marker not in execute:
        raise ValueError("Unsupported pipeline materialization cell")
    execute = execute.replace(marker, staging + marker, 1)
    execute += """\nstage([sys.executable, "-m", "pip", "freeze"], WORK / "requirements-measured.txt", env)
"""
    notebook["cells"][2]["source"] = execute.replace(
        "PIPELINE-01", "lifemate-sub-main-e5"
    ).splitlines(keepends=True)
    receipt = "".join(notebook["cells"][3]["source"])
    receipt = receipt.replace("PIPELINE-01", "lifemate-sub-main-e5").replace(
        "pipeline-01-summary.json", "sub-main-e5-summary.json"
    )
    receipt += '\nprint(json.dumps({"elapsed_seconds": time.monotonic() - STARTED}))\n'
    notebook["cells"][3]["source"] = receipt.splitlines(keepends=True)
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            cell.update(outputs=[], execution_count=None)
            compile("".join(cell["source"]), "notebook", "exec")
    return notebook


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--part", choices=("smoke", "0", "1", "2"), required=True)
    p.add_argument("--job-id", required=True)
    args = p.parse_args()
    result = prepare(args.root, args.output, args.owner, args.part, args.job_id)
    print(
        json.dumps(
            {
                "id": result["id"],
                "selection": result["selection"],
                "model_loaded": False,
            }
        )
    )


if __name__ == "__main__":
    main()
