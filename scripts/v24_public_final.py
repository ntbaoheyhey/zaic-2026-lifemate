"""Select only an exact collected final checkpoint for v24 public measurements."""

from __future__ import annotations

import json
from pathlib import Path

from v22_evaluate import checkpoint_spec
from v22_results import collected_wave_pilot
from v24_mining_prepare import file_sha
from v24_wave_prepare import final_parent


def select_final(parent, collected):
    collected = Path(collected)
    state, resume = final_parent(parent, collected)
    latest = json.loads((collected / "fit/latest.json").read_text())
    checkpoint = latest["checkpoint"]
    receipt = json.loads((collected / "collection.json").read_text())
    if parent["config"].get("wave_pilot"):
        pilot = collected_wave_pilot(parent, collected, receipt)
        if pilot is None or pilot["value"] != "pass":
            raise ValueError("Public wave final requires its measured passing pilot")
    folder = collected / "fit/checkpoints" / checkpoint
    for path in (
        folder / "input-provenance.json",
        collected / "fit/input-provenance.json",
    ):
        if file_sha(path) != receipt["files_sha256"].get(
            path.relative_to(collected).as_posix()
        ):
            raise ValueError("Final checkpoint provenance differs from its collection")
    if file_sha(folder / "input-provenance.json") != file_sha(
        collected / "fit/input-provenance.json"
    ):
        raise ValueError("Final checkpoint belongs to a different training input")
    rule = "Exact final checkpoint; no development-score ranking"
    if receipt["remote_status"] in {"CANCELLED", "CANCEL_ACKNOWLEDGED"}:
        rule = (
            "Last fully saved checkpoint after cancellation; "
            "unsaved training tail is unavailable; no development-score ranking"
        )
    return {
        "checkpoint": checkpoint,
        "sources_seen": state["sources_seen"],
        "training_sha256": file_sha(folder / "training.json"),
        "resume_receipt_sha256": resume["receipt_sha256"],
        "collection_sha256": file_sha(collected / "collection.json"),
        "collection_status": receipt["remote_status"],
        "selection_rule": rule,
    }


def final_spec(parent, collected, asr_pins):
    selection = select_final(parent, collected)
    checkpoint = selection["checkpoint"]
    folder = Path(collected) / "fit/checkpoints" / checkpoint
    spec = checkpoint_spec(parent["config"], folder)
    spec.update(
        adapter_directory=f"checkpoints/{checkpoint}/adapter",
        checkpoint_record=f"checkpoints/{checkpoint}/training.json",
        asr_sha256=asr_pins,
    )
    return selection, spec
