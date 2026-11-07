"""Prepare a frozen main-FT audio evaluation using private Kaggle kernel weights."""

import argparse
import ast
import copy
import json
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

from cuda_latency import digest
from cuda_llm_handoff import export_binding
from kaggle_preflight import preflight
from stage_kaggle_llm import staged_manifest
from submission_entrypoint import verify_package

from lifemate.run_io import atomic_json


def epoch_audio_source(frozen, current):
    """Refresh only the audited export verifier, preserving frozen inference."""

    def inference_tree(source):
        tree = ast.parse(source)
        verifiers = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "verify_merged_checkpoint"
        ]
        if len(verifiers) != 1:
            raise ValueError("Require the frozen merged-checkpoint verifier")
        tree.body = [
            node
            for node in tree.body
            if node not in verifiers
            and not (
                isinstance(node, ast.Import)
                and len(node.names) == 1
                and node.names[0].name == "re"
                and node.names[0].asname is None
            )
        ]
        return ast.dump(tree, include_attributes=False)

    if inference_tree(frozen) != inference_tree(current):
        raise ValueError("Epoch verifier refresh would change frozen audio inference")
    return current


def prepare(
    control,
    export_metadata,
    best,
    output,
    job_id,
    kernel_source,
    asr_source,
    *,
    samples=20,
):
    control, export_metadata, output = map(Path, (control, export_metadata, output))
    if samples not in {20, 152} or not re.fullmatch(r"[a-z0-9-]{1,32}", job_id):
        raise ValueError("Use a fresh short job ID and smoke20 or complete152")
    if output.exists():
        raise ValueError("Preserve existing outputs")
    for ref in (kernel_source, asr_source["ref"]):
        if len(ref.split("/")) != 2 or not all(ref.split("/")):
            raise ValueError("Require private owner/kernel references")
    if asr_source.get("private") is not True:
        raise ValueError("ASR source must be private")
    previous = json.loads((control / "run.json").read_text())
    notebook = json.loads((control / "kernel/notebook.ipynb").read_text())
    if digest(control / "kernel/notebook.ipynb") != previous["notebook_sha256"]:
        raise ValueError("Control notebook changed since evaluation")
    original = verify_package(control / "payload/package")
    if best["asr"] != previous["best_snapshot"]["asr"]:
        raise ValueError("The main comparison must preserve control ASR2")
    if any(
        best[k] != previous["best_snapshot"][k]
        for k in ("flags", "inference", "fewshot_bank")
    ):
        raise ValueError("Preserve the control prompt until R supplies audited needs")
    record = json.loads((export_metadata / "run.json").read_text())
    download = json.loads((export_metadata / "download-manifest.json").read_text())
    if (
        digest(export_metadata / "run.json") != best["llm"]["export_run_sha256"]
        or download.get("conversion") != record
    ):
        raise ValueError(
            "Export run and download manifest must describe the same completed export"
        )
    spec = export_binding(
        best, original, record, digest(export_metadata / "download-manifest.json")
    )
    epoch_source = None
    if "epoch_checkpoint_sha256" in record:
        epoch_source = epoch_audio_source(
            (control / "payload/package/scripts/cuda_audio.py").read_text(),
            Path("scripts/cuda_audio.py").read_text(),
        )
    payload = output / "payload"
    shutil.copytree(
        control / "payload",
        payload,
        ignore=shutil.ignore_patterns("*.safetensors", "__pycache__", "*.pyc"),
    )
    package = payload / "package"
    meta = copy.deepcopy(original)
    meta.update(best_id=best["id"], best_commit=best["commit"])
    meta["merged_checkpoints"]["model"] = spec
    # Only verification/staging changes; preserve every inference source byte.
    for name in ("cuda_llm_handoff.py", "stage_kaggle_llm.py", "cuda_asr_handoff.py"):
        target = package / "scripts" / name
        shutil.copy2(Path("scripts") / name, target)
        meta["files_sha256"]["scripts/" + name] = digest(target)
    if epoch_source is not None:
        target = package / "scripts/cuda_audio.py"
        target.write_text(epoch_source)
        meta["files_sha256"]["scripts/cuda_audio.py"] = digest(target)
    shutil.copy2(
        "scripts/materialize_cuda_package.py",
        payload / "setup/materialize_cuda_package.py",
    )
    # Python puts setup/ before PYTHONPATH for the materializer. Refresh the
    # sibling verifier too: a frozen ASR-only copy would shadow the new one.
    shutil.copy2("scripts/cuda_asr_handoff.py", payload / "setup/cuda_asr_handoff.py")
    atomic_json(package / "package.json", meta)
    expected = staged_manifest(meta)
    atomic_json(output / "expected-package.json", expected)
    external = {}
    for name, value in meta["merged_checkpoints"]["asr"]["files_sha256"].items():
        if name.endswith(".safetensors"):
            external["package/" + meta["asr_directory"] + "/" + name] = {
                "source_suffix": asr_source["path"] + "/" + name,
                "sha256": value,
            }
    files = {
        str(p.relative_to(payload)): digest(p)
        for p in payload.rglob("*")
        if p.is_file() and p.name != "kaggle-manifest.json"
    }
    files.update({name: item["sha256"] for name, item in external.items()})
    atomic_json(
        payload / "kaggle-manifest.json",
        {"kind": "cuda-audio-main-ft-v8", "files_sha256": files},
    )
    source = "".join(notebook["cells"][0]["source"])
    marker = "WORK = Path.cwd()"
    if source.count(marker) != 1 or source.count("SAMPLES = 152") != 1:
        raise ValueError("Unsupported control notebook setup")
    source = (
        Path("scripts/kaggle_inputs.py").read_text()
        + "\n"
        + source[source.index(marker) :]
    )
    source = source.replace(previous["id"], job_id).replace(
        "SAMPLES = 152", f"SAMPLES = {samples}"
    )
    source = source.replace(
        'prepare_input(INPUT, TEMP, "audio")',
        f'prepare_input(INPUT, TEMP, "audio", {external!r})',
    )
    source += f"""
from stage_kaggle_llm import locate_export
LLM_EXPORT = locate_export(INPUT, prepared["manifest"]["merged_checkpoints"]["model"])
assert sha256_file(LLM_EXPORT / "download-manifest.json") == {spec["download_manifest_sha256"]!r}
"""
    notebook["cells"][0]["source"] = source.splitlines(keepends=True)
    install = "".join(notebook["cells"][1]["source"])
    marker = 'with (WORK / "setup.log").open("x") as log:'
    if install.count(marker) != 1:
        raise ValueError("Unsupported control materialization stage")
    staging = f"""
with (WORK / "main-staging.log").open("x") as log:
    run_stage([sys.executable, str(PACKAGE / "scripts/stage_kaggle_llm.py"),
               "--package", str(PACKAGE), "--input-root", str(INPUT)],
              env=dict(env, PYTHONPATH=os.pathsep.join([str(PACKAGE / "src"), str(PACKAGE / "scripts")])),
              stdout=log, stderr=subprocess.STDOUT, check=True)
assert sha256_file(PACKAGE / "package.json") == {digest(output / "expected-package.json")!r}
"""
    notebook["cells"][1]["source"] = install.replace(
        marker, staging + marker
    ).splitlines(keepends=True)
    for cell in notebook["cells"]:
        cell.update(outputs=[], execution_count=None)
    kernel, dataset = output / "kernel", output / "dataset"
    kernel.mkdir()
    dataset.mkdir()
    atomic_json(kernel / "notebook.ipynb", notebook)
    metadata = json.loads((control / "kernel/kernel-metadata.json").read_text())
    owner = kernel_source.split("/")[0]
    dataset_id = owner + "/lifemate-" + job_id
    metadata.update(
        id=owner + "/notebook-zaic26-" + job_id,
        title="[Notebook]ZAIC26_" + job_id,
        dataset_sources=[dataset_id],
        kernel_sources=list(dict.fromkeys([asr_source["ref"], kernel_source])),
        is_private=True,
    )
    atomic_json(kernel / "kernel-metadata.json", metadata)
    atomic_json(
        dataset / "dataset-metadata.json",
        {
            "id": dataset_id,
            "title": "[Dataset]ZAIC26_" + job_id,
            "licenses": [{"name": "other"}],
            "description": "Private dev-A inputs, audio and frozen inference source. No labels, final states or uploaded weights.",
        },
    )
    with tarfile.open(dataset / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    result = {
        "id": job_id,
        "status": "PREPARED-AWAITING-PREFLIGHT",
        "session": "P",
        "platform": "kaggle",
        "gpu": "Tesla T4 x2",
        "dtype": "float16",
        "samples": samples,
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "best_id": best["id"],
        "best_snapshot": copy.deepcopy(best),
        "parent_run": previous["id"],
        "input_sha256": previous["input_sha256"],
        "bundle_sha256": previous["bundle_sha256"],
        "frozen_package_sha256": digest(output / "expected-package.json"),
        "frozen_source_sha256": expected["files_sha256"],
        "notebook_sha256": digest(kernel / "notebook.ipynb"),
        "archive_sha256": digest(dataset / "bundle.tar.gz"),
        "merged_checkpoints": expected["merged_checkpoints"],
        "external_weights": external,
        "private": True,
        "model_loaded_on_mac": False,
        "llm_weights_downloaded_to_mac": False,
        "verification_only_refresh": ["scripts/cuda_audio.py"] if epoch_source else [],
        "change": "Selected main FP16 export replaces the LLM; frozen inference logic, ASR2, prompt, IDs, runtime and hard30. Complete-epoch exports additionally refresh only the checkpoint verifier.",
    }
    atomic_json(output / "run.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "control",
        "export-metadata",
        "best",
        "output",
        "asr-source",
        "asr-preflight-input",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--kernel-source", required=True)
    parser.add_argument("--samples", type=int, choices=(20, 152), default=20)
    args = parser.parse_args()
    result = prepare(
        args.control,
        args.export_metadata,
        json.loads(args.best.read_text()),
        args.output,
        args.job_id,
        args.kernel_source,
        json.loads(args.asr_source.read_text()),
        samples=args.samples,
    )
    check = preflight(
        args.output / "kernel/notebook.ipynb",
        args.output / "dataset",
        [args.asr_preflight_input, args.export_metadata],
    )
    atomic_json(args.output / "preflight-ready.json", check)
    result.update(status="PREPARED-NOT-PUSHED", preflight_layouts=len(check["layouts"]))
    atomic_json(args.output / "run.json", result)
    print(
        json.dumps(
            {k: result[k] for k in ("id", "status", "samples", "preflight_layouts")}
        )
    )


if __name__ == "__main__":
    main()
