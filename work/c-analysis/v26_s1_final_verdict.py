"""Bind independent S1 evidence and publish the exact-archive C4 verdict."""

import argparse
import fcntl
import json
import shutil
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from packaging.requirements import Requirement
from v26_s1_publish_prereview import atomic_text, load, patch, sha


def write_new(path, obj):
    with path.open("x") as stream:
        json.dump(obj, stream, indent=2)
        stream.write("\n")


def email_category(path, scope):
    if scope == "image_configuration":
        return "image_maintainer_metadata"
    if path.startswith(("var/lib/dpkg/", "var/lib/apt/", "var/log/bootstrap.log")):
        return "OS_package_and_signature_metadata"
    if any(word in path.lower() for word in ("license", "copyright", "dist-info", "egg-info", "authors")):
        return "distribution_author_and_license_metadata"
    if path.startswith(("usr/local/lib/python3.13/", "usr/local/share/jupyter/", "usr/local/include/python3.13/")):
        return "Python_vendor_source_documentation_or_fixtures"
    if path.startswith(("usr/share/", "usr/lib/", "usr/libexec/", "usr/local/cuda-", "etc/", "usr/bin/", "usr/sbin/")):
        return "OS_or_CUDA_vendor_source"
    raise AssertionError(("Unclassified email candidate", path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    h = root / "outputs/handoff/v22"
    c = h / "C"
    r = root / "outputs/release/v24-solution1-c21-013"
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
    req = load(h / "B2C.json")["s1_ready"]
    for name, expected in {
        "A2C.json": "e32826f133c677b48ae54e70172bbcd1cfc6f48d6329e41018e980110b781985",
        "D2C.json": "cf1cc77505fb333ee5020a50807865e610c6e98024c3d12cc28260c67ba408bb",
        "PUBLIC.md": "cfef5b66bc8424bfed460239a6638b574bbca19750221661e3e11c9b2d7966f0",
    }.items():
        assert sha(h / name) == expected, ("Fresh request/public intake required", name)
    deadline = datetime.fromisoformat(req["time"]) + timedelta(hours=1)
    assert now <= deadline
    pins = {
        "v26B-corrected-s1-prereview.json": "0ec9eb74771833ba3545fc47f100f7acc9e3d2c61513d8029168f192dcab7aa5",
        "v26B-s1-static-prereview.json": "7fa5b8c31ea57051b2f85f0044d63dab50d1a0b579708ef0f21822bfa6adde80",
        "v26B-s1-cpu3-independent-review.json": "fb9c0444ceba13e8ba350a2b66d1993ec6ab011a08afd69f976fe518596e6fd5",
        "analysis-public/v26B-s1-tar-independent-raw.json": "eae1efc731eb16488352924110f3b8c334f099e2acd1161dd5620b9e9efa4f6e",
        "analysis-public/v26B-s1-tar-candidate-content-review.json": "71a36e5392890518891347f392efa0370d27450524233430f0ddf3a1fb186d02",
        "v26B-s1-C-loaded-image.json": "13ddabb60fe390c275bebcc2f7747a8479e98c72144dfb774bfb5390a7f8de2c",
        "v26B-s1-C-docker-load.log": "d2a88c0ad3d6d5d5a997608f2bc7208e60f227628e7bfffcfe8a7c5ac8e90922",
        "analysis-public/v26B-s1-credential-literal-review.json": "159df9ac2ab033ee6b93137842898214a0aa1d5a17b2f82fcb98d9190f283b32",
        "analysis-public/v26B-s1-tornado-fixture-context.txt": "220e0d9f969cc622f18a14c892f34c9aa0d8e96ed2cffc12b20264820f42e706",
    }
    evidence = {}
    for name, expected in pins.items():
        assert sha(c / name) == expected, name
        evidence[name] = {"path": str((c / name).relative_to(root)), "sha256": expected}
    for name in ("analysis-public/v26B-s1-credential-literal-review-amendment.json", "v26B-s1-static-auditor-receipt.json"):
        evidence[name] = {"path": str((c / name).relative_to(root)), "sha256": sha(c / name)}
    parity = load(c / "v26B-corrected-s1-prereview.json")
    static = load(c / "v26B-s1-static-prereview.json")
    smoke = load(c / "v26B-s1-cpu3-independent-review.json")
    raw = load(c / "analysis-public/v26B-s1-tar-independent-raw.json")
    content = load(c / "analysis-public/v26B-s1-tar-candidate-content-review.json")
    loaded = load(c / "v26B-s1-C-loaded-image.json")[0]
    literal = load(c / "analysis-public/v26B-s1-credential-literal-review.json")
    amended = load(c / "analysis-public/v26B-s1-credential-literal-review-amendment.json")
    release = load(r / "context/release.json")
    qualified = load(r / "qualification-context/release.json")
    assert req["sha256"] == raw["sha256"] == content["archive_sha256"] == "f361d255cace1e2d87a03b041c6eafd4045d06c3e922248e1f7cb79a0400097f"
    assert req["md5"] == raw["md5"] == "d9be8e28d740fe2d6fcf4d453f9353b1"
    archive_stat = (root / req["archive"]).stat()
    assert archive_stat.st_size == req["bytes"] == raw["archive_bytes"] == 15754351656
    assert archive_stat.st_mtime <= datetime.fromisoformat(raw["time"]).timestamp()
    assert loaded["Id"] == req["image_id"] == smoke["image_id"] == static["image_metadata"]["image_id"] == literal["image_id"] == amended["image_id"]
    assert loaded["Os"] == "linux" and loaded["Architecture"] == "amd64"
    assert len(loaded["RootFS"]["Layers"]) == raw["layer_count"] == 28
    assert req["release_sha256"] == sha(r / "context/release.json") == raw["release_sha256"] == smoke["sealed_release_sha256"]
    assert req["source_commit"] == release["source_commit"] == parity["source_commit"] == smoke["source_commit"]
    assert raw["checksums_match"] and raw["gzip_crc"] == "PASS" and raw["archive_unchanged_during_inspection"]
    assert raw["release_file_matches"] and not raw["unrecognized_blobs"]
    assert all(raw["required"].values()) and all(x["pass"] for x in raw["source_checks"].values())
    assert len(raw["source_checks"]) == 1613 and len(raw["weights"]) == 16
    assert all(x["pass"] for x in raw["weights"].values()) and not raw["unlisted_model_weights"]
    assert not raw["missing_application_files"] and raw["extra_application_files"] == ["gate-constraints.txt"]
    assert raw["application_files"] == 1631
    assert content["exact_candidate_versions_read"] == 836 and content["all_expected_candidate_hashes_match"] and content["archive_unchanged"]
    assert len(raw["candidates"]) == 840
    assert sum(x["flags"] == ["possible_model_weights"] for x in raw["candidates"]) == 4
    assert all(not x["flags"] or x["flags"] == ["possible_model_weights"] for x in raw["candidates"])

    fixture_context = (c / "analysis-public/v26B-s1-tornado-fixture-context.txt").read_text()
    assert all(s in fixture_context for s in ("issue a fake token", "simulated google authorization server endpoints", "class GoogleOAuth2Test(AsyncHTTPTestCase)", "fake_google_client_secret"))
    resolutions = {(x["path"], x["line"]): x for x in amended["resolved"]}
    credential_classes = []
    for file in literal["files"]:
        for item in file["matches"]:
            kind = item["kind"]
            if kind == "UNCLASSIFIED":
                fix = resolutions[(file["path"], item["line"])]
                assert fix["file_sha256"] == file["sha256"] and fix["token_sha256"] == item["token_sha256"]
                kind = fix["kind"]
                if kind == "UNCLASSIFIED":
                    assert file["path"].endswith("tornado/test/auth_test.py") and item["line"] in (592, 626)
                    assert item["token_sha256"] == "0ed67e78396236f068c7f03b5dd972fb64d0bdacfe56bd1102c047bcade79887"
                    kind = "vendor_fake_OAuth_server_fixture"
            assert kind != "UNCLASSIFIED"
            credential_classes.append({"path": file["path"], "sha256": file["sha256"], "line": item["line"], "category": kind, "token_sha256": item["token_sha256"]})
    assert len(credential_classes) == 15
    classes = []
    for row in content["candidates"]:
        path, labels = row["path"], set(row["matches"])
        assert row["scope"] in ("system_or_vendor", "image_configuration") and "test_id" not in labels
        reasons = {}
        if "email" in labels:
            reasons["email"] = email_category(path, row["scope"])
        if "host_path" in labels:
            if path == "etc/passwd":
                kind = "base_ubuntu_account_home"
            elif any(s in path for s in ("/cuda/bindings/", "/sboms/", "/build_log.json", "/8778.a3883f9acac5a903d6be.js")):
                kind = "vendor_build_metadata_or_source_reference"
            elif "/networkx/" in path:
                kind = "published_paper_URL_path_fragment"
            else:
                kind = "vendor_example_fixture_or_generic_default"
            reasons["host_path"] = kind
        if "credential_assignment" in labels:
            assert any(x["path"] == path and x["sha256"] == row["sha256"] for x in credential_classes)
            reasons["credential_assignment"] = "resolved_by_exact_literal_and_source_context_review"
        assert set(reasons) == labels
        classes.append({"layer": row["layer"], "path": path, "sha256": row["content_sha256"], "counts": row["text_match_counts"], "classification": reasons})
    constraint = content["extra_constraints_versions"][0]
    assert len(content["extra_constraints_versions"]) == 1
    assert constraint["sha256"] == sha(root / "work/v21/runtime-cuda13/gate-constraints.txt") == "9b40eda98594eb23360272e38a6e5b229589a0fac6e348630c5dad12e476babf"
    parsed = [Requirement(line) for line in constraint["text"].splitlines()]
    assert len(parsed) == 933 and all(not x.url and all(s.operator == "==" for s in x.specifier) for x in parsed)
    assert not constraint["matches"]
    constraints = {"path": constraint["path"], "bytes": constraint["bytes"], "sha256": constraint["sha256"], "requirements": 933, "direct_URLs": 0, "regex_matches": 0, "classification": "Inherited runtime dependency version constraints; not inference configuration or sample data", "matching_retained_runtime_file": "work/v21/runtime-cuda13/gate-constraints.txt", "runtime_recipe": "work/v21/runtime-cuda13/Dockerfile", "runtime_recipe_sha256": sha(root / "work/v21/runtime-cuda13/Dockerfile")}
    classification = {"time": now.isoformat(), "reviewer": "C", "status": "ALL_CANDIDATES_RESOLVED", "archive_sha256": req["sha256"], "raw_report_sha256": pins["analysis-public/v26B-s1-tar-independent-raw.json"], "content_report_sha256": pins["analysis-public/v26B-s1-tar-candidate-content-review.json"], "candidate_versions": 840, "known_model_weight_files": 4, "exact_text_candidate_versions_read": 836, "email_only_candidates": sum(set(x["matches"]) == {"email"} for x in content["candidates"]), "host_path_candidate_files": 68, "credential_candidate_files": 9, "credential_matches": credential_classes, "classification_counts": dict(Counter(v for x in classes for v in x["classification"].values())), "classified_text_candidates": classes, "extra_application_file": constraints, "unresolved_candidates": 0, "interpretation": "Vendor example/build paths and ordinary package author identities are retained and explicitly accounted for; they are not submitter host paths or evaluation data. Literal regex hits are audit signals, not automatic failures. Detailed source contexts remain quarantined."}
    classification_path = c / "v26B-s1-tar-candidate-classification.json"
    assert not classification_path.exists()

    assert parity["p50"] == {"samples": 634, "identical_to_reference": 634}
    assert parity["p30"]["identical_to_p50"] == 595 and parity["p30"]["strict_deadline_prefixes"] == 39 and parity["p30"]["unexpected"] == 0
    assert parity["notebook"]["predictions_identical"] == 317 and parity["real_ToolEnv_samples"] == 1585
    assert parity["all_observations_and_final_state_hashes_match"] and all(x["exit_code"] == 0 for x in parity["kit_validation"].values())
    assert smoke["real_ToolEnv_reexecuted_samples"] == 3 and smoke["actual_calls_reexecuted"] == 9
    assert smoke["all_observations_and_final_hashes_match"] and smoke["execution_errors"] == smoke["timeouts"] == smoke["kit_exit_code"] == 0
    assert smoke["network_proof"]["network"] == "none" and smoke["network_proof"]["input_mount_readonly"]
    assert smoke["vm_restoration"]["status"] == "RESTORED" and smoke["vm_restoration"]["current_settings_match_original"]
    assert sha(r / "cpu3-receipt.json") == smoke["smoke_receipt_sha256"]
    assert sha(r / "cpu3-vm-memory-adjustment.json") == smoke["vm_restoration"]["receipt_sha256"]
    assert release["controller"] == qualified["controller"] and release["models"] == qualified["models"]
    assert all(not release["controller"].get(k, False) for k in ("recover_empty_search", "date_table", "untranslated_fallback"))
    assert release["watchdog_seconds"] == 30 and release["internal_seconds"] == 27 and release["context_limit"] == 16384
    llm, asr = (static["models"][name]["conservative_elements"] for name in ("llm", "asr"))
    assert llm == 4411424256 and asr == 1543304960 and llm < 5_000_000_000 and llm + asr < 6_000_000_000
    env = dict(item.split("=", 1) for item in loaded["Config"]["Env"])
    assert env["HF_HUB_OFFLINE"] == env["TRANSFORMERS_OFFLINE"] == "1" and env["LIFEMATE_DATA_ROOT"] == "/data"
    runtime = load(r / "final-runtime-validation.json")
    assert runtime["status"] == "PASS" and runtime["image_id"] == req["image_id"] and not runtime["gpu_execution_measured"]
    source_receipt = load(r / "source-correction.json")
    source_tests = root / ".worktrees/ship/work/v24b/s1-deadline-fix-full-unittest.log"
    source_ruff = root / ".worktrees/ship/work/v24b/s1-deadline-fix-ruff.log"
    assert sha(source_tests) == source_receipt["full_suite_log_sha256"] and "Ran 2132 tests" in source_tests.read_text() and "OK (skipped=48)" in source_tests.read_text()
    assert sha(source_ruff) == source_receipt["ruff_log_sha256"] and source_ruff.read_text().strip() == "All checks passed!"
    collector = load(r / "collector-lineage-repair/repair.json")
    assert sha(r / "collector-lineage-repair/full-suite.log") == collector["full_suite"]["log_sha256"]
    assert sha(r / "collector-lineage-repair/ruff-source.log") == collector["ruff_source"]["log_sha256"]
    assert collector["full_suite"]["status"] == collector["ruff_source"]["status"] == "PASS"
    for name in ("parity.json", "final-runtime-validation.json", "final-runtime-validation.log", "cpu3-receipt.json", "cpu3-vm-memory-adjustment.json", "source-correction.json", "collector-lineage-repair/repair.json", "collector-lineage-repair/full-suite.log", "collector-lineage-repair/ruff-source.log", "CHECKSUMS.txt", "SUBMIT.md"):
        evidence[name] = {"path": str((r / name).relative_to(root)), "sha256": sha(r / name)}
    assert sha(r / "parity.json") == req["parity_sha256"] and sha(r / "SUBMIT.md") == req["submit_sha256"]
    assert sha(r / "final-runtime-validation.log") == runtime["log_sha256"]
    assert not any((h / f"v26C-{step}.done").exists() for step in ("C2", "C3", "C4"))
    write_new(classification_path, classification)
    report = {
        "time": now.isoformat(), "reviewer": "C", "stage": "C4-S1", "status": "GO", "tar_go": True,
        "request_time": req["time"], "deadline": deadline.isoformat(), "within_deadline": True,
        "scope": "Exact corrected S1 archive only. This does not complete continuous C4 or approve Monday final flags or a changed image.",
        "archive": {k: req[k] for k in ("archive", "bytes", "gib", "md5", "sha256", "image_id", "image_tag", "source_commit", "release_sha256")},
        "gates": {
            "tar_integrity": {"status": "PASS", "independent_full_MD5_and_SHA256": True, "gzip_CRC": "PASS", "all_layers_scanned": 28, "including_deleted_layers": True, "archive_mtime_precedes_initial_audit": True},
            "docker_load": {"status": "PASS", "C_load_exit_code": 0, "image_id": loaded["Id"], "platform": "linux/amd64", "configuration_digest": raw["image_configuration_digest"], "digest_note": "The OCI image index ID and configuration digest identify different objects; both are recorded, not equated."},
            "image_payload": {"status": "PASS", "source_files_verified": 1613, "model_files_fully_hashed": 16, "all_application_regular_files_accounted": 1631, "unlisted_weights": 0, "missing_files": 0, "embedded_release_matches": True, "entrypoints": raw["required"], "extra_inherited_constraints": constraints},
            "network_none_CPU3": {"status": "PASS", "samples": 3, "actual_calls_independently_reexecuted": 9, "kit_exit_code": 0, "errors": 0, "timeouts": 0, "data_mount_readonly": True, "watchdog_seconds": 7200, "VM_restored": True},
            "parity": {"status": "PASS", "P50_samples": 634, "P50_identical": 634, "P50_content_differences": 0, "content_difference_threshold": 3, "P30_identical": 595, "P30_measured_strict_deadline_prefixes": 39, "P30_unexplained_differences": 0, "P30_max_seconds": parity["p30"]["max_elapsed_seconds"], "notebook_predictions_identical": 317, "notebook_code_cells_executed_unchanged": 4, "independent_ToolEnv_samples": 1585, "independent_calls": 3347, "scope": "Previously acknowledged P50 content threshold; P30 deadline prefixes separately verified. Notebook time measured per execution."},
            "S1_configuration": {"status": "PASS", "qualified_controller_identical": True, "qualified_model_pins_identical": True, "watchdog_seconds": 30, "internal_seconds": 27, "context_limit": 16384, "v26_flags_integrated": False, "Monday_final_flags_selected": False, "scope": "Frozen S1 settings remain unchanged, as requested by lane B. Monday final_flags matching remains a future S2/final review."},
            "parameters": {"status": "PASS", "llm_conservative_elements": llm, "asr_conservative_elements": asr, "total_conservative_elements": llm + asr, "LLM_below_5B": True, "total_below_6B": True, "stored_dtype": "F16", "includes_buffers_and_tied_duplicates": True},
            "image_content_audit": {"status": "PASS", "test_or_audio_file_flags": 0, "evaluation_id_text_flags": 0, "application_host_path_or_credential_matches": 0, "known_weight_candidates": 4, "resolved_text_candidates": 836, "unresolved_candidates": 0, "vendor_host_path_files_present": 68, "credential_regex_files_resolved": 9, "email_only_vendor_metadata_candidates": 759, "classification": {"path": str(classification_path.relative_to(root)), "sha256": sha(classification_path)}, "scope": classification["interpretation"]},
            "offline_runtime": {"status": "PASS", "environment": {k: env[k] for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "LIFEMATE_DATA_ROOT", "CUDA_VISIBLE_DEVICES")}, "observed_versions": runtime["observed"], "RTX5090_execution_measured": False},
            "prepackaging_checks": {"status": "PASS", "corrected_source_tests": 2132, "corrected_source_skips": 48, "corrected_source_test_log_sha256": sha(source_tests), "corrected_source_Ruff_sha256": sha(source_ruff), "later_collector_tests": 2148, "later_collector_skips": 48, "Ruff_scope": "src scripts tests", "scope_note": "The retained broader collector ruff.log has 446 errors; the required source-scope ruff-source.log passes. No claim that historical work scripts are all lint-clean."},
        },
        "limitations": ["CPU smoke uses a 7200-second diagnostic watchdog and does not establish GPU 30-second latency.", "No RTX5090 execution measurement or separately scored P30 accuracy result is claimed.", "Generic vendor documentation/build paths and package author metadata remain in vendor layers; no submitter host path or test payload was identified within the described scan.", "C2 frozen-controller review, continuous public counters, S2-pre and final Docker reviews remain open."],
        "blockers": [], "evidence": evidence, "C_actions": {"model_loads": 0, "GPU_jobs": 0, "training": 0, "archive_files_extracted": 0, "independent_docker_load": True, "transient_container_reads": "Python standard-library file inspection only; network none/read-only; no model imports", "upload_or_submission": False},
        "audit_script_sha256": sha(Path(__file__)),
    }
    out = c / "v26B-s1-tar-final-review.json"
    write_new(out, report)
    ack = {"time": now.isoformat(), "status": "GO", "reviewer": "C", "stage": "S1", "tar_go": True, "request_time": req["time"], "deadline": deadline.isoformat(), "within_deadline": True, "report": str(out.relative_to(root)), "report_sha256": sha(out), **report["archive"], "blockers": [], "scope": report["scope"], "P50_identical": 634, "P30_verified_deadline_prefixes": 39, "notebook_identical": 317, "CPU3_and_VM_restoration": "PASS", "RTX5090_timing_measured": False, "final_flags_selected": False, "user_upload_only": True}
    patch(h / "C2B.json", {"tar_verdict": ack, "v26_s1_tar_review_status": {**ack, "remaining": [], "running_tool_session": None}, "updated_at": now.isoformat()})
    patch(h / "C2A.json", {"v26_S1_tar_verdict": ack, "updated_at": now.isoformat()})
    heartbeat_path = c / "v26-heartbeat-latest.json"
    with heartbeat_path.with_name(heartbeat_path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        heart = load(heartbeat_path)
        heart.update({"time": now.isoformat(), "status": "S1_EXACT_TAR_GO_PUBLISHED", "inputs_sha256": {name: sha(h / name) for name in ("A2C.json", "D2C.json", "B2C.json", "PUBLIC.md")}, "running_C_work": None, "pending_requests": [], "free_gib": shutil.disk_usage(root).free / 2**30, "report": str(out.relative_to(root)), "report_sha256": sha(out)})
        heart["S1"].update({"status": "EXACT_TAR_GO", "tar_go": True, "C_archive_bytes_verified": True, "C_docker_load_verified": True, "tar_verdict": ack})
        heart["completed_review_publications"].append({"time": now.isoformat(), "status": "GO", "report": str(out.relative_to(root)), "report_sha256": sha(out), "responses": ["C2B.tar_verdict", "C2A.v26_S1_tar_verdict"], "deadline": deadline.isoformat(), "deadline_met": True})
        atomic_text(heartbeat_path, json.dumps(heart, indent=2) + "\n")
    lines = ["v26-C active, replaces v24-C", f"Updated {now.isoformat()};c-asr df148c81d286;S1 exact tar GO published before08:12:13.", "C0 DONE before05:00;26 public files measured;3 historical paths UNMEASURED;current PUBLIC covered.", "C1 exact G1a-G1e/G1f GO unchanged;provenance amendment retained;changed arms require fresh GO.", "C2 required-text33feae61 GO;receipt-selector e50bbf5d GO;old453ae9f1 evidence valid;freeze review Sun21:30.", "C3 all-cap1 delivery NO-GO:A152 delta-1.0034556087187667;T4 slow63 vs38;timeouts0;user informed.", "C3 recovery03 delivery GO;F5 A152 score gates PASS;all-cap1 has1 timeout;F5 public still pending.", "C3 counters/answers current;proxy A/D only;continuous until Mon14:00;no slot or flag change.", "C4 S1 GO:tar f361d255cace;image1e27c92631ee;1613 sources/16 model files;P50 634;P30 595+39;notebook317.", "C4 CPU3/VM/load/integrity PASS;all840 candidates and inherited constraints resolved;report C/v26B-s1-tar-final-review.json.", "C4 S2-pre Mon07:00;final Mon20:45;C2/C3/C4 DONE absent;no model/GPU work,upload or submission.", "Exactly one current-chat15-minute schedule;next:new A/D/B requests/public files,then Sun21:30 frozen-controller review."]
    now_path = h / "C-NOW.md"
    with now_path.with_name(now_path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert len(lines) <= 12
        atomic_text(now_path, "\n".join(lines) + "\n")
    assert load(h / "C2B.json")["tar_verdict"]["report_sha256"] == sha(out)
    assert load(h / "C2A.json")["v26_S1_tar_verdict"]["report_sha256"] == sha(out)
    print(json.dumps({"time": now.isoformat(), "status": "GO", "report": str(out.relative_to(root)), "sha256": sha(out), "classification_sha256": sha(classification_path), "within_deadline": True, "C_NOW_lines": len(lines)}))


if __name__ == "__main__":
    main()
