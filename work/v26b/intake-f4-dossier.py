"""Verify and stage C's exact F4 dossier without changing the model export."""

import copy
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from v22_release_reproduction import attach, digest, relative, validate, verify

from lifemate.run_io import atomic_json


def main():
    ship = Path.cwd()
    root = (ship / "outputs").resolve().parent
    bus = root / "outputs/handoff/v22"
    release_root = root / "outputs/release/v26-s2-pre"
    source = release_root / "weights-export-context"
    destination = release_root / "f4-dossier-attachment"
    staging = release_root / "f4-dossier-attachment.incomplete"
    assert not destination.exists() and not staging.exists()
    assert shutil.disk_usage(root).free / 2**30 >= 80

    handoff = json.loads((bus / "C2B.json").read_text())["v26_f4_dossier"]
    assert handoff["status"] == "COMPLETE_ATTACHABLE_F4_DOSSIER"
    assert handoff["complete_attachable"] is True
    assert handoff["new_or_unreviewed_findings"] == 0
    dossier = root / handoff["path"]
    checks = {
        dossier / "reproduction.json": handoff["descriptor_sha256"],
        dossier / "manifest.json": handoff["manifest_sha256"],
        dossier / "FILES.json": handoff["file_index_sha256"],
        dossier / handoff["source_validation_receipt"]: handoff["source_validation_sha256"],
        root / handoff["report"]: handoff["report_sha256"],
        root / handoff["final_scan"]: handoff["final_scan_sha256"],
        source / "release.json": handoff["export_release_sha256"],
    }
    for path, expected in checks.items():
        assert digest(path) == expected, path
    prior = json.loads((source / "release.json").read_text())
    descriptor = json.loads((dossier / "reproduction.json").read_text())
    index = json.loads((dossier / "manifest.json").read_text())
    files_index = json.loads((dossier / "FILES.json").read_text())
    assert prior["status"] == "qualification"
    assert not any(k in prior for k in ("parity", "qualification_receipt", "sealed_at"))
    validate(descriptor, prior)
    assert descriptor["complete_attachable"] is True
    assert not descriptor["unresolved_fields"] and not descriptor["pending_stages"]
    assert descriptor["export_release_sha256"] == handoff["export_release_sha256"]
    assert index["descriptor_sha256"] == handoff["descriptor_sha256"]

    dossier_files = {}
    for path in dossier.rglob("*"):
        assert not path.is_symlink(), path
        if path.is_file():
            name = path.relative_to(dossier).as_posix()
            relative(name)
            dossier_files[name] = digest(path)
    assert set(dossier_files) == set(index["files_sha256"]) | {"manifest.json"}
    assert set(files_index["files"]) == set(dossier_files) - {"manifest.json", "FILES.json"}
    for name, expected in index["files_sha256"].items():
        assert dossier_files[name] == expected, name
    for name, expected in files_index["files"].items():
        assert dossier_files[name] == expected["sha256"], name
        assert (dossier / name).stat().st_size == expected["bytes"], name
    source_count = 0
    for stage in descriptor["stages"]:
        for name, expected in stage["source_files_sha256"].items():
            assert dossier_files["stages/" + stage["id"] + "/" + name] == expected
            source_count += 1
    assert source_count == handoff["source_files"] == 1203
    assert len(dossier_files) == handoff["delivered_files"] == 1258

    references = set()

    def collect_references(value):
        if isinstance(value, dict):
            for item in value.values():
                collect_references(item)
        elif isinstance(value, list):
            for item in value:
                collect_references(item)
        elif (isinstance(value, str)
              and value.startswith(("receipts/", "stages/"))
              and not any(char.isspace() for char in value)):
            references.add(value)

    for name in dossier_files:
        if name.startswith("stages/"):
            continue
        path = dossier / name
        if path.suffix == ".json":
            collect_references(json.loads(path.read_text()))
        elif path.suffix == ".md":
            references.update(re.findall(r"(?:receipts|stages)/[A-Za-z0-9_./-]+", path.read_text()))
    references = {name.rstrip(".") for name in references}
    legacy_asr_receipts = {
        "receipts/asr-resources.json",
        "receipts/asr-base-model-manifest.json",
        "receipts/asr-measured-hours.json",
        "receipts/asr-export.json",
    }
    aliases = {}
    for name in references:
        relative(name.rstrip("/"))
        if not (dossier / name).exists():
            # Retain original historical receipt bytes. Add exact pinned copies
            # at their cited paths instead of rewriting the inherited receipt.
            assert name in legacy_asr_receipts, name
            original = "receipts/inherited/" + Path(name).name
            assert original in dossier_files
            aliases[name] = {"source": original, "sha256": dossier_files[original]}

    b12 = json.loads((bus / "v24B-B12.done").read_text())
    protected = dict(b12["protected_files_sha256"])
    protected["outputs/handoff/v22/v24B-B12.done"] = digest(bus / "v24B-B12.done")
    for name, expected in protected.items():
        assert digest(root / name) == expected, name
    for name, expected in prior["source_sha256"].items():
        relative(name)
        assert (source / name).resolve().is_relative_to(source.resolve())
        assert digest(source / name) == expected, name

    staging.mkdir()
    for name in prior["source_sha256"]:
        path = staging / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, path)
    prepared = copy.deepcopy(prior)
    prepared["status"] = "provenance-preparation"
    prepared["preparation_scope"] = {
        "inherited_export_sha256": handoff["export_release_sha256"],
        "model_files_materialized": False,
        "D_frozen_controller_integrated": False,
        "GPU_parity_measured": False,
        "image_built": False,
        "final_source": False,
    }
    atomic_json(staging / "release.json", prepared)
    attach(staging, dossier, descriptor)
    training = staging / "training_code"
    assert digest(training / "reproduction.json") == handoff["descriptor_sha256"]
    supplemental = 0
    for name, expected in dossier_files.items():
        target = training / name
        if target.exists() and name != "README.md":
            assert digest(target) == expected, name
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dossier / name, target)
            supplemental += 1
        assert digest(target) == expected, name
    for name, alias in aliases.items():
        target = training / name
        assert not target.exists(), name
        shutil.copy2(dossier / alias["source"], target)
        assert digest(target) == alias["sha256"], name
    prepared = json.loads((staging / "release.json").read_text())
    prepared["source_sha256"].update({"training_code/" + n: h for n, h in dossier_files.items()})
    prepared["source_sha256"].update({
        "training_code/" + n: entry["sha256"] for n, entry in aliases.items()
    })
    atomic_json(staging / "release.json", prepared)
    verify(staging, prepared)
    for name, expected in prepared["source_sha256"].items():
        assert digest(staging / name) == expected, name
    for name in references:
        assert (training / name).exists(), name
    assert not (staging / "package/models").exists()
    for path, expected in checks.items():
        assert digest(path) == expected, path
    for name, expected in protected.items():
        assert digest(root / name) == expected, name
    staging.rename(destination)
    verify(destination, prepared)

    record = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "status": "F4_DOSSIER_INTAKE_AND_SOURCE_ATTACHMENT_VERIFIED",
        "context": str(destination.relative_to(root)),
        "context_status": prepared["status"],
        "context_release_sha256": digest(destination / "release.json"),
        "C_handoff_time": handoff["time"],
        "C_report": handoff["report"],
        "C_report_sha256": handoff["report_sha256"],
        "descriptor_sha256": handoff["descriptor_sha256"],
        "manifest_sha256": handoff["manifest_sha256"],
        "file_index_sha256": handoff["file_index_sha256"],
        "export_release_sha256": handoff["export_release_sha256"],
        "export_source_commit": prior["source_commit"],
        "stages": len(descriptor["stages"]),
        "stage_source_files": source_count,
        "dossier_files": len(dossier_files),
        "attached_training_files": len(dossier_files) + len(aliases),
        "legacy_receipt_aliases": aliases,
        "legacy_reference_repair": "Four original asr-chain receipt references predate the inherited/ relocation. Byte-identical pinned copies at the original cited paths resolve them without editing any C dossier byte.",
        "supplemental_files_copied_including_readme": supplemental,
        "source_pins_total": len(prepared["source_sha256"]),
        "dossier_relative_references_checked": len(references),
        "dossier_relative_references": sorted(references),
        "descriptor_bytes_equal_C": True,
        "all_dossier_bytes_equal_C": True,
        "all_pinned_source_hashes": "PASS",
        "model_maps_match_verified_export": True,
        "model_bytes_rehashed_this_intake": False,
        "model_bytes_rehashed_by_C": handoff["model_bytes_rehashed"],
        "model_files_copied_or_loaded": False,
        "strict_scan_verdict": handoff["strict_scan_verdict"],
        "strict_findings": handoff["strict_findings"],
        "new_or_unreviewed_findings": handoff["new_or_unreviewed_findings"],
        "protected_S1_hashes": "PASS",
        "export_context_unchanged": True,
        "D_frozen_controller_integrated": False,
        "GPU_parity_measured": False,
        "S2_image_or_tar_GO": False,
        "B20_done": False,
        "free_gib": shutil.disk_usage(root).free / 2**30,
        "next": "Use D actual freeze as the final source base. Reattach this exact dossier and all support files to that new matching context, then verify before qualification. The preparation context has no model files or final controller.",
    }
    receipt = release_root / "f4-dossier-intake.json"
    assert not receipt.exists()
    atomic_json(receipt, record)
    print(json.dumps({k: v for k, v in record.items() if k != "dossier_relative_references"}, indent=2))


if __name__ == "__main__":
    main()
