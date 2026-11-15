"""Merge the selected weights, or run frozen release parity on existing inputs.

This worker is launched only by the bounded private packaging notebook. Public
inputs stay in temporary qualification storage, outside the exported release.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def pinned_file(inputs, name, expected):
    matches = [path for path in Path(inputs).rglob(name) if digest(path) == expected]
    if len(matches) != 1:
        raise ValueError("Require one exact mounted file: " + name)
    return matches[0]


def assemble_panel(roots, destination, expected):
    """Verify two immutable public halves and join their original input order."""
    from v21_release import visible_rows
    from v24_release_qualification import ids_sha256, panel_contract

    if len(roots) != 2:
        raise ValueError("Require exactly two public shard roots")
    destination = Path(destination)
    if destination.exists():
        raise ValueError("Never overwrite a qualification input")
    rows, files = [], {}
    for index, root in enumerate(map(Path, roots)):
        root = root.resolve()
        manifest = json.loads((root / "manifest.json").read_text())
        if manifest.get("index") != index or manifest.get("samples") != 317:
            raise ValueError("Mounted public shard order or size changed")
        current = None
        for name, pin in manifest["files_sha256"].items():
            source = (root / name).resolve()
            if (Path(name).is_absolute() or ".." in Path(name).parts
                    or not source.is_relative_to(root) or digest(source) != pin):
                raise ValueError("Mounted public input changed or escaped its root")
            if name == "data/public_test/public_test.jsonl":
                current = visible_rows({"input": source, "split": "public_test"},
                                       root / "data", release_input=True)
            elif name.startswith("data/public_test/"):
                relative = name.removeprefix("data/")
                if relative in files and files[relative][1] != pin:
                    raise ValueError("Public halves disagree on a shared runtime file")
                files[relative] = source, pin
        if (current is None or len(current) != 317
                or ids_sha256(current) != manifest["selection_sha256"]):
            raise ValueError("Public shard selection changed")
        rows.extend(current)
    if panel_contract(rows) != expected:
        raise ValueError("Mounted input differs from the complete frozen public panel")
    for relative, (source, pin) in files.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if digest(target) != pin:
            raise ValueError("Input changed while copying")
    output = destination / "public_test/public_test.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    return {"samples": len(rows), "input_sha256": digest(output),
            "files": len(files), "panel": expected}


def merge(plan, source, inputs, work, temp, deadline):
    from v20_model_download import download_model
    from v22_release_qualify import bake, model_record
    from v22_release_selected_asr import locate, validate
    from v208_g1_eval_worker import locate_training

    source, inputs, work, temp = map(Path, (source, inputs, work, temp))
    spec = plan["spec"]
    if spec["alpha"] != 1.0 or spec["inference_transform"] != "untied-merge-cache-i10":
        raise ValueError("S1 requires the exact alpha1 I10 merge")
    training = locate_training(inputs, spec, flat_destination=temp / "training")
    base = temp / "base"
    download_model(plan["model"], base, min(deadline - 600, time.monotonic() + 900))
    asr = locate(inputs, plan["asr"])
    release = work / "release"
    shutil.copytree(source, release)
    bake({"model": str(base), "training": str(training), "fit_spec": spec,
          "fewshot": None, "destination": str(release / "package/models/llm")})
    # This is the exact unchanged FP16 inference export, never a training snapshot.
    target = release / "package/models/asr"
    target.mkdir(parents=True)
    for name in plan["asr"]["files_sha256"]:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(asr / name, target / name)
    models = {
        "llm": model_record(release / "package/models/llm", {
            "name": plan["model"]["base_model"],
            "revision": plan["model"]["base_revision"],
            "licence": "Apache-2.0", "release_date": "2025-08-05", "alpha": 1.0,
        }),
        "asr": model_record(target, validate(plan["asr"])),
    }
    if [models[key]["parameters_conservative"] for key in ("llm", "asr")] != [
        4_411_424_256, 1_543_304_960
    ]:
        raise ValueError("S1 conservative parameter counts changed")
    for name, record in models.items():
        model_root = release / "package/models" / name
        record["files_bytes"] = {key: (model_root / key).stat().st_size
                                 for key in record["files_sha256"]}
    manifest = json.loads((release / "release.json").read_text())
    manifest.update(status="qualification", models=models)
    write_json(release / "release.json", manifest)
    write_json(work / "merge-result.json", {
        "status": "MERGED_INFERENCE_ONLY", "release_sha256": digest(release / "release.json"),
        "source_commit": manifest["source_commit"], "models": models,
        "total_parameters_conservative": 5_954_729_216,
        "base_weights_exported": False, "parity_measured": False,
        "provenance": {
            "checkpoint_spec_sha256": manifest["checkpoint_spec_sha256"],
            "canonical_spec_sha256": hashlib.sha256(
                json.dumps(spec, sort_keys=True).encode()
            ).hexdigest(),
            "base_files_sha256": spec["base_sha256"],
            "adapter_files_sha256": spec["adapter_sha256"],
            "alpha": spec["alpha"], "inference_transform": spec["inference_transform"],
            "helper": "scripts/v22_release_qualify.py:bake",
            "merge_receipt_sha256": models["llm"]["files_sha256"]["merge-receipt.json"],
        },
    })


def command(release, data, output, seconds, shard):
    from v24_release_qualification import execution_policy

    execution_policy(qualification_only=True, qualification_watchdog=seconds,
                     qualification_shard=shard)
    return [sys.executable, str(Path(release) / "package/scripts/v22_release_entrypoint.py"),
            "--release", str(release), "--input", str(data), "--split", "public_test",
            "--output", str(output), "--qualification-only", "--qualification-watchdog",
            str(seconds), "--qualification-shard", str(shard)]


def mount_alias(alias, target):
    alias, target = Path(alias), Path(target).resolve()
    if alias.exists() or alias.is_symlink():
        if not alias.is_symlink() or alias.resolve() != target:
            raise ValueError("Preserve an unrelated existing notebook mount")
    else:
        alias.symlink_to(target, target_is_directory=True)


def qualification_release(plan, inputs, source, temp):
    """Reuse exact merged weights when a diagnosed source fix needs new parity."""
    prior_pin = plan.get("reused_model_release_sha256")
    if prior_pin is None:
        return pinned_file(inputs, "release.json", plan["qualified_release_sha256"]).parent
    from v20_g1_evaluate import verify_files

    source = Path(source)
    if digest(source / "release.json") != plan["qualified_release_sha256"]:
        raise ValueError("Corrected source release differs from the registered pin")
    current = json.loads((source / "release.json").read_text())
    prior_root = pinned_file(inputs, "release.json", prior_pin).parent
    prior = json.loads((prior_root / "release.json").read_text())
    if plan.get("policy") == "v26-B":
        from v26_release_weights import materialize

        if (current.get("status") != "qualification"
                or current.get("source_commit") != plan["source_commit"]
                or current.get("weights_export_sha256") != prior_pin):
            raise ValueError("Require the registered v26 source and model binding")
        return materialize(source, prior_root, Path(temp) / "release", prior_pin)
    unchanged = ("models", "base_model", "checkpoint_spec_sha256", "reference_public_sha256",
                 "qualification_panel", "controller", "packages", "tooling_packages",
                 "watchdog_seconds", "internal_seconds", "context_limit")
    if (current.get("status") != "qualification" or prior.get("status") != "qualification"
            or current.get("source_commit") != plan["source_commit"]
            or any(current.get(key) != prior.get(key) for key in unchanged)
            or set(current.get("models", {})) != {"llm", "asr"}):
        raise ValueError("Source correction changed the pinned weights or inference contract")
    verify_files(source, current["source_sha256"])
    release = Path(temp) / "release"
    shutil.copytree(source, release)
    # Copy into temporary qualification storage, never export another model copy.
    # The real entrypoint verifies every tensor hash and count before inference.
    shutil.copytree(prior_root / "package/models", release / "package/models")
    return release


def parity(plan, inputs, work, temp, deadline, *, source=None):
    release = qualification_release(plan, inputs, source, temp)
    record = json.loads((release / "release.json").read_text())
    if record["status"] != "qualification" or record["source_commit"] != plan["source_commit"]:
        raise ValueError("Merged source identity differs from the frozen parity job")
    roots = [pinned_file(inputs, "manifest.json", pin).parent
             for pin in plan["input_manifests_sha256"]]
    data = Path(temp) / "data"
    input_receipt = assemble_panel(roots, data, record["qualification_panel"])
    work = Path(work)
    write_json(work / "input-receipt.json", input_receipt)
    shutil.copyfile(release / "release.json", work / "qualified-release.json")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               LIFEMATE_DATA_ROOT=str(data), PYTHONHASHSEED="2026",
               TOKENIZERS_PARALLELISM="false", PYTHONDONTWRITEBYTECODE="1")
    if plan["mode"] == "notebook":
        output = work / "result"
        output.mkdir()
        mount_alias("/code", release)
        mount_alias("/result", output)
        env["LIFEMATE_QUALIFICATION_OPTIONS_JSON"] = json.dumps({
            "qualification_only": True, "qualification_watchdog": plan["seconds"],
            "qualification_shard": plan["shard"],
        })
        args = [sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
                "--ExecutePreprocessor.timeout=" + str(max(1, int(deadline - time.monotonic()))),
                "--output", "executed-notebook.ipynb", "--output-dir", str(work),
                str(release / "predict_notebook.ipynb")]
    else:
        args = command(release, data, work / "submission.jsonl", plan["seconds"], plan["shard"])
    with (work / "predict.log").open("x") as log:
        subprocess.run(args, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=max(1, deadline - time.monotonic()))
    write_json(work / "qualification-result.json", {
        "status": "COMPLETE_PARITY_REVIEW_PENDING", "mode": plan["mode"],
        "seconds": plan["seconds"], "shard": plan["shard"],
        "release_sha256": digest(release / "release.json"),
        "source_commit": record["source_commit"], "gpu_parity_pass": False,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if (plan["authorization"] not in {"USER-APPROVED v24-B", "USER-APPROVED v26-B"}
            or plan["training"] is not False
            or plan["mode"] not in {"merge", "p50", "p30", "notebook", "paired"}):
        raise ValueError("Require an authorized inference-only packaging job")
    import torch

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError("Expose exactly one CUDA GPU per process")
    work, inputs = Path("/kaggle/working"), Path("/kaggle/input")
    temp = Path("/kaggle/temp") / plan["job"]
    temp.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    deadline = started + plan["worker_seconds"]
    write_json(work / "runtime.json", {"torch": torch.__version__,
               "gpu": torch.cuda.get_device_name(0), "cuda": torch.version.cuda,
               "visible_devices": torch.cuda.device_count(), "mode": plan["mode"]})
    if plan["mode"] == "merge":
        merge(plan, args.source, inputs, work, temp, deadline)
    elif plan["mode"] == "paired":
        # Both complete ordered halves use the same single physical GPU.
        # Keep both measurements, even if the strict parity predicate fails.
        for mode, seconds in (("p50", 50), ("p30", 30)):
            phase_work, phase_temp = work / mode, temp / mode
            phase_work.mkdir()
            phase_temp.mkdir()
            parity({**plan, "mode": mode, "seconds": seconds}, inputs,
                   phase_work, phase_temp, deadline, source=args.source)
    else:
        parity(plan, inputs, work, temp, deadline, source=args.source)
    print(json.dumps({"status": "COMPLETE", "mode": plan["mode"],
                      "worker_seconds": time.monotonic() - started}), flush=True)


if __name__ == "__main__":
    main()
