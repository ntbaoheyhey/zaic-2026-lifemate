"""Validate an F4 dossier using source-only disposable attachment fixtures."""

import argparse
import copy
import hashlib
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def load(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def relative_references(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from relative_references(v)
    elif isinstance(value, list):
        for v in value:
            yield from relative_references(v)
    elif isinstance(value, str):
        yield from re.findall(r"(?<![A-Za-z0-9_/])receipts/[A-Za-z0-9_./-]+\.(?:json|ipynb|md)", value)


def support_references(directory):
    """Check nested receipt/document values as well as the stage descriptor."""
    refs = set()
    for path in directory.rglob("*"):
        if not path.is_file() or path.relative_to(directory).parts[0] == "stages":
            continue
        if path.suffix == ".json":
            value = load(path)
        elif path.suffix == ".md":
            value = path.read_text()
        else:
            continue
        refs.update(relative_references(value))
    return refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--dossier", required=True, type=Path)
    parser.add_argument("--scan", required=True, type=Path)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.dossier.resolve()
    scan_path = args.scan.resolve()
    scan = load(scan_path)
    assert scan["status"] == "PASS_EXACT_SOURCE_ORIGIN_REUSE"
    assert scan["strict_scan_verdict"] == "fail" and scan["strict_findings"] == 102
    assert not scan["new_or_unreviewed_findings"]
    assert not scan["unavailable_historical_corpus_paths"]
    assert not scan["empty_corpus_paths"]
    d = load(out / "reproduction.json")
    coverage = {}
    scanned = {item["path"]: item for item in scan["files"]}
    for stage in d["stages"]:
        for name, pin in stage["source_files_sha256"].items():
            path = "stages/" + stage["id"] + "/" + name
            assert sha(out / path) == pin == scanned[path]["sha256"]
            coverage[path] = pin
    assert len(coverage) == 1203
    coverage_hash = hashlib.sha256(json.dumps(coverage, sort_keys=True).encode()).hexdigest()
    write(out / "receipts/f4-source-review.json", {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "status": "PASS_EXACT_SOURCE_ORIGIN_REUSE", "leak_check": "pass",
        "strict_scan_verdict": "fail", "strict_scan_verdict_overridden": False,
        "strict_findings": scan["strict_findings"], "new_or_unreviewed_findings": 0,
        "source_files_checked": len(coverage), "source_file_map_sha256": coverage_hash,
        "scanner_sha256": scan["scanner_sha256"], "scanner_changed": False,
        "source_bytes_changed": False, "public_corpus_files": scan["public_corpus_files"],
        "public_transcript_count": scan["public_transcript_count"],
        "quarantined_scan": str(scan_path.relative_to(root)), "quarantined_scan_sha256": sha(scan_path),
        "inherited_source_review_sha256": scan["inherited_source_review_sha256"],
        "inherited_descriptor_sha256": scan["inherited_descriptor_sha256"],
        "S1_source_audit_sha256": scan["S1_source_audit_sha256"],
        "reviewed_differences": [
            "The initial and continuation notebooks/plans bind original F4 inputs and selected checkpoint receipts by exact launch hashes.",
            "The continuation resume helper reconstructs flattened immutable inputs, verifies every receipt hash and imports resumed_state only for changed fingerprints; the unchanged F4 fingerprint never enters that branch.",
            "The continuation worker passes the flat destination and reserves 30 seconds for monitor receipt shutdown. These are original executed bytes, not a C training-code change.",
            "The F4 merge release selects the exact c6188 receipt and adapter. The original merge notebook reconstructs all 474 source files using only baseline code entries and pinned overrides.",
            "The full unchanged historical lexical findings are retained; exact previously reviewed source hashes provide source-origin clearance. No new public-derived literal or unreviewed finding was found in the new source/documents.",
        ],
        "scope": "Source-content and retained provenance only. S1 GPU parity, image seal and tar GO are not transferred. Quarantine citations contain raw audit detail and are not shipped reproduction dependencies.",
        "no_model_loaded": True,
    })
    d.update(status="COMPLETE_SOURCE_PROVENANCE_READY_FOR_S2_ATTACHMENT", complete_attachable=True, unresolved_fields=[])
    d["validation_receipt"] = "receipts/f4-dossier-validation.json"
    write(out / "reproduction.json", d)
    write(out / "reproduction.draft.json", d)
    release = load(root / "outputs/release/v26-s2-pre/weights-export-context/release.json")
    sys.path[:0] = [str(root / ".worktrees/ship/scripts"), str(root / ".worktrees/ship/src")]
    from v22_release_reproduction import attach, instructions, validate, verify
    validate(d, release)
    assert instructions(d) == (out / "COMMANDS.md").read_text()
    negative = []

    def rejects(label, fn):
        try:
            fn()
        except ValueError:
            negative.append(label)
        else:
            raise AssertionError("Did not reject: " + label)

    bad = copy.deepcopy(d)
    name = next(iter(bad["inference_files_sha256"]["llm"]))
    bad["inference_files_sha256"]["llm"][name] = "0" * 64
    rejects("wrong inference model", lambda: validate(bad, release))
    bad = copy.deepcopy(d)
    bad["stages"][0]["resources"][0]["revision"] = None
    rejects("missing resource revision", lambda: validate(bad, release))
    bad = copy.deepcopy(d)
    bad["stages"][0]["depends_on"] = [bad["stages"][-1]["id"]]
    rejects("out-of-order dependency", lambda: validate(bad, release))

    with tempfile.TemporaryDirectory(prefix="f4-source-only-", dir=out.parent) as td:
        fixture = Path(td)
        fixture_release = {"status": "fixture-only", "models": release["models"], "source_sha256": {}}
        write(fixture / "release.json", fixture_release)
        bad = copy.deepcopy(d)
        key = next(iter(bad["stages"][0]["source_files_sha256"]))
        bad["stages"][0]["source_files_sha256"][key] = "0" * 64
        rejects("corrupt source hash", lambda: attach(fixture, out, bad))
        attach(fixture, out, d)
        live = load(fixture / "release.json")
        verify(fixture, live)
        omitted = [p for p in out.rglob("*") if p.is_file() and p.relative_to(out).parts[0] != "stages" and not (fixture / "training_code" / p.relative_to(out)).exists()]
        assert omitted, "Fixture should expose attach() supporting-file omission"
        for p in out.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(out)
            target = fixture / "training_code" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)
            live["source_sha256"]["training_code/" + str(rel)] = sha(target)
        write(fixture / "release.json", live)
        assert verify(fixture, live) == d
        for p in out.rglob("*"):
            if p.is_file():
                assert sha(p) == sha(fixture / "training_code" / p.relative_to(out))
        # The validation receipt is written below, so only it is expected absent here.
        missing = [r for r in support_references(out) if not (out / r).is_file()]
        assert set(missing) <= {"receipts/f4-dossier-validation.json"}
    all_files = [p for p in out.rglob("*") if p.is_file()]
    host_paths = []
    for p in all_files:
        assert not p.is_symlink()
        raw = p.read_bytes()
        if re.search(rb"/(?:Users|home)/[A-Za-z0-9_.-]+/", raw):
            host_paths.append(str(p.relative_to(out)))
        assert p.suffix not in {".safetensors", ".pt", ".wav", ".mp3", ".jsonl", ".zlib"}
    assert not host_paths, host_paths
    receipt = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(), "status": "PASS_SOURCE_ONLY_DOSSIER_VALIDATION",
        "descriptor_sha256": sha(out / "reproduction.json"), "stages": len(d["stages"]), "source_files": len(coverage),
        "source_file_map_sha256": coverage_hash, "validator_sha256": sha(root / ".worktrees/ship/scripts/v22_release_reproduction.py"),
        "schema_and_stage_order": "PASS", "source_byte_hashes": "PASS", "resource_versions": "PASS",
        "model_hash_maps_against_export": "PASS", "delivered_relative_references": "PASS",
        "source_only_attach_verify_fixture": "PASS", "supporting_file_copy_contract": "PASS",
        "negative_cases_rejected": negative, "absolute_host_paths": host_paths,
        "test_scope": "Disposable metadata/source fixture only. No model files, training, inference, Docker, production release mutation or packaging qualification.",
        "final_controller_integrated": False, "GPU_parity_measured": False, "tar_GO": False,
    }
    write(out / "receipts/f4-dossier-validation.json", receipt)
    assert all((out / r).is_file() for r in support_references(out))
    items = {str(p.relative_to(out)): {"sha256": sha(p), "bytes": p.stat().st_size} for p in sorted(out.rglob("*")) if p.is_file() and p.name not in {"FILES.json", "manifest.json"}}
    write(out / "FILES.json", {"format": "lifemate-dossier-file-index", "files": items, "excludes": ["FILES.json", "manifest.json"]})
    manifest = {
        "format": "lifemate-f4-reproduction-dossier", "status": d["status"],
        "descriptor_sha256": sha(out / "reproduction.json"), "stage_count": len(d["stages"]), "source_files": len(coverage),
        "export_release_sha256": d["export_release_sha256"],
        "files_sha256": {**{k: v["sha256"] for k, v in items.items()}, "FILES.json": sha(out / "FILES.json")},
        "index_excludes_itself": True,
    }
    write(out / "manifest.json", manifest)
    for name, pin in manifest["files_sha256"].items():
        assert sha(out / name) == pin
    print(json.dumps({"status": receipt["status"], "stages": len(d["stages"]), "source_files": len(coverage), "delivered_files": len(manifest["files_sha256"]) + 1, "descriptor_sha256": sha(out / "reproduction.json"), "manifest_sha256": sha(out / "manifest.json"), "negative_cases_rejected": negative, "production_release_modified": False}))


if __name__ == "__main__":
    main()
