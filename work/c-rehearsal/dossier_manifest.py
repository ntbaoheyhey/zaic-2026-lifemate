"""Describe the measured stage DAG without inventing missing release evidence."""

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def source_pins(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        if path.is_symlink() or path.suffix not in {".py", ".json", ".md", ".txt"}:
            raise ValueError("Unexpected source artifact")
        result[path.relative_to(directory).as_posix()] = digest(path)
    return result


def stage_order(stages):
    seen = set()
    for stage in stages:
        if stage["id"] in seen or not set(stage["depends_on"]).issubset(seen):
            raise ValueError("Duplicate or out-of-order stage")
        seen.add(stage["id"])
    return list(seen)


def attach_input_review(draft, versions, inputs):
    """Close only the input items independently verified by the C supplement."""
    if versions["status"] != "PASS_RECORDED_REMOTE_VERSION_AND_LOCAL_MEMBERSHIP":
        raise ValueError("Remote resource review did not pass")
    if inputs["status"] != "PASS_ORIGINAL_INPUT_BYTES_AND_G1_ANCESTRY":
        raise ValueError("Original input review did not pass")
    result = copy.deepcopy(draft)
    stages = {s["id"]: s for s in result["stages"]}
    f5 = stages[versions["job"]]
    records = {r["url"].split("/versions/")[0]: r for r in versions["resources"]}
    if len(records) != len(versions["resources"]) or len(records) != len(
        f5["resources"]
    ):
        raise ValueError("Resource review membership changed")
    for resource in f5["resources"]:
        reviewed = records.pop(resource["url"].split("/versions/")[0])
        selected = {
            name: reviewed["files_sha256"][name] for name in reviewed["selected_files"]
        }
        if resource["files_sha256"] != selected:
            raise ValueError("Reviewed resource bytes differ")
        resource.update(
            url=reviewed["url"],
            revision=reviewed["revision"],
            version_status=reviewed["version_status"],
            instructions=(
                "Use the recorded version and file hashes. C matched A's single-version "
                "remote metadata to the original local upload and execution membership. "
                "See receipts/f5-version-verification.json."
            ),
        )
    for reviewed in inputs["stages"]:
        stage = stages[reviewed["job"]]
        if reviewed["exact_original_rows"] != reviewed["training_rows"]:
            raise ValueError("Original input row comparison incomplete")
        stage["input_review"] = {
            "receipt": "receipts/i13-c2-input-verification.json",
            "status": inputs["status"],
            "expanded_files_verified": reviewed["files_verified"],
            "training_rows_verified": reviewed["training_rows"],
            "source_code_clearance": False,
        }
    closed = {
        "F5 exact remote dataset versions from A; local membership is verified",
        "F5 dataset resource versions and file membership from A",
        "Original I13/C2 per-input leakage and provenance receipts from A",
    }
    result["unresolved_fields"] = [
        f for f in result["unresolved_fields"] if f not in closed
    ]
    result["validation_scope"] = (
        "Recorded model outputs, input byte membership and ancestry are verified. "
        "Historical LLM source clearance and incomplete merge sources remain open. "
        "This is a partial draft, not a reproduction run or image qualification."
    )
    return result


def attach_partial_source_review(stage, directory, review):
    """Require exact reviewed membership before describing a partial snapshot."""
    if review["status"] != "BYTE_PINS_PASS_STRICT_SOURCE_SCAN_FAIL":
        raise ValueError("Expected an unresolved strict source review")
    pins = stage["source_files_sha256"]
    blocked = {row["path"]: row["sha256"] for row in review["blocked_files"]}
    if len(blocked) != len(review["blocked_files"]) or not blocked:
        raise ValueError("Missing or duplicate blocked source membership")
    if any(pins.get(name) != pin for name, pin in blocked.items()):
        raise ValueError("Blocked source pins differ")
    present = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise ValueError("Source snapshot contains a symlink")
        if path.is_file():
            present[path.relative_to(directory).as_posix()] = digest(path)
    expected = {name: pin for name, pin in pins.items() if name not in blocked}
    if present != expected or len(present) != review["files_clear"]:
        raise ValueError("Partial source membership differs from review")
    if len(pins) != review["files_verified"]:
        raise ValueError("Reviewed source count differs")
    result = copy.deepcopy(stage)
    result.update(
        source_availability="partial_strict_clear_files_only",
        included_source_files=len(present),
        missing_source_files=sorted(blocked),
        source_review_receipt="receipts/merge-source-verification.json",
    )
    return result


def attach_source_origin_review(draft, dossier, review):
    """Require a separate origin decision and complete exact stage membership."""
    if review["status"] != "PASS_REVIEWED_ALLOWED_SOURCE_ORIGIN":
        raise ValueError("Independent source-origin review did not pass")
    if review["source_bytes_changed"] or review["scanner_changed"]:
        raise ValueError("Origin review must preserve source and scanner bytes")
    reviewed = review["stage_source_files_sha256"]
    if set(reviewed) != {stage["id"] for stage in draft["stages"]}:
        raise ValueError("Origin review stage membership differs")
    result = copy.deepcopy(draft)
    for stage in result["stages"]:
        expected = stage["source_files_sha256"]
        if reviewed[stage["id"]] != expected:
            raise ValueError("Origin review source pins differ")
        directory = dossier / "stages" / stage["id"]
        present = {}
        for path in directory.rglob("*"):
            if path.is_symlink():
                raise ValueError("Complete source contains a symlink")
            if path.is_file():
                present[path.relative_to(directory).as_posix()] = digest(path)
        if present != expected:
            raise ValueError("Complete source membership or bytes differ")
        stage.update(
            source_availability="included_and_byte_verified",
            included_source_files=len(present),
            source_review_receipt="receipts/source-origin-review.json",
        )
        stage.pop("missing_source_files", None)
    source_items = {
        "Seven LLM stage source directories withheld pending unchanged strict guard",
        "Merge source clearance: 22 original files withheld by the unchanged strict scanner",
    }
    result["unresolved_fields"] = [
        value for value in result["unresolved_fields"] if value not in source_items
    ]
    if result["unresolved_fields"] or result["pending_stages"]:
        raise ValueError("S1 still has unresolved reproduction evidence")
    result.update(
        status="s1_complete_source_verified_not_reproduced",
        solution_scope="S1 selected F5-c1646 alpha1 and W-PL all5036 epoch4",
        complete_attachable=True,
        source_origin_review="receipts/source-origin-review.json",
        strict_source_scan_verdict=review["strict_scan_verdict"],
        validation_scope=(
            "Complete exact original source, recorded input ancestry and model output pins. "
            "Strict lexical failures are preserved with separate allowed-source adjudication. "
            "No training rerun, model execution, image qualification or tar verdict. "
            "Monday final selection and any additional stages belong to the later S2 dossier."
        ),
    )
    return result


def attach_executed_merge(draft, receipt, source_pins):
    """Bind measured merge metadata without clearing other dossier blockers."""
    result = copy.deepcopy(draft)
    pending = result["pending_stages"]
    if len(pending) != 1 or pending[0]["id"] != "f5-untied-merge":
        raise ValueError("Expected exactly one pending F5 merge")
    parent_id = pending[0]["depends_on"][0]
    parent = next(s for s in result["stages"] if s["id"] == parent_id)
    provenance = receipt["provenance"]
    for name, expected in provenance["adapter_files_sha256"].items():
        actual = parent["output_files_sha256"].get(
            "fit/checkpoints/c00001646/adapter/" + name
        )
        if actual != expected:
            raise ValueError("Merge adapter differs from the selected checkpoint")
    llm = receipt["models"]["llm"]
    if provenance["alpha"] != 1.0 or llm["alpha"] != 1.0:
        raise ValueError("Merge scale differs from the selected checkpoint")
    if receipt["training_performed"] or receipt["base_weights_exported"]:
        raise ValueError("Expected inference-only merge")
    if (
        receipt["models"]["asr"]["files_sha256"]
        != result["inference_files_sha256"]["asr"]
    ):
        raise ValueError("Merge changed the selected ASR export")
    if set(llm["files_sha256"]) != set(llm["files_bytes"]) or any(
        type(n) is not int or n <= 0 for n in llm["files_bytes"].values()
    ):
        raise ValueError("Incomplete merged output sizes")
    if not source_pins:
        raise ValueError("Missing measured merge source pins")
    snapshot_pins = dict(source_pins)
    source_path_mapping = {}
    if "Dockerfile" in snapshot_pins:
        if "Dockerfile.txt" in snapshot_pins:
            raise ValueError("Merge descriptor snapshot name already exists")
        snapshot_pins["Dockerfile.txt"] = snapshot_pins.pop("Dockerfile")
        source_path_mapping["Dockerfile.txt"] = "Dockerfile"
    result["stages"].append(
        {
            "id": receipt["job"],
            "component": "llm",
            "description": "Executed alpha1 untied FP16 merge of the selected adapter; no training.",
            "seed": receipt["seed"],
            "depends_on": [parent_id],
            "commands": [receipt["executed_worker_command"]],
            "environment": receipt["environment"],
            "source_commit": receipt["source_commit"],
            "source_files_sha256": snapshot_pins,
            "source_availability": "pending_complete_source_handoff",
            "original_kernel_url": "https://www.kaggle.com/code/"
            + receipt["kernel_slug"],
            "recorded_kernel_version": receipt["notebook_version"],
            "original_notebook_sha256": receipt["notebook_sha256"],
            "resources": [
                {
                    "url": "https://huggingface.co/"
                    + llm["name"]
                    + "/tree/"
                    + llm["revision"],
                    "revision": llm["revision"],
                    "files_sha256": provenance["base_files_sha256"],
                    "instructions": "Use the pinned base and the preceding selected adapter, in the recorded notebook layout.",
                }
            ],
            "output_files_sha256": {
                "release/package/models/llm/" + n: h
                for n, h in llm["files_sha256"].items()
            },
            "output_files_bytes": {
                "release/package/models/llm/" + n: size
                for n, size in llm["files_bytes"].items()
            },
            "provenance_receipt": "receipts/f5-executed-merge.json",
            "reproduction_run_performed": False,
            "local_weight_verification_pending_at_receipt": receipt[
                "local_weight_verification_pending"
            ],
            "gpu_parity_pass_at_receipt": receipt["gpu_parity_pass"],
        }
    )
    if source_path_mapping:
        result["stages"][-1].update(
            source_path_mapping=source_path_mapping,
            original_source_pins_receipt="receipts/f5-merge-verification.json",
            setup_instructions=(
                "The snapshot stores the original Dockerfile bytes as Dockerfile.txt "
                "for the frozen source-format validator. After reconstructing the "
                "original source root from this stage, run `cp Dockerfile.txt Dockerfile` "
                "there before the recorded merge command. Original source pins remain "
                "in receipts/f5-merge-verification.json. This filename adaptation "
                "does not change the descriptor bytes or recorded execution command."
            ),
        )
    result["pending_stages"] = []
    result["inference_files_sha256"]["llm"] = llm["files_sha256"]
    result["unresolved_fields"] = [
        s
        for s in result["unresolved_fields"]
        if not s.startswith("inference_files_sha256.llm:")
    ]
    result["validation_scope"] = (
        "Eleven measured stages with executed merge output pins. Historical LLM source, "
        "exact remote input versions and original data lineage remain unresolved. "
        "No local model, image, GPU parity or independent reproduction qualification."
    )
    stage_order(result["stages"])
    return result


def asr_stages(dossier, supplement):
    chain = read(dossier / "receipts/asr-chain.json")
    exported = read(dossier / "receipts/asr-export.json")
    base = read(dossier / "receipts/asr-base-model-manifest.json")
    resources = read(dossier / "receipts/asr-resources.json")["items"]
    data = next(r for r in resources if r["kind"] == "datasets")
    pilot = read(supplement / "receipts/pilot-collection.json")
    jobs = [s["id"] for s in chain["stages"]]
    jobs.append("v23b-wpl-all-export-02")
    result = []
    for index, job in enumerate(jobs):
        source = read(dossier / "receipts" / (job + "-source.json"))
        directory = dossier / "stages" / job
        pins = source_pins(directory)
        if any(pins.get(n) != h for n, h in source["source_sha256"].items()):
            raise ValueError("ASR source differs from the verified supplement")
        kernel = next(r for r in resources if r["ref"].endswith("/zaic26-" + job))
        stage = {
            "id": job,
            "component": "asr",
            "seed": 2026,
            "depends_on": [jobs[index - 1]] if index else [],
            "source_files_sha256": pins,
            "source_availability": "included_and_byte_verified",
            "recorded_kernel_version": source["kernel_version"],
            "original_notebook_sha256": source["notebook_sha256"],
            "original_kernel_url": kernel["url"],
            "environment": {"PYTHONPATH": "scripts:src"},
            "reproduction_run_performed": False,
        }
        if index < 2:
            plan = read(directory / "training-plan.json")
            stage.update(
                description=(
                    "Original all-clips pilot to the recorded interrupted checkpoint."
                    if index == 0
                    else "Exact pilot resume, then the approved fresh optimizer phase through epoch four."
                ),
                commands=[
                    [
                        "python",
                        "-c",
                        (
                            "import json; from pathlib import Path; "
                            "from v23_asr_wpl_worker import run; "
                            "run(json.load(open('training-plan.json')), Path.cwd())"
                        ),
                    ]
                ],
                working_directory_requirement=(
                    "Use the recorded Kaggle layout with pinned inputs mounted under /kaggle/input "
                    "and a fresh /kaggle/working. Run from this stage directory."
                ),
                resources=[
                    {
                        "url": data["url"],
                        "revision": str(data["version"]),
                        "instructions": "Mount the exact private dataset; the worker verifies each training clip and both manifests.",
                        "files_sha256": {
                            "clips.jsonl": plan["clips_sha256"],
                            "manifest.json": plan["manifest_sha256"],
                        },
                    },
                    {
                        "url": "https://huggingface.co/"
                        + base["model"]
                        + "/tree/"
                        + base["revision"],
                        "revision": base["revision"],
                        "instructions": "Use this immutable revision. Small-file hashes were fetched; the original weight hash is LFS metadata, not a local full-weight rehash.",
                        "files_sha256": {f["name"]: f["sha256"] for f in base["files"]},
                    },
                ],
            )
            if index == 0:
                wanted = [
                    "wpl-initial/latest/resume.json",
                    "wpl-initial/identity.json",
                    "pilot-verdict.json",
                ]
                stage["output_files_sha256"] = {
                    n: pilot["files_sha256"][n] for n in wanted
                }
            else:
                stage["resources"].append(
                    {
                        "url": result[0]["original_kernel_url"],
                        "revision": "1",
                        "instructions": "Mount the original pilot output, including checkpoint tensors. The resume file records their hashes.",
                        "files_sha256": result[0]["output_files_sha256"],
                    }
                )
                stage["output_files_sha256"] = {
                    "wpl-continuation/" + n: h
                    for n, h in exported["training_receipts_sha256"].items()
                }
                stage["output_files_sha256"].update(
                    {
                        "wpl-continuation/best/" + n: h
                        for n, h in exported["checkpoint_sha256"].items()
                    }
                )
        else:
            stage.update(
                description="Export the completed full ASR fine-tune as FP16 inference files; no model training.",
                commands=[
                    [
                        "python",
                        "scripts/v22_asr_export.py",
                        "--final",
                        "asr-final",
                        "--selection",
                        "export-recipe.json",
                        "--output",
                        "inference-export",
                    ]
                ],
                setup_instructions="Mount or link the exact continuation wpl-continuation directory at asr-final within this stage. inference-export must be a fresh destination.",
                resources=[
                    {
                        "url": result[1]["original_kernel_url"],
                        "revision": "1",
                        "instructions": "Download the recorded continuation output and verify the checkpoint and receipt hashes before export.",
                        "files_sha256": result[1]["output_files_sha256"],
                    }
                ],
                output_files_sha256={
                    "inference-export/" + n: h
                    for n, h in exported["files_sha256"].items()
                },
            )
        result.append(stage)
    return result


def build(dossier, supplement):
    chain = read(dossier / "chain.json")
    stages = copy.deepcopy(chain["llm_stages"])
    for stage in stages:
        stage["source_availability"] = "withheld_pending_unchanged_source_guard"
    f5 = stages[-1]
    checkpoint = read(dossier / "receipts/f5-checkpoint.json")
    f5["description"] = (
        "Continue C2 with the exact F5 crossfit pool snapshot; select checkpoint c00001646."
    )
    f5["environment"] = {}
    f5["output_files_sha256"] = {
        "fit/checkpoints/c00001646/adapter/" + n: h
        for n, h in checkpoint["adapter_sha256"].items()
    }
    f5["output_files_sha256"]["fit/checkpoints/c00001646/training.json"] = digest(
        dossier / "receipts/f5-checkpoint.json"
    )
    f5["source_files_sha256"].update(
        {
            "notebook.ipynb": digest(
                dossier.parent
                / "reproduction-source-review/stages"
                / f5["id"]
                / "notebook.ipynb"
            ),
            "v22-plan.json": read(dossier / "receipts/f5-training-inputs.json")[
                "plan_sha256"
            ],
        }
    )
    for resource in f5["resources"]:
        if resource.get("membership_status") == "verified_local_upload_and_runtime":
            resource["instructions"] = (
                "Local upload membership and executed input hashes are verified in "
                "receipts/f5-resource-membership.json. The exact remote dataset "
                "version remains OPEN; do not select the latest version by default."
            )
        else:
            resource["instructions"] = (
                "OPEN: A must provide the original dataset version and file membership; retain the asset hashes without guessing membership."
            )
    stages.extend(asr_stages(dossier, supplement))
    stage_order(stages)
    draft = {
        "format": "v22-training-reproduction",
        "status": "draft_incomplete_not_attachable",
        "training_data_policy": "train-only",
        "inference_files_sha256": {"llm": {}, "asr": chain["inference_asr_sha256"]},
        "stages": stages,
        "unresolved_fields": [
            "inference_files_sha256.llm: exact frozen F5 merge outputs from B",
            (
                "F5 exact remote dataset versions from A; local membership is verified"
                if all(
                    r.get("membership_status") == "verified_local_upload_and_runtime"
                    for r in f5["resources"]
                )
                else "F5 dataset resource versions and file membership from A"
            ),
            "Seven LLM stage source directories withheld pending unchanged strict guard",
            "Original I13/C2 per-input leakage and provenance receipts from A",
        ],
        "pending_stages": [
            {
                "id": "f5-untied-merge",
                "component": "llm",
                "depends_on": [f5["id"]],
                "status": "Await B executed command, source pins and output weight hashes",
            }
        ],
        "validation_scope": "Field-compatible draft only. The production validator must reject the missing frozen LLM pins. No source scan, image check or GPU reproduction is implied.",
    }
    merge_path = dossier / "receipts/f5-executed-merge.json"
    if merge_path.exists():
        merge = read(merge_path)
        evidence = read(dossier / "receipts/f5-merge-verification.json")
        if evidence["supplement_sha256"] != digest(merge_path):
            raise ValueError("Merge receipt changed since verification")
        draft = attach_executed_merge(draft, merge, evidence["source_files_sha256"])
    versions = dossier / "receipts/f5-version-verification.json"
    inputs = dossier / "receipts/i13-c2-input-verification.json"
    if versions.exists() and inputs.exists():
        draft = attach_input_review(draft, read(versions), read(inputs))
    merge_review = dossier / "receipts/merge-source-verification.json"
    origin_review = dossier / "receipts/source-origin-review.json"
    if origin_review.exists():
        draft = attach_source_origin_review(draft, dossier, read(origin_review))
        launch_receipts = {
            "original_notebook_in_dossier": "receipts/f5-merge-notebook.ipynb",
            "original_preflight_in_dossier": "receipts/f5-merge-preflight.json",
            "original_source_release_in_dossier": "receipts/f5-merge-source-release.json",
        }
        if all((dossier / name).is_file() for name in launch_receipts.values()):
            draft["stages"][-1].update(launch_receipts)
            draft["stages"][-1]["original_notebook_setup"] = (
                "Run the first code cell of the exact merge notebook from receipts/ "
                "in the original Kaggle environment with the three input datasets "
                "recorded in its preflight. The notebook verifies source and model "
                "pins, installs recorded dependencies and computes its worker budget."
            )
    elif merge_review.exists():
        review = read(merge_review)
        stage = draft["stages"][-1]
        directory = dossier / "stages" / stage["id"]
        draft["stages"][-1] = attach_partial_source_review(stage, directory, review)
        draft["unresolved_fields"].append(
            f"Merge source clearance: {len(review['blocked_files'])} original files "
            "withheld by the unchanged strict scanner"
        )
    return draft


def index_dossier(dossier):
    files = {}
    for p in sorted(dossier.rglob("*")):
        if not p.is_file() or p.name in {"FILES.json", "manifest.json"}:
            continue
        if p.is_symlink():
            raise ValueError("Dossier must contain local evidence, not symlinks")
        files[p.relative_to(dossier).as_posix()] = digest(p)
    write(dossier / "FILES.json", files)
    descriptor_path = dossier / "reproduction.draft.json"
    manifest = {
        "time": datetime.now(timezone.utc).isoformat(),
        "status": (
            read(descriptor_path)["status"]
            if descriptor_path.exists()
            else "draft_partial_LLM_source_pending"
        ),
        "files_sha256": {**files, "FILES.json": digest(dossier / "FILES.json")},
        "training_data_embedded": False,
        "weights_embedded": False,
        "index_rule": "FILES indexes content only; manifest also binds FILES. Neither index contains its own hash.",
    }
    write(dossier / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dossier", type=Path, required=True)
    parser.add_argument("--supplement", type=Path, required=True)
    args = parser.parse_args()
    draft = build(args.dossier, args.supplement)
    write(args.dossier / "reproduction.draft.json", draft)
    if draft.get("complete_attachable"):
        write(args.dossier / "reproduction.json", draft)
    manifest = index_dossier(args.dossier)
    print(
        json.dumps(
            {
                "stages": len(draft["stages"]),
                "files": len(manifest["files_sha256"]),
                "status": draft["status"],
            }
        )
    )


if __name__ == "__main__":
    main()
