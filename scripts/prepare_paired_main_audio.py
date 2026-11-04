"""Freeze v9 main E5 and fewshot0 into one private control-matched notebook."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from prepare_merged_llm_audio import prepare
from stage_kaggle_llm import staged_manifest

from lifemate.run_io import atomic_json


def add_pair(output, runtime):
    output = Path(output)
    payload, kernel = output / "payload", output / "kernel"
    package = payload / "package"
    record = json.loads((output / "run.json").read_text())
    meta = json.loads((package / "package.json").read_text())
    old_expected_hash = digest(output / "expected-package.json")
    script = package / "scripts/paired_main_audio.py"
    shutil.copy2("scripts/paired_main_audio.py", script)
    meta["files_sha256"]["scripts/paired_main_audio.py"] = digest(script)
    atomic_json(package / "configs/control-runtime.json", runtime)
    meta["files_sha256"]["configs/control-runtime.json"] = digest(
        package / "configs/control-runtime.json"
    )
    atomic_json(package / "package.json", meta)
    expected = staged_manifest(meta)
    atomic_json(output / "expected-package.json", expected)
    manifest = json.loads((payload / "kaggle-manifest.json").read_text())
    manifest["files_sha256"].update(
        {
            str(p.relative_to(payload)): digest(p)
            for p in payload.rglob("*")
            if p.is_file()
            and p.name != "kaggle-manifest.json"
            and "__pycache__" not in p.parts
        }
    )
    manifest["kind"] = "cuda-audio-main-pair-v9"
    atomic_json(payload / "kaggle-manifest.json", manifest)
    notebook = json.loads((kernel / "notebook.ipynb").read_text())
    for cell in notebook["cells"]:
        source = "".join(cell["source"]).replace(
            old_expected_hash, digest(output / "expected-package.json")
        )
        cell["source"] = source.splitlines(keepends=True)
    setup = "".join(notebook["cells"][1]["source"])
    marker = '"accelerate==1.12.0",'
    if setup.count(marker) != 1:
        raise ValueError("Unsupported control install pins")
    setup = setup.replace(
        marker,
        marker + '\n            "tokenizers==0.22.2",\n            "numpy==2.1.3",',
    )
    notebook["cells"][1]["source"] = setup.splitlines(keepends=True)
    source = "".join(notebook["cells"][2]["source"])
    marker = "# Remove optional fast kernels"
    if source.count(marker) != 1 or source.count("b1 = measure(FAST_ARM)") != 1:
        raise ValueError("Unsupported frozen control runner")
    source = (
        'offline = dict(env, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")\n\n'
        + source[source.index(marker) :]
    )
    source = source.replace('if "b0" in ARMS:\n    b0 = measure("b0-torch")\n', "")
    source = source[: source.index("if len(ARMS) == 2:")]
    source = source.replace(
        "b1 = measure(FAST_ARM)",
        """with (WORK / "paired-main.log").open("x") as log:
        run_stage([sys.executable, str(PACKAGE / "scripts/paired_main_audio.py"),
                   "--package", str(PACKAGE), "--bundle", str(DATA),
                   "--output", str(WORK / "paired-main"),
                   "--runtime-reference", str(PACKAGE / "configs/control-runtime.json")],
                  env=offline, stdout=log, stderr=subprocess.STDOUT, check=True)
    print(json.loads((WORK / "paired-main/progress.json").read_text()))
    with (WORK / "paired-main-requirements.txt").open("x") as log:
        subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=log, check=True)""",
    )
    notebook["cells"][2]["source"] = source.splitlines(keepends=True)
    atomic_json(kernel / "notebook.ipynb", notebook)
    with tarfile.open(output / "dataset/bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    record.update(
        frozen_package_sha256=digest(output / "expected-package.json"),
        frozen_source_sha256=expected["files_sha256"],
        notebook_sha256=digest(kernel / "notebook.ipynb"),
        archive_sha256=digest(output / "dataset/bundle.tar.gz"),
        stages=[
            {"phase": phase, "samples": count, "arms": ["main-e5", "main-fs0"]}
            for phase, count in [("smoke20", 20), ("audio152", 152)]
        ],
        runtime_reference=runtime,
        shared_model_worker=True,
        reload_only_after_hard_watchdog=True,
        change="Selected main FP16; E5 budget2048 versus fewshot0; smoke20 both before audio152; shared worker; control inference bytes preserved.",
    )
    atomic_json(output / "run.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "control",
        "export-metadata",
        "best",
        "output",
        "asr-source",
        "runtime-reference",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--kernel-source", required=True)
    args = parser.parse_args()
    prepare(
        args.control,
        args.export_metadata,
        json.loads(args.best.read_text()),
        args.output,
        args.job_id,
        args.kernel_source,
        json.loads(args.asr_source.read_text()),
        samples=152,
    )
    result = add_pair(args.output, json.loads(args.runtime_reference.read_text()))
    print(json.dumps({k: result[k] for k in ("id", "stages", "shared_model_worker")}))


if __name__ == "__main__":
    main()
