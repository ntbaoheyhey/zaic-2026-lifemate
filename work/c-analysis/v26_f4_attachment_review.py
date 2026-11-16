"""Independently verify B's source-only F4 attachment and legacy aliases."""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_text())


def inventory(directory):
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise ValueError("A source attachment must contain regular files")
        if path.is_file():
            files[str(path.relative_to(directory))] = sha(path)
    return files


def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    h = root / "outputs/handoff/v22"
    request = load(h / "B2C.json")["v26_f4_dossier_intake"]
    intake_path = root / request["receipt"]
    assert sha(intake_path) == request["receipt_sha256"] == "64d99992cc2f296348e2df8020a760185635f8723845c3df5918a2a1367a0806"
    intake = load(intake_path)
    context = root / intake["context"]
    training = context / "training_code"
    dossier = h / "C/reproduction-dossier-f4-c6188-v26"
    manifest = load(dossier / "manifest.json")
    assert sha(dossier / "manifest.json") == "54b6fd6bff8e9eff68a0aeeaa05e3f4446043ca2e4484a76ccc357ccadf96ecb"
    assert sha(context / "release.json") == intake["context_release_sha256"] == "ef2d6046e63e013e56d51b144cdba06bd6b2c07135e20369b001b74db681f91a"
    original = inventory(dossier)
    assert len(original) == 1258
    assert set(original) == set(manifest["files_sha256"]) | {"manifest.json"}
    assert all(original[n] == p for n, p in manifest["files_sha256"].items())
    attached = inventory(training)
    assert len(attached) == 1262
    assert all(attached.get(n) == p for n, p in original.items())
    aliases = intake["legacy_receipt_aliases"]
    assert len(aliases) == 4 and set(attached) - set(original) == set(aliases)
    for name, item in aliases.items():
        assert attached[name] == attached[item["source"]] == original[item["source"]] == item["sha256"]
        assert name == "receipts/" + Path(item["source"]).name
    release = load(context / "release.json")
    export_path = root / "outputs/release/v26-s2-pre/weights-export-context/release.json"
    assert sha(export_path) == intake["export_release_sha256"] == "acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0"
    export = load(export_path)
    assert release["models"] == export["models"]
    assert release["status"] == "provenance-preparation"
    assert release["source_commit"] == "2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba"
    scope = release["preparation_scope"]
    assert scope["inherited_export_sha256"] == sha(export_path)
    assert all(scope[k] is False for k in ["model_files_materialized", "D_frozen_controller_integrated", "GPU_parity_measured", "image_built", "final_source"])
    base_pins = {k: v for k, v in release["source_sha256"].items() if not k.startswith("training_code/")}
    assert base_pins == export["source_sha256"] and len(base_pins) == 474
    physical = inventory(context)
    assert len(release["source_sha256"]) == 1736
    assert set(physical) == set(release["source_sha256"]) | {"release.json"}
    assert all(physical[n] == p for n, p in release["source_sha256"].items())
    assert not any(Path(n).suffix in {".safetensors", ".pt", ".wav", ".mp3", ".jsonl", ".zlib"} for n in physical)
    host_paths = []
    for name in physical:
        if re.search(rb"/(?:Users|home)/[A-Za-z0-9_.-]+/", (context / name).read_bytes()):
            host_paths.append(name)
    assert not host_paths
    sys.path[:0] = [str(root / ".worktrees/ship/scripts"), str(root / ".worktrees/ship/src")]
    from v22_release_reproduction import verify
    descriptor = verify(context, release)
    assert sha(training / "reproduction.json") == intake["descriptor_sha256"] == "00d1ffb8059d1559bcdd2309765173ee335c95734fb4c22ae118ad40441e3449"
    assert len(descriptor["stages"]) == 12
    assert sum(len(s["source_files_sha256"]) for s in descriptor["stages"]) == 1203
    refs = set()
    owners = {}
    for path in training.rglob("*"):
        if not path.is_file() or path.relative_to(training).parts[0] == "stages":
            continue
        if path.suffix not in {".json", ".md"}:
            continue
        values = strings(load(path)) if path.suffix == ".json" else [path.read_text()]
        for value in values:
            for ref in re.findall(r"(?<![A-Za-z0-9_/])(?:receipts|stages)/[A-Za-z0-9_./-]+", value):
                ref = ref.rstrip(".")
                refs.add(ref)
                owners.setdefault(ref, []).append(str(path.relative_to(training)))
    missing_attached = sorted(r for r in refs if not (training / r).exists())
    missing_original = sorted(r for r in refs if not (dossier / r).exists())
    assert not missing_attached
    assert set(missing_original) == set(aliases)
    assert refs == set(intake["dossier_relative_references"])
    protected = {
        "C/reproduction-dossier/manifest.json": "b04dd0c7bbb11e7edeb75e500aa38c766c4052e59d087a95f080090248fe0324",
        "C/reproduction-dossier/reproduction.json": "11149b1c991b76387e719427c8f1eeb71ff43ca0dda996b1f8fce95659b37e0a",
        "C/v26B-s1-tar-final-review.json": "33c941182eb56dfd61f36f73a2dc85c749a15bdf6bb9c3eb720cf3ce91dddfb8",
    }
    for name, pin in protected.items():
        assert sha(h / name) == pin
    sealed = root / "outputs/release/v24-solution1-c21-013/release.json"
    assert sha(sealed) == "cccec67603e45e56661a3d8818f60d7d8204e1eef847c7691e5725cd65fe313b"
    final_scan = load(h / "C/analysis-public/v26-f4-dossier-final-scan-r2.json")
    reviewed_hashes = {r["sha256"] for r in final_scan["files"]}
    assert set(release["source_sha256"].values()).issubset(reviewed_hashes)
    report = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "status": "GO_EXACT_SOURCE_PREPARATION_ATTACHMENT_ONLY",
        "request_time": request["time"], "B_intake_receipt": str(intake_path.relative_to(root)),
        "B_intake_receipt_sha256": sha(intake_path), "context": str(context.relative_to(root)),
        "context_release_sha256": sha(context / "release.json"),
        "descriptor_sha256": sha(training / "reproduction.json"),
        "C_manifest_sha256": sha(dossier / "manifest.json"),
        "original_dossier_files_unchanged": len(original), "attached_training_files": len(attached),
        "stage_source_files": 1203, "all_source_files_rehashed": len(release["source_sha256"]),
        "base_source_files_unchanged": len(base_pins), "legacy_receipt_aliases": aliases,
        "dossier_relative_references_checked": len(refs), "missing_attached_references": missing_attached,
        "original_dossier_missing_nested_references": missing_original,
        "nested_reference_owners": {k: owners[k] for k in missing_original},
        "source_origin_reuse": "All 1736 source/support file hashes occur in the exact previously scanned C dossier; four additional copies introduce no new content.",
        "strict_scan_verdict": "fail", "strict_findings": 102, "new_or_unreviewed_findings": 0,
        "validation_scope_correction": "C's earlier delivered_relative_references PASS tested references in reproduction.json only. It missed four nested receipts/inherited/asr-chain.json references left at pre-relocation paths. This addendum supersedes any broader claim that the original 1258-file dossier alone resolved all supporting-document references. B's four byte-identical pinned copies correct that delivery gap without altering an original dossier byte.",
        "future_attachment_requirement": "Reattach all original 1258 dossier files plus these exact four receipt copies to the new matching context after D's actual freeze. Verify and pin all 1262 training_code files, every model map and all 35 references. Preserve the original published dossier and this correction.",
        "model_maps_match_export": True, "model_files_present": False, "model_loaded": False,
        "absolute_host_paths": host_paths, "S1_protected_pins_unchanged": True,
        "export_context_unchanged": True, "D_frozen_controller_integrated": False,
        "GPU_parity_measured": False, "S2_image_or_tar_GO": False, "B20_done": False,
        "scope": "Independent source-only preparation attachment and four receipt copies. No final-source, controller, runtime, image or tar approval.",
    }
    assert sha(context / "release.json") == intake["context_release_sha256"]
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: report[k] for k in ["status", "all_source_files_rehashed", "attached_training_files", "dossier_relative_references_checked", "missing_attached_references", "S2_image_or_tar_GO"]}))


if __name__ == "__main__":
    main()
