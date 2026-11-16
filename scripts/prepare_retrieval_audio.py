"""Prepare private v11 retrieval confirmation after recorded Mac qualification."""

import argparse
import copy
import json
import math
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank
from paired_retrieval_audio import validate_arms
from prepare_merged_llm_audio import prepare
from prepare_paired_main_audio import add_pair
from stage_kaggle_llm import staged_manifest

from lifemate.run_io import atomic_json


def rebind_policy(config, spec, portable_bank):
    """Change only portable manifest identities, never calibration decisions."""
    keys = {
        "partition",
        "excluded_source_ids",
        "bank_pin",
        "minimum_support",
        "minimum_precision",
        "selected",
    }
    if set(config) != keys or config["partition"] != "train-heldout":
        raise ValueError("Only label-free train-heldout policy may be packaged")
    source = spec["source_pin"]
    target = spec["runtime_pin"]
    if source["examples_sha256"] != target["examples_sha256"]:
        raise ValueError("Portable demonstrations changed")
    original = config["bank_pin"]
    if any(original.get(k) != v for k, v in source.items()):
        raise ValueError("Calibration is not from the exact source bank")
    rebased = {**original, **target}
    if rebased != portable_bank.pin:
        raise ValueError("Retrieval code or calibrated bank changed")
    if set(config["excluded_source_ids"]) & {r["id"] for r in portable_bank.examples}:
        raise ValueError("Heldout overlaps portable demonstration bank")
    return {**copy.deepcopy(config), "bank_pin": rebased}


def qualify(arms, evidence):
    validate_arms(arms)
    if set(evidence) != set(arms):
        raise ValueError("Each selected candidate needs its Mac audio gate")
    for arm in arms:
        result = evidence[arm]
        values = [result.get("delta_points"), *result.get("ci95", [])]
        if len(values) != 3 or any(
            type(v) not in {int, float} or not math.isfinite(v) for v in values
        ):
            raise ValueError("Require finite delta and paired confidence interval")
        if (
            result.get("platform") != "mac-mlx"
            or result.get("partition") != "dev-A"
            or result.get("input_mode") != "audio"
            or result.get("control_id") != "main-e5"
            or result.get("samples") != 152
            or result.get("source_verified") is not True
            or result.get("delta_points", -100) <= 0
            or result.get("ci95", [-100])[0] <= -0.5
            or result.get("false_empty_candidate", 1000)
            > result.get("false_empty_control", 0) + 2
        ):
            raise ValueError(f"Mac qualification failed: {arm}")
        if arm == "main-bm25-reverse":
            mechanism = result.get("mechanism_control", {})
            delta = mechanism.get("delta_points")
            if (
                mechanism.get("control_id") != "main-bm25"
                or mechanism.get("samples") != 152
                or mechanism.get("source_verified") is not True
                or type(delta) not in {int, float}
                or not math.isfinite(delta)
                or delta <= 0
            ):
                raise ValueError("Reverse must also improve on matched BM25 audio")


def rewrite_notebook(notebook, old_hash, new_hash, arms, calibration_args):
    validate_arms(arms)
    notebook = copy.deepcopy(notebook)
    markers, runners = 0, 0
    for cell in notebook["cells"]:
        source = "".join(cell["source"]).replace(old_hash, new_hash)
        runners += source.count("paired_main_audio.py")
        source = source.replace("paired_main_audio.py", "paired_retrieval_audio.py")
        source = source.replace("paired-main", "paired-retrieval")
        marker = 'str(PACKAGE / "configs/control-runtime.json")]'
        markers += source.count(marker)
        if marker in source:
            args = [item for arm in arms for item in ['"--arm"', repr(arm)]]
            args += calibration_args
            source = source.replace(marker, marker[:-1] + ", " + ", ".join(args) + "]")
        cell["source"] = source.splitlines(keepends=True)
    if markers != 1 or runners != 1:
        raise ValueError("Frozen paired notebook command changed")
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), "<retrieval-notebook>", "exec")
    return notebook


