"""Build an exact B continuation, gating epoch 2 on the local T100 result."""

import argparse
import copy
import json
from pathlib import Path

from kaggle_inputs import sha256_file
from kaggle_preflight import preflight
from v15_train_core import validate_epoch_gate, validate_progress


def require_boundary(record, checkpoint, config, bundle_sha, through_epoch, gate):
    progress = record["progress"]
    if record["status"] not in {"time-boundary", "epoch-complete"}:
        raise ValueError("Parent has no resumable training boundary")
    if (
        checkpoint["progress"] != progress
        or checkpoint["provenance"] != record["provenance"]
    ):
        raise ValueError("Parent progress/provenance mismatch")
    if (
        record["provenance"]["bundle_sha256"] != bundle_sha
        or record["provenance"]["config"] != config
    ):
        raise ValueError("Original training recipe or bundle changed")
    validate_progress(
        progress, config["expected_pairs"], config["accumulation"], config["epochs"]
    )
    if through_epoch not in (1, 2) or not progress["epoch"] < through_epoch:
        raise ValueError("Requested epoch is already complete or outside v16")
    if through_epoch == 2:
        if progress["epoch"] != 1:
            raise ValueError("Complete epoch 1 before starting epoch 2")
        validate_epoch_gate(gate or {}, config, bundle_sha)
    elif gate is not None:
        raise ValueError("Epoch 1 does not consume an epoch-2 gate")
    if set(checkpoint["files_sha256"]) != {
        "adapter_config.json",
        "adapter_model.safetensors",
        "training.pt",
    }:
        raise ValueError("Incomplete remote checkpoint manifest")


