"""Assemble retained F4 provenance without executing any model or training code."""

from __future__ import annotations

import argparse
import ast
import base64
import copy
import hashlib
import json
import zlib
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def checked(path, expected):
    require(digest(path) == expected, "Changed evidence: " + str(path))
    return Path(path).read_bytes()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (
        value
        if isinstance(value, bytes)
        else (json.dumps(value, indent=2) + "\n").encode()
    )
    path.write_bytes(raw)


def remap_receipts(value):
    if isinstance(value, dict):
        return {key: remap_receipts(item) for key, item in value.items()}
    if isinstance(value, list):
        return [remap_receipts(item) for item in value]
    if isinstance(value, str) and value.startswith("receipts/"):
        return "receipts/inherited/" + value.removeprefix("receipts/")
    return value


def closure(files):
    pending = [
        "scripts/v22_worker.py",
        "scripts/v22_training.py",
        "scripts/v22_evaluate.py",
    ]
    found = set()
    while pending:
        name = pending.pop()
        if name in found or name not in files:
            continue
        found.add(name)
        code = files[name].decode()
        for node in ast.walk(ast.parse(code)):
            modules = []
            if isinstance(node, ast.Import):
                modules = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                if node.level:
                    parent = Path(name).parent
                    for _ in range(node.level - 1):
                        parent = parent.parent
                    pending.append(
                        str(parent / ((node.module or "").replace(".", "/") + ".py"))
                    )
            for module in modules:
                for prefix in ("scripts/", "src/"):
                    pending.extend(
                        [
                            prefix + module.replace(".", "/") + ".py",
                            prefix + module.replace(".", "/") + "/__init__.py",
                        ]
                    )
        import re

        pending.extend(re.findall(r"(?:scripts|src)/[\w/]+\.py", code))
    return {name: files[name] for name in sorted(found)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.output.resolve()
    h = root / "outputs/handoff/v22"
    old = h / "C/reproduction-dossier"
    require(not out.is_relative_to(old), "Keep the S1 dossier immutable")
    checked(
        old / "manifest.json",
        "b04dd0c7bbb11e7edeb75e500aa38c766c4052e59d087a95f080090248fe0324",
    )
    checked(
        old / "reproduction.json",
        "11149b1c991b76387e719427c8f1eeb71ff43ca0dda996b1f8fce95659b37e0a",
    )
    old_manifest = load(old / "manifest.json")
    for name, pin in old_manifest["files_sha256"].items():
        checked(old / name, pin)
    original = load(old / "reproduction.json")
    prior = {s["id"]: s for s in original["stages"]}
    selected_old = [
        s
        for s in original["stages"]
        if s["id"].startswith(("v20-i13", "v21-c2", "v23b-wpl-all"))
    ]
    common, asr = [], []
    ancestry = []
    for stage in selected_old:
        for name, pin in stage["source_files_sha256"].items():
            write(
                out / "stages" / stage["id"] / name,
                checked(old / "stages" / stage["id"] / name, pin),
            )
        target = asr if stage["component"] == "asr" else common
        target.append(remap_receipts(copy.deepcopy(stage)))
        if target is common:
            receipt = (
                root / "outputs/kaggle" / stage["id"] / "collected/fit/training.json"
            )
            checked(receipt, stage["training_receipt_sha256"])
            ancestry.append(
                {
                    "job": stage["id"],
                    "training_receipt_sha256": digest(receipt),
                    "source_files": len(stage["source_files_sha256"]),
                    "depends_on": stage["depends_on"],
                }
            )
    for path in (old / "receipts").rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(old / "receipts").as_posix()
        if name.startswith(
            (
                "asr-",
                "wpl-",
                "v20-",
                "v21-",
                "v23b-",
                "i13-c2-",
                "resume-verification",
                "source-origin-review",
            )
        ):
            write(out / "receipts/inherited" / name, path.read_bytes())
    write(
        out / "receipts/common-ancestry-reverification.json",
        {
            "status": "BYTE_IDENTICAL_COMMON_ANCESTRY_REVERIFIED",
            "inherited_manifest_sha256": digest(old / "manifest.json"),
            "inherited_descriptor_sha256": digest(old / "reproduction.json"),
            "stages": ancestry,
            "scope": "Original source and training receipt hashes only; no inherited image or GPU parity verdict.",
        },
    )

    uploads = load(h / "A7-uploads.json")["datasets"]
    staging = root / "work/v22/wave1/upload-staging"
    locations = {
        load(p)["id"]: p.parent for p in staging.glob("*/dataset-metadata.json")
    }
    upload_rows = {row["ref"]: row for row in uploads.values()}
    version_receipt = h / "A-source-provenance/f5-input-versions.json"
    versions = {
        r["url"].split("/versions/")[0]: r for r in load(version_receipt)["resources"]
    }
    unresolved = set()
    stages = []
    observations = []
    initial_notebook = (
        root / "kaggle/jobs/v22a-f4-fri-seg01/kernel/notebook.ipynb"
    ).read_bytes()
    for job, checkpoint, control_name in [
        ("v22a-f4-fri-seg01", "c00003216", "friday-f4-control-21dd1c1ae00c"),
        ("v22a-f4-seg02-r02", "c00006188", "v225-f4-s2-8ca946a5846a"),
    ]:
        jobroot = root / "outputs/kaggle" / job
        control = staging / control_name
        raw_plan = zlib.decompress((control / "v22-plan.zlib").read_bytes())
        plan = json.loads(raw_plan)
        ready = load(jobroot / "launch/kernel-ready.json")
        require(
            hashlib.sha256(raw_plan).hexdigest() == ready["plan_sha256"],
            "Plan differs from original launch",
        )
        require(plan["job"] == job, "Wrong training job")
        worker = (control / "v22-worker.py").read_bytes()
        require(
            worker == (jobroot / "launch/source-read/v22-worker.py").read_bytes(),
            "Worker differs from original readback",
        )
        notebook = initial_notebook
        if job.endswith("r02"):
            replacement = {
                b"3633835ee43e735864763d83176ec49628b534d73d8be20180f128fc9c20953b": digest(
                    control / "v22-plan.zlib"
                ).encode(),
                b"fcb329c4ea8e806c969f560d8d52c9e3985a9e48f39d5cc9b322a4dd47fe3cfa": ready[
                    "plan_sha256"
                ].encode(),
                b"b6bf1fc726447e6c157f698a79717a1a60000b01eb0edd85b4ddc523a7afbc8c": digest(
                    control / "v22-worker.py"
                ).encode(),
            }
            for before, after in replacement.items():
                require(
                    notebook.count(before) == 1, "Ambiguous original notebook template"
                )
                notebook = notebook.replace(before, after)
        require(
            hashlib.sha256(notebook).hexdigest() == ready["notebook_sha256"],
            "Reconstructed notebook is not the original bytes",
        )
        metadata = load(jobroot / "launch/attachment.private.json")
        collection = load(jobroot / "collected/collection.json")
        push = load(jobroot / "launch/push-result.json")
        require(
            push["versionNumber"] == metadata["currentVersionNumber"] == 1,
            "Unpinned notebook version",
        )
        runtime_path = jobroot / "collected/fit/input-provenance.json"
        checked(runtime_path, collection["files_sha256"]["fit/input-provenance.json"])
        runtime = load(runtime_path)
        needed = {x["name"] for x in plan["external_assets"]} | {
            "v22-plan.zlib",
            "v22-worker.py",
        }
        mounted, resources, memberships = {}, [], []
        for ref in metadata["datasetDataSources"]:
            if ref not in upload_rows:
                require(
                    ref.endswith("v22a-f4-fri-seg01-c00003216-resume"),
                    "Unrecognized external resource",
                )
                continue
            row, folder = upload_rows[ref], locations[ref]
            require(
                {p.name for p in folder.iterdir()}
                == set(row["pins"]) | {"dataset-metadata.json"},
                "Upload membership changed",
            )
            total = 0
            for name, pin in row["pins"].items():
                checked(folder / name, pin)
                total += (folder / name).stat().st_size
                if name in needed:
                    require(name not in mounted, "Duplicate selected asset")
                    mounted[name] = folder / name
            require(total == row["bytes"], "Upload size changed")
            selected = {n: pin for n, pin in row["pins"].items() if n in needed}
            url = "https://www.kaggle.com/datasets/" + ref
            v = versions.get(url)
            if v:
                require(
                    all(v["files_sha256"].get(n) == pin for n, pin in selected.items()),
                    "Previously verified version has different members",
                )
                revision = v["revision"]
            else:
                revision = None
                unresolved.add(url)
            resources.append(
                {
                    "url": url + ("/versions/" + revision if revision else ""),
                    "revision": revision,
                    "files_sha256": selected,
                    "instructions": "Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.",
                }
            )
            memberships.append(
                {
                    "ref": ref,
                    "selected_files_sha256": selected,
                    "all_upload_files_sha256": row["pins"],
                    "upload_bytes": total,
                    "upload_time": row["time"],
                    "metadata_sha256": digest(folder / "dataset-metadata.json"),
                }
            )
        require(set(mounted) == needed, "Missing selected mounted inputs")
        expanded, code_files = {}, {}

        def add(entries, pins=plan["pins"], expanded=expanded, code_files=code_files):
            for name, encoded in entries.items():
                require(
                    not Path(name).is_absolute() and ".." not in Path(name).parts,
                    "Unsafe expanded path",
                )
                require(name not in expanded, "Duplicate expanded input")
                raw = base64.b64decode(encoded, validate=True)
                pin = hashlib.sha256(raw).hexdigest()
                require(pin == pins[name], "Expanded bytes differ")
                expanded[name] = pin
                if name.startswith(("scripts/", "src/")) and name.endswith(".py"):
                    code_files[name] = raw

        add(plan["files"])
        for asset in plan["external_assets"]:
            path = mounted[asset["name"]]
            checked(path, asset["sha256"])
            add(json.loads(zlib.decompress(path.read_bytes())))
        require(
            expanded == plan["pins"] == runtime["file_pins"],
            "Executed input membership differs",
        )
        require(
            runtime["pool_pins"] == plan["config"]["pool_pins"]
            and runtime["arm"] == plan["config"]["arm"],
            "Executed training configuration differs",
        )
        selected_code = closure(code_files)
        selected_code.update({"notebook.ipynb": notebook, "v22-plan.json": raw_plan})
        pins = {}
        for name, raw in selected_code.items():
            write(out / "stages" / job / name, raw)
            pins[name] = hashlib.sha256(raw).hexdigest()
        fit = jobroot / "collected/fit/checkpoints" / checkpoint
        training, resume = (
            load(fit / "training.json"),
            load(fit / "resume-receipt.json"),
        )
        for name in ("training.json", "resume-receipt.json", "input-provenance.json"):
            rel = "fit/checkpoints/" + checkpoint + "/" + name
            checked(fit / name, collection["files_sha256"][rel])
            write(out / "receipts" / job / name, (fit / name).read_bytes())
        require(
            resume["fingerprint"] == training["state"]["fingerprint"],
            "Checkpoint resume fingerprint differs",
        )
        require(
            resume["next_position"]
            == {k: training["state"][k] for k in ("epoch", "cursor", "sources_seen")},
            "Checkpoint cursor differs",
        )
        require(
            all(
                resume["files_sha256"]["adapter/" + n] == pin
                for n, pin in training["adapter_sha256"].items()
            ),
            "Adapter resume binding differs",
        )
        require(
            training["epoch_end"] is False and training["final_all_data"] is True,
            "Unexpected selected checkpoint semantics",
        )
        c2 = prior["v21-c2-seg05"]
        require(
            plan["init_spec"]["adapter_sha256"]
            == {
                n.removeprefix("fit/adapter/"): pin
                for n, pin in c2["output_files_sha256"].items()
            },
            "F4 does not initialize from the cleared C2 checkpoint",
        )
        resources.append(
            {
                "url": "https://huggingface.co/"
                + plan["model"]["base_model"]
                + "/tree/"
                + plan["model"]["base_revision"],
                "revision": plan["model"]["base_revision"],
                "files_sha256": runtime["base_pins"],
                "instructions": "Use the pinned upstream FP16 base; the MLX model identifier in the historical plan is not the GPU training base.",
            }
        )
        resources.append(
            {
                "url": "https://www.kaggle.com/code/"
                + next(
                    x
                    for x in metadata["kernelDataSources"]
                    if x.endswith("v21-c2-seg05")
                ),
                "revision": "kernel-version-1",
                "files_sha256": {
                    **c2["output_files_sha256"],
                    "fit/training.json": plan["init_spec"]["checkpoint_record_sha256"],
                    "input-provenance.json": plan["init_spec"][
                        "training_provenance_sha256"
                    ],
                },
                "instructions": "Attach the recorded C2 output version and verify its exact adapter, training and provenance pins.",
            }
        )
        evaluation = plan["config"]["evaluation_spec"]
        asr_kernel = next(
            x for x in metadata["kernelDataSources"] if not x.endswith("v21-c2-seg05")
        )
        resources.append(
            {
                "url": "https://www.kaggle.com/code/" + asr_kernel,
                "revision": "kernel-version-1",
                "files_sha256": evaluation["asr_sha256"],
                "instructions": "Attach the original evaluation-ASR output; locate these files by the recorded hash map. This monitoring ASR is separate from the final WPL all5036 epoch4 inference export.",
            }
        )
        dependency = (
            "v21-c2-seg05" if not plan.get("resume") else plan["resume"]["parent_job"]
        )
        output_pins = {
            "fit/checkpoints/" + checkpoint + "/" + name: pin
            for name, pin in resume["files_sha256"].items()
        }
        output_pins["fit/checkpoints/" + checkpoint + "/resume-receipt.json"] = digest(
            fit / "resume-receipt.json"
        )
        source_stage = "/kaggle/temp/" + job
        stage = {
            "id": job,
            "component": "llm",
            "description": "Recorded F4 stage ending at selected "
            + checkpoint
            + "; this checkpoint is a segment boundary, not an epoch end.",
            "seed": plan["config"]["arm"]["seed"],
            "depends_on": [dependency],
            "source_files_sha256": pins,
            "output_files_sha256": output_pins,
            "commands": [
                [
                    "python",
                    "-c",
                    "import json; n=json.load(open('notebook.ipynb')); exec(''.join(n['cells'][0]['source']))",
                ]
            ],
            "environment": {},
            "resources": resources,
            "packages": plan["packages"],
            "training_config": plan["config"]["arm"],
            "planned_updates": plan["config"]["planned_updates"],
            "selected_checkpoint": checkpoint,
            "selected_state": training["state"],
            "epoch_end": False,
            "final_all_data": True,
            "original_plan_sha256": ready["plan_sha256"],
            "original_notebook_sha256": ready["notebook_sha256"],
            "original_kernel_url": push["url"],
            "recorded_kernel_version": 1,
            "input_provenance_sha256": digest(runtime_path),
            "source_availability": "included_and_byte_verified",
            "source_review_receipt": "receipts/f4-source-review.json",
            "input_review_receipt": "receipts/" + job + "/input-membership.json",
            "controlled_training_environment": {
                "CUDA_VISIBLE_DEVICES": "0",
                "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "TOKENIZERS_PARALLELISM": "false",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": source_stage + "/scripts:" + source_stage + "/src",
            },
            "environment_limit": "Fresh original Kaggle T4x2 runtime. Training runs on GPU0; asynchronous train-panel evaluation uses GPU1. The exact notebook/worker computes wall budgets dynamically; the numeric child --seconds argument was not separately logged. Offline overrides apply after the bootstrap model download.",
            "notebook_reconstruction": "Original retained bytes"
            if not job.endswith("r02")
            else "Reconstructed from the retained original bootstrap by replacing only its three digest literals; the complete notebook SHA256 matches the prelaunch receipt.",
        }
        if plan.get("resume"):
            parent_fit = (
                root
                / "outputs/kaggle"
                / dependency
                / "collected/fit/checkpoints/c00003216"
            )
            checked(
                parent_fit / "resume-receipt.json", plan["resume"]["receipt_sha256"]
            )
            parent_resume = load(parent_fit / "resume-receipt.json")
            require(
                parent_resume["next_position"] == plan["resume"]["next_position"],
                "Wrong resume parent cursor",
            )
            require(
                parent_resume["fingerprint"] == resume["fingerprint"],
                "Resume chain fingerprint changed",
            )
            checked(
                jobroot / "launch/source-read/resume-dataset/resume-receipt.json",
                plan["resume"]["receipt_sha256"],
            )
            transfer_path = (
                root / "work/v23a/v22a-f4-fri-seg01-checkpoint-transfer/transfer.json"
            )
            transfer = load(transfer_path)
            flat = {}
            for item in transfer["files"]:
                flat_name = transfer["storage_paths"][item["file"]]
                require(
                    flat_name not in flat or flat[flat_name] == item["sha256"],
                    "Conflicting flattened resume member",
                )
                flat[flat_name] = item["sha256"]
                require(
                    item["matches_parent_checkpoint"] and item["upload_status"] == 200,
                    "Resume transfer failed",
                )
            for name, pin in parent_resume["files_sha256"].items():
                require(
                    flat[Path(name).name] == pin,
                    "Transferred resume bytes differ from parent",
                )
            url = "https://www.kaggle.com/datasets/" + transfer["dataset_ref"]
            unresolved.add(url)
            resources.append(
                {
                    "url": url,
                    "revision": None,
                    "files_sha256": flat,
                    "instructions": "Use the exact flattened c00003216 resume dataset. The original v22_resume helper reconstructs the layout and verifies the optimizer, RNG state, adapter, training and resume receipt hashes before continuing.",
                }
            )
            stage["resume"] = plan["resume"]
            stage["failed_predecessor"] = plan["retry"]
            write(
                out / "receipts/resume-transfer-binding.json",
                {
                    "source_sha256": digest(transfer_path),
                    "parent_receipt_sha256": digest(parent_fit / "resume-receipt.json"),
                    "flat_files_sha256": flat,
                    "next_position": parent_resume["next_position"],
                    "optimizer_reloaded_locally": False,
                    "scope": "Original transfer pins matched to original parent receipt and launch readback; no optimizer or model is loaded by this review.",
                },
            )
        write(
            out / "receipts" / job / "input-membership.json",
            {
                "status": "PASS_ORIGINAL_LOCAL_MEMBERSHIP_REMOTE_VERSIONS_PARTIAL",
                "job": job,
                "upload_registry_sha256": digest(h / "A7-uploads.json"),
                "plan_sha256": ready["plan_sha256"],
                "notebook_sha256": ready["notebook_sha256"],
                "runtime_provenance_sha256": digest(runtime_path),
                "expanded_files_verified": len(expanded),
                "pool_pins": runtime["pool_pins"],
                "resources": memberships,
                "training_data_embedded": False,
            },
        )
        observations.append(
            {
                "job": job,
                "collection_sha256": digest(jobroot / "collected/collection.json"),
                "remote_status": collection["remote_status"],
                "selected_checkpoint": checkpoint,
                "training_sha256": digest(fit / "training.json"),
                "resume_sha256": digest(fit / "resume-receipt.json"),
                "state": training["state"],
                "source_files": len(pins),
            }
        )
        stages.append(stage)

    source = root / ".worktrees/ship/work/v26b/f4-weights-preparation/source"
    merge_root = root / "outputs/kaggle/v26b-f4-merge-01/collected"
    preparation = load(h / "v26B-F4-weights-preparation.json")
    checked(
        merge_root / "merge-result.json",
        "b9ec794ef0313e7e6a56421b6802f2d4f9f80461036d065841a3b4c3729a6858",
    )
    merge = load(merge_root / "merge-result.json")
    context = root / "outputs/release/v26-s2-pre/weights-export-context"
    checked(
        context / "release.json",
        "acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0",
    )
    release = load(context / "release.json")
    require(merge["models"] == release["models"], "Export model metadata differs")
    require(
        merge["models"]["asr"]["files_sha256"]
        == original["inference_files_sha256"]["asr"],
        "Selected ASR changed",
    )
    require(
        merge["provenance"]["adapter_files_sha256"]
        == load(out / "receipts/v22a-f4-seg02-r02/training.json")["adapter_sha256"],
        "Merge selected a different F4 adapter",
    )
    require(
        merge["provenance"]["alpha"] == 1
        and merge["source_commit"] == preparation["source_commit"],
        "Merge scale or source differs",
    )
    checked(source / "release.json", preparation["source_release_sha256"])
    source_release = load(source / "release.json")
    merge_id = "v26b-f4-merge-01"
    merge_stage = copy.deepcopy(prior["v24b-s1-merge-01"])
    merge_stage.update(
        id=merge_id,
        depends_on=[stages[-1]["id"], asr[-1]["id"]],
        source_commit=merge["source_commit"],
        source_review_receipt="receipts/f4-source-review.json",
    )
    merge_pins = {}
    for name, pin in {
        **source_release["source_sha256"],
        "release.json": digest(source / "release.json"),
    }.items():
        mapped = "Dockerfile.txt" if name == "Dockerfile" else name
        write(out / "stages" / merge_id / mapped, checked(source / name, pin))
        merge_pins[mapped] = pin
    merge_job = root / ".worktrees/ship/kaggle/jobs" / merge_id
    notebook = checked(
        merge_job / "kernel/notebook.ipynb", preparation["notebook_sha256"]
    )
    metadata = load(merge_job / "kernel/kernel-metadata.json")
    merge_stage.update(
        source_files_sha256=merge_pins,
        included_source_files=len(merge_pins),
        source_availability="included_and_byte_verified",
        original_kernel_url="https://www.kaggle.com/code/" + metadata["id"],
        original_notebook_sha256=preparation["notebook_sha256"],
        commands=[
            [
                "python",
                "/kaggle/temp/"
                + merge_id
                + "-source/package/scripts/v24_release_worker.py",
                "--plan",
                "/kaggle/temp/" + merge_id + "-plan.json",
                "--source",
                "/kaggle/temp/" + merge_id + "-source",
            ]
        ],
    )
    merge_stage["environment"]["PYTHONPATH"] = (
        "/kaggle/temp/"
        + merge_id
        + "-source/package/scripts:/kaggle/temp/"
        + merge_id
        + "-source/package/src"
    )
    merge_stage["output_files_sha256"] = {
        "release/package/models/llm/" + n: p
        for n, p in merge["models"]["llm"]["files_sha256"].items()
    }
    merge_stage["output_files_bytes"] = {
        "release/package/models/llm/" + n: p
        for n, p in merge["models"]["llm"]["files_bytes"].items()
    }
    for field in (
        "provenance_receipt",
        "original_source_pins_receipt",
        "original_notebook_in_dossier",
        "original_preflight_in_dossier",
        "original_source_release_in_dossier",
    ):
        merge_stage[field] = merge_stage[field].replace("f5-", "f4-")
    merge_stage["original_notebook_launch_commands"] = [
        [
            "python",
            "-c",
            "import json; n=json.load(open('f4-merge-notebook.ipynb')); exec(''.join(n['cells'][0]['source']))",
        ]
    ]
    merge_stage["original_notebook_setup"] = (
        "Run the exact notebook from receipts/ with the private datasets and parent kernel listed in f4-merge-preflight.json. The notebook reconstructs and checks original source bytes, installs the recorded packages and computes the worker wall budget. No S1 runtime qualification is inherited."
    )
    merge_stage["local_weight_verification_pending_at_receipt"] = False
    merge_stage["gpu_parity_pass_at_receipt"] = False
    write(out / "receipts/f4-merge-notebook.ipynb", notebook)
    write(
        out / "receipts/f4-merge-preflight.json",
        (merge_job / "cpu-preflight.json").read_bytes(),
    )
    write(
        out / "receipts/f4-merge-source-release.json",
        (source / "release.json").read_bytes(),
    )
    write(
        out / "receipts/f4-executed-merge.json",
        (merge_root / "merge-result.json").read_bytes(),
    )
    write(
        out / "receipts/f4-merge-runtime.json",
        (merge_root / "runtime.json").read_bytes(),
    )
    write(
        out / "receipts/f4-merge-verification.json",
        {
            "source_files_sha256": source_release["source_sha256"],
            "source_release_sha256": digest(source / "release.json"),
            "notebook_sha256": digest(merge_job / "kernel/notebook.ipynb"),
            "merge_result_sha256": digest(merge_root / "merge-result.json"),
            "export_release_sha256": digest(context / "release.json"),
            "models": merge["models"],
            "parity_measured": False,
            "final_controller_integrated": False,
        },
    )
    descriptor = {
        "format": "v22-training-reproduction",
        "status": "DRAFT_EXACT_BYTES_VERIFIED_VERSIONS_AND_SOURCE_REVIEW_PENDING",
        "training_data_policy": "train-only",
        "inference_files_sha256": {
            n: release["models"][n]["files_sha256"] for n in ("llm", "asr")
        },
        "stages": common + stages + asr + [merge_stage],
        "complete_attachable": False,
        "unresolved_fields": sorted(unresolved) + ["Complete source-origin review"],
        "pending_stages": [],
        "solution_scope": "Provisional S2-pre F4-c6188 alpha1 and unchanged WPL all5036 epoch4",
        "reproduction_run_performed": False,
        "final_controller_integrated": False,
        "GPU_parity_measured": False,
        "tar_GO": False,
    }
    write(out / "reproduction.draft.json", descriptor)
    write(
        out / "receipts/f4-chain-verification.json",
        {
            "status": "PASS_RETAINED_CHAIN_BINDING",
            "stages": observations,
            "continuation_segment_sources": 2972,
            "failed_retry_training_steps": 0,
            "epoch_end": False,
            "scope": "Original source, plan, checkpoint, optimizer-hash and resume-cursor binding only. No training or inference was executed.",
        },
    )
    print(
        json.dumps(
            {
                "status": descriptor["status"],
                "stages": len(descriptor["stages"]),
                "source_files": sum(
                    len(s["source_files_sha256"]) for s in descriptor["stages"]
                ),
                "missing_versions": sorted(unresolved),
            }
        )
    )


if __name__ == "__main__":
    main()