def add_retrieval(output, runtime, arms, evidence, calibration=None):
    """Only called on a freshly prepared, never-pushed staging directory."""
    qualify(arms, evidence)
    output = Path(output)
    if any(
        (output / name).exists() for name in ("kernel-push.json", "dataset-create.json")
    ):
        raise ValueError("Never modify a previously uploaded experiment")
    if "main-quota" in arms and calibration is None:
        raise ValueError("Quota needs its frozen label-free policy")
    add_pair(output, runtime)
    package = output / "payload/package"
    old_hash = digest(output / "expected-package.json")
    meta = json.loads((package / "package.json").read_text())
    meta["retrieval_arms"] = validate_arms(arms)
    for name in (
        "paired_retrieval_audio.py",
        "retrieval_submission_entrypoint.py",
        "l10_dynamic_fewshot.py",
        "p11_fewshot_policy.py",
        "p11_mmr_quota.py",
        "p11_reverse_fewshot.py",
    ):
        target = package / "scripts" / name
        shutil.copy2(Path("scripts") / name, target)
        meta["files_sha256"]["scripts/" + name] = digest(target)
    calibration_args = []
    if "main-quota" in arms:
        spec = meta["fewshot"]
        bank = DynamicBank(
            package / spec["directory"], package / spec["original_manifest"]
        )
        config = rebind_policy(json.loads(Path(calibration).read_text()), spec, bank)
        target = package / "configs/retrieval-policy.json"
        atomic_json(target, config)
        PolicyBank(
            package / spec["directory"],
            package / spec["original_manifest"],
            policy="quota",
            calibration=target,
        )
        meta["files_sha256"]["configs/retrieval-policy.json"] = digest(target)
        calibration_args = [
            '"--calibration"',
            'str(PACKAGE / "configs/retrieval-policy.json")',
        ]
    atomic_json(package / "package.json", meta)
    expected = staged_manifest(meta)
    atomic_json(output / "expected-package.json", expected)
    notebook_path = output / "kernel/notebook.ipynb"
    notebook = json.loads(notebook_path.read_text())
    notebook = rewrite_notebook(
        notebook,
        old_hash,
        digest(output / "expected-package.json"),
        arms,
        calibration_args,
    )
    atomic_json(notebook_path, notebook)
    manifest_path = output / "payload/kaggle-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for path in package.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            manifest["files_sha256"][str(path.relative_to(output / "payload"))] = (
                digest(path)
            )
    manifest["kind"] = "cuda-audio-retrieval-v11"
    atomic_json(manifest_path, manifest)
    with tarfile.open(output / "dataset/bundle.tar.gz", "w:gz") as archive:
        archive.add(output / "payload", arcname="payload")
    record = json.loads((output / "run.json").read_text())
    record.update(
        frozen_package_sha256=digest(output / "expected-package.json"),
        frozen_source_sha256=expected["files_sha256"],
        notebook_sha256=digest(notebook_path),
        archive_sha256=digest(output / "dataset/bundle.tar.gz"),
        stages=[{"phase": "audio152", "samples": 152, "arms": validate_arms(arms)}],
        mac_qualification=evidence,
        change="v11 retrieval; same main/ASR2/controller2048/watchdog30; shared worker",
    )
    atomic_json(output / "run.json", record)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "control",
        "export-metadata",
        "best",
        "output",
        "asr-source",
        "runtime-reference",
        "qualification",
    ):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--job-id", required=True)
    p.add_argument("--kernel-source", required=True)
    p.add_argument("--arm", action="append", required=True)
    p.add_argument("--calibration", type=Path)
    args = p.parse_args()
    evidence = json.loads(args.qualification.read_text())
    qualify(args.arm, evidence)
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
    result = add_retrieval(
        args.output,
        json.loads(args.runtime_reference.read_text()),
        args.arm,
        evidence,
        args.calibration,
    )
    print(json.dumps({"id": result["id"], "stages": result["stages"]}))


if __name__ == "__main__":
    main()