def build(template, parent, reports, bundle, output, through_epoch, gate_path=None):
    config = json.loads((bundle / "config.json").read_text())
    bundle_sha = sha256_file(bundle / "research-manifest.json")
    record = json.loads((reports / "training/run.json").read_text())
    checkpoint_path = reports / "training" / record["checkpoint"] / "progress.json"
    if checkpoint_path.resolve().parent.parent != (reports / "training").resolve():
        raise ValueError("Unsafe checkpoint path")
    checkpoint = json.loads(checkpoint_path.read_text())
    gate = json.loads(gate_path.read_text()) if gate_path else None
    require_boundary(record, checkpoint, config, bundle_sha, through_epoch, gate)
    progress_sha = sha256_file(checkpoint_path)
    if (
        through_epoch == 2
        and record["progress"]["cursor"] == 0
        and gate["epoch_checkpoint_sha256"] != progress_sha
    ):
        raise ValueError("Fit gate belongs to another epoch-one checkpoint")
    if output.exists():
        raise ValueError("Preserve existing job; use a fresh slug")
    notebook = json.loads((template / "kernel/notebook.ipynb").read_text())
    metadata = json.loads((template / "kernel/kernel-metadata.json").read_text())
    dataset_metadata = json.loads(
        (template / "upload/dataset-metadata.json").read_text()
    )
    if metadata["dataset_sources"] != [dataset_metadata["id"]]:
        raise ValueError("Original private dataset identity changed")
    parent_metadata = json.loads((parent / "kernel/kernel-metadata.json").read_text())
    source = "".join(notebook["cells"][0]["source"])
    if "resume_markers =" in source:
        raise ValueError("Use the original unmodified epoch-one notebook as template")
    source = source.replace(repr(template.name), repr(output.name))
    source += f"""
assert sha256_file(BUNDLE / "research-manifest.json") == {bundle_sha!r}
resume_markers = [p for p in INPUT.rglob("progress.json")
    if p.parent.name == {record["checkpoint"]!r} and sha256_file(p) == {progress_sha!r}]
assert len(resume_markers) == 1, ("checkpoint-layout", len(resume_markers))
RESUME = resume_markers[0].parent
resume_record = json.loads(resume_markers[0].read_text())
assert resume_record["provenance"]["bundle_sha256"] == {bundle_sha!r}
assert resume_record["provenance"]["config"] == config
assert resume_record["progress"] == {record["progress"]!r}
"""
    if gate:
        source += f"""\nepoch_gate = {gate!r}
from v15_train_core import validate_epoch_gate
validate_epoch_gate(epoch_gate, config, {bundle_sha!r})
GATE = WORK / "epoch1-gate.json"
GATE.write_text(json.dumps(epoch_gate, sort_keys=True) + "\\n")
"""
    notebook["cells"][0]["source"] = source.splitlines(True)
    source = "".join(notebook["cells"][1]["source"])
    old = '"--output",str(TRAIN),"--through-epoch","1","--seconds","33000"'
    if source.count(old) != 1:
        raise ValueError("Original training command changed")
    new = f'"--output",str(TRAIN),"--resume",str(RESUME),"--through-epoch","{through_epoch}","--seconds","33000"'
    if gate:
        new += ',"--epoch-gate",str(GATE)'
    source = source.replace(old, new)
    source = (
        f"""# Validate checkpoint bytes on Kaggle; no local checkpoint download.
for name, expected in resume_record["files_sha256"].items():
    assert name in {{"adapter_config.json", "adapter_model.safetensors", "training.pt"}}
    assert sha256_file(RESUME / name) == expected, ("checkpoint-hash", name)
(WORK / "resume.json").write_text(json.dumps({{
    "parent_job": {parent.name!r}, "parent_version": 1,
    "parent_progress_sha256": {progress_sha!r},
    "progress": resume_record["progress"], "remote_weights_verified": True,
}}, indent=2) + "\\n")
"""
        + source
    )
    notebook["cells"][1]["source"] = source.splitlines(True)
    for i, cell in enumerate(notebook["cells"]):
        cell["id"] = f"continuation-{i}"
        compile("".join(cell["source"]), f"continuation-{i}", "exec")
    metadata = copy.deepcopy(metadata)
    metadata.update(
        id=metadata["id"].rsplit("/", 1)[0] + "/notebook-zaic26-" + output.name,
        title="[Notebook]ZAIC26_" + output.name.replace("-", "_"),
        kernel_sources=[parent_metadata["id"]],
    )
    (output / "kernel").mkdir(parents=True)
    (output / "kernel/notebook.ipynb").write_text(json.dumps(notebook, indent=2) + "\n")
    (output / "kernel/kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    (output / "upload").mkdir()
    (output / "upload/dataset-metadata.json").write_text(
        json.dumps(dataset_metadata, indent=2) + "\n"
    )
    # Import frozen evaluation sources before temporary mount copies are removed.
    import sys

    sys.path[:0] = [str(bundle / "scripts"), str(bundle / "src")]
    import v15_candidate_panel

    if (
        not Path(v15_candidate_panel.__file__)
        .resolve()
        .is_relative_to(bundle.resolve())
    ):
        raise ValueError("Preflight must import the original frozen bundle")
    check = preflight(
        output / "kernel/notebook.ipynb", bundle, external_inputs=[reports]
    )
    receipt = {
        **check,
        "job": output.name,
        "parent_job": parent.name,
        "parent_version": 1,
        "dataset_reused": True,
        "four_layout_preflight": check["layouts"],
        "bundle_sha256": bundle_sha,
        "parent_progress_sha256": progress_sha,
        "checkpoint_files_sha256": checkpoint["files_sha256"],
        "progress": record["progress"],
        "through_epoch": through_epoch,
        "seconds": 33000,
        "weights_downloaded": False,
        "epoch_gate": gate,
        "gpu_hours_estimate": 12,
    }
    (output / "preflight.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "parent", "reports", "bundle", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--through-epoch", type=int, choices=(1, 2), required=True)
    parser.add_argument("--gate", type=Path)
    args = parser.parse_args()
    result = build(
        args.template,
        args.parent,
        args.reports,
        args.bundle,
        args.output,
        args.through_epoch,
        args.gate,
    )
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "job",
                    "through_epoch",
                    "four_layout_preflight",
                    "weights_downloaded",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
