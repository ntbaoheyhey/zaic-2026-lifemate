"""Select the first authorized A3 public checkpoint from collected metadata."""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from lifemate.run_io import atomic_json
from v22_training import sha


def select(entry, collected):
    receipt_path = collected / "collection.json"
    if not receipt_path.exists():
        return None
    receipt = json.loads(receipt_path.read_text())
    assert receipt["job"] == entry["job"]
    assert receipt["weights_downloaded"] is False
    pins = receipt["files_sha256"]
    candidates = []
    for path in (collected / "fit/checkpoints").glob("c*/training.json"):
        relative = path.relative_to(collected).as_posix()
        assert pins[relative] == sha(path)
        record = json.loads(path.read_text())
        seen = record["state"]["sources_seen"]
        assert int(path.parent.name[1:]) == seen
        if entry.get("epoch_end_only"):
            eligible = record["epoch_end"] is True
        elif "first_public_sources" in entry:
            eligible = seen >= entry["first_public_sources"]
        else:
            eligible = seen > entry["segment2_start_sources"] and (
                record["epoch_end"] or seen >= entry["fallback_minimum_sources"]
            )
        if eligible:
            candidates.append((seen, path.parent, record))
    if not candidates:
        return None
    seen, folder, record = min(candidates, key=lambda item: item[0])
    for path in (folder / "input-provenance.json", folder / "resume-receipt.json"):
        assert pins[path.relative_to(collected).as_posix()] == sha(path)
    assert sha(folder / "input-provenance.json") == pins["fit/input-provenance.json"]
    resume = json.loads((folder / "resume-receipt.json").read_text())
    assert resume["next_position"] == {
        key: record["state"][key] for key in ("epoch", "cursor", "sources_seen")
    }
    assert resume["fingerprint"] == record["state"]["fingerprint"]
    return {
        "checkpoint": folder.name,
        "sources_seen": seen,
        "epoch_end": record["epoch_end"],
        "training_sha256": sha(folder / "training.json"),
        "resume_receipt_sha256": sha(folder / "resume-receipt.json"),
        "collection_sha256": sha(receipt_path),
        "collection_status": receipt["remote_status"],
        "selection_rule": "First authorized source-count or epoch-end checkpoint; no metric gate",
    }


def main():
    path = Path("outputs/handoff/v22/v23A-A3-public-plan.json")
    plan = json.loads(path.read_text())
    changed = []
    for entry in plan["jobs"]:
        selected = select(entry, Path("outputs/kaggle") / entry["job"] / "collected")
        if selected is None:
            continue
        if entry.get("selected_checkpoint") is not None:
            assert entry["selected_checkpoint"] == selected, "Preserve an existing selection"
            continue
        entry["selected_checkpoint"] = selected
        entry["status"] = "CHECKPOINT_SELECTED_PUBLIC_PREPARATION_REQUIRED"
        changed.append({"arm": entry["arm"], **selected})
    if changed:
        plan["updated_at"] = datetime.now().astimezone().isoformat()
        atomic_json(path, plan)
    print(json.dumps({"new_selections": changed, "gpu_jobs_launched": 0}))


if __name__ == "__main__":
    main()
