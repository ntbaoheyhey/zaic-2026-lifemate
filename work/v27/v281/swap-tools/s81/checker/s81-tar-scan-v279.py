"""Stream the exact s81 Docker archive and bind all application/model payload bytes."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path[:0] = ["/Users/bao/.codex/worktrees/c-asr/zaic/work/c-rehearsal", "/Users/bao/.codex/worktrees/c-asr/zaic/work/c-analysis"]
from tar_inspect import inspect_archive, resolved_entry, unlisted_weights, weight_checks
from v26_s1_publish_prereview import load, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    repo = args.repo.resolve()
    needed = [repo / "outputs/release/v28-s81/final-build-v279/archive-receipt.json",
              repo / "outputs/handoff/v22/C/v27C-s81-seal-v279.json"]
    missing = [str(p.relative_to(repo)) for p in needed if not p.exists()]
    if missing:
        print(json.dumps({"status": "AWAIT_EXACT_SEALED_s81_ARCHIVE", "missing": missing, "mutated": False, "archive_approved": False}))
        raise SystemExit(2 if args.execute else 0)
    sealed = load(needed[1])
    assert sealed["verdict"] == "GO"
    assert sha(repo / "outputs/release/v28-s81/context-v279/release.json") == sealed["release_sha256"]
    assert load(repo / "outputs/release/v28-s81/context-v279/release.json")["status"] == "sealed"
    if not args.execute:
        print(json.dumps({"status": "READY_FOR_STREAMING_ARCHIVE_SCAN", "mutated": False, "archive_approved": False}))
        return
    handoff = repo / "outputs/handoff/v22"
    request = {**load(repo / "outputs/release/v28-s81/final-build-v279/archive-receipt.json"), "release_sha256": sha(repo / "outputs/release/v28-s81/context-v279/release.json")}
    archive = repo / request["archive"]
    release = repo / "outputs/release/v28-s81/context-v279/release.json"
    out = handoff / "C/v27C-s81-tar-independent-raw.json"
    assert not out.exists()
    assert archive.stat().st_size == request["bytes"]
    assert sha(release) == request["release_sha256"]
    before = archive.stat()
    md5, digest = hashlib.md5(usedforsecurity=False), hashlib.sha256()
    with archive.open("rb") as stream:
        while block := stream.read(8 * 1024 * 1024):
            md5.update(block)
            digest.update(block)
    assert md5.hexdigest() == request["md5"] and digest.hexdigest() == request["sha256"]
    print(json.dumps({"stage": "full_archive_checksums", "status": "PASS", "bytes": before.st_size}), flush=True)
    with gzip.open(archive, "rb") as stream:
        report = inspect_archive(stream)
        while stream.read(1024 * 1024):
            pass
    after = archive.stat()
    assert (before.st_size, before.st_mtime_ns, before.st_ino) == (after.st_size, after.st_mtime_ns, after.st_ino)
    manifest = load(release)
    final = report["final_files"]
    weights = weight_checks(manifest, final)
    sources = {}
    for name, expected in manifest["source_sha256"].items():
        actual = resolved_entry(final, "code/" + name)
        sources[name] = {"pass": actual.get("type") == "file" and actual.get("sha256") == expected, "expected_sha256": expected, "actual_sha256": actual.get("sha256"), "resolved_path": actual.get("resolved_path")}
    release_entry = resolved_entry(final, "code/release.json")
    code_root = resolved_entry(final, "code")["resolved_path"]
    application_files = {name[len(code_root) + 1:] for name, entry in final.items() if name.startswith(code_root + "/") and entry["type"] == "file"}
    expected = set(manifest["source_sha256"]) | {"release.json"}
    for component, model in manifest["models"].items():
        expected.update("package/models/" + component + "/" + name for name in model["files_sha256"])
    report["image_configuration_digest"] = report.pop("image_id")
    report.update(
        time=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(), request_time=request["time"],
        archive=str(archive.relative_to(repo)), archive_bytes=before.st_size,
        md5=md5.hexdigest(), sha256=digest.hexdigest(), checksums_match=True,
        gzip_crc="PASS", archive_unchanged_during_inspection=True,
        expected_live_image_id=request["image_id"], release_sha256=sha(release),
        release_file_matches=release_entry.get("sha256") == sha(release),
        weights=weights, source_checks=sources,
        application_files=len(application_files), extra_application_files=sorted(application_files - expected),
        missing_application_files=sorted(expected - application_files),
        unlisted_model_weights=unlisted_weights(report["candidates"], weights),
        scan_library_sha256=sha(Path("/Users/bao/.codex/worktrees/c-asr/zaic/work/c-rehearsal/tar_inspect.py")),
        audit_script_sha256=sha(Path(__file__)),
        files_extracted=0, model_loaded=False, verdict="PENDING_C4_MANUAL_AND_LOADED_IMAGE_REVIEW",
        identity_note="The archive image_configuration_digest is a config digest, not an OCI image-index ID. Bind the exact imported image separately using docker load and image inspection.",
    )
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"report": str(out.relative_to(repo)), "sha256": sha(out), "layers": report["layer_count"], "sources_verified": sum(v["pass"] for v in sources.values()), "sources_expected": len(sources), "models_verified": sum(v["pass"] for v in weights.values()), "models_expected": len(weights), "extra_application_files": report["extra_application_files"], "unlisted_weights": report["unlisted_model_weights"], "candidate_count": len(report["candidates"])}), flush=True)


if __name__ == "__main__":
    main()
