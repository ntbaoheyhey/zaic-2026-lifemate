"""Audit sealed header counts and read-only image metadata without model loading."""

import argparse
import hashlib
import json
import math
import re
import struct
import subprocess
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from zoneinfo import ZoneInfo

from v26_s1_publish_prereview import load, patch, sha


def headers(directory, declared):
    seen, count, dtypes, files = set(), 0, Counter(), []
    for path in sorted(directory.glob("*.safetensors")):
        with path.open("rb") as stream:
            first = stream.read(8)
            length = struct.unpack("<Q", first)[0]
            assert 0 < length < 32 * 1024 * 1024
            raw = stream.read(length)
        record, spans = json.loads(raw), []
        size = path.stat().st_size
        for name, tensor in record.items():
            if name == "__metadata__":
                continue
            assert name not in seen
            seen.add(name)
            assert tensor["dtype"] == "F16"
            shape = tensor["shape"]
            assert all(type(x) is int and x >= 0 for x in shape)
            start, end = tensor["data_offsets"]
            assert 0 <= start <= end <= size - 8 - length
            assert end - start == 2 * math.prod(shape)
            spans.append((start, end))
            count += math.prod(shape)
            dtypes[tensor["dtype"]] += 1
        spans.sort()
        assert spans[0][0] == 0 and spans[-1][1] == size - 8 - length
        assert all(a[1] == b[0] for a, b in pairwise(spans))
        assert size == declared["files_bytes"][path.name]
        files.append({"name": path.name, "header_sha256": hashlib.sha256(first + raw).hexdigest(), "bytes": size, "tensors": len(spans)})
    assert files and count == declared["parameters_conservative"]
    return {"conservative_elements": count, "dtype_counts": dict(dtypes), "tensors": len(seen), "files": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    handoff = repo / "outputs/handoff/v22"
    release = repo / "outputs/release/v24-solution1-c21-013"
    context = release / "context"
    manifest = load(context / "release.json")
    assert sha(context / "release.json") == "cccec67603e45e56661a3d8818f60d7d8204e1eef847c7691e5725cd65fe313b"
    models = {name: headers(context / "package/models" / name, manifest["models"][name]) for name in ("llm", "asr")}
    total = sum(value["conservative_elements"] for value in models.values())
    assert models["llm"]["conservative_elements"] < 5_000_000_000 and total < 6_000_000_000
    expected = set(manifest["source_sha256"]) | {"release.json"}
    for name, model in manifest["models"].items():
        expected.update("package/models/" + name + "/" + file for file in model["files_sha256"])
    actual = {str(path.relative_to(context)) for path in context.rglob("*") if path.is_file()}
    assert actual == expected and not any(path.is_symlink() for path in context.rglob("*"))
    host_paths, data_files, public_ids, notebook_outputs = [], [], [], []
    scanned = 0
    for name in sorted(actual):
        path = context / name
        if name.startswith("package/models/") and (path.suffix == ".safetensors" or path.name == "tokenizer.json"):
            continue
        raw = path.read_bytes()
        scanned += 1
        if path.suffix.lower() in {".jsonl", ".wav", ".flac", ".mp3", ".m4a", ".ogg", ".parquet", ".csv"}:
            data_files.append(name)
        if re.search(rb"/(?:Users|Volumes|home)/[^/\s\"']+/", raw) or re.search(rb"[A-Za-z]:\\\\Users\\\\", raw):
            host_paths.append(name)
        if re.search(rb"public_[0-9]{4}", raw):
            public_ids.append(name)
        if path.suffix == ".ipynb" and any(cell.get("outputs") for cell in json.loads(raw).get("cells", [])):
            notebook_outputs.append(name)
    assert not (host_paths or data_files or public_ids or notebook_outputs)
    image_id = "sha256:1e27c92631eecb347e286231973064621c15fab9a630959b3516bc541ab2c95e"
    raw_image = subprocess.check_output(["docker", "image", "inspect", image_id])
    image = json.loads(raw_image)[0]
    assert image["Id"] == image_id and image["Architecture"] == "amd64" and image["Os"] == "linux"
    env = dict(value.split("=", 1) for value in image["Config"]["Env"])
    required = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "LIFEMATE_DATA_ROOT": "/data"}
    assert all(env.get(key) == value for key, value in required.items())
    assert image["Config"]["WorkingDir"] == "/code" and image["Config"]["Cmd"] == ["bash", "/code/predict.sh"]
    assert not image["Config"].get("Entrypoint")
    container = json.loads(subprocess.check_output(["docker", "inspect", "lifemate-v24-solution1-c21-013-cpu3"]))[0]
    assert container["Image"] == image_id and container["HostConfig"]["NetworkMode"] == "none"
    mount = next(value for value in container["Mounts"] if value["Destination"] == "/data")
    assert mount["Type"] == "bind" and mount["RW"] is False
    run = load(release / "cpu3-run.json")
    assert run["image_id"] == image_id and run["status"] == "running"
    partial = [json.loads(line) for line in (release / "cpu3/submission.traces.jsonl").read_text().splitlines() if line.strip()]
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    report = {
        "time": now, "reviewer": "C", "status": "PASS_STATIC_PREREVIEW_FINAL_TAR_PENDING",
        "source_commit": manifest["source_commit"], "sealed_manifest_sha256": sha(context / "release.json"),
        "models": models, "conservative_total_elements": total, "LLM_below5B_total_below6B": True,
        "parameter_scope": "Every stored F16 tensor element counted, including buffers and tied duplicates; contiguous payload spans and manifest file sizes verified. Headers only, without model loading or full weight-byte hashing.",
        "context_inventory": {"files": len(actual), "expected_files": len(expected), "unpinned": [], "missing": [], "symlinks": [], "text_files_scanned": scanned, "host_path_files": host_paths, "data_extension_files": data_files, "public_id_files": public_ids, "notebooks_with_outputs": notebook_outputs, "scope": "Pinned sealed host context and model configuration. Weight payloads and tokenizer vocabularies excluded from operational-text scan. Full image layers and final tar still require inspection."},
        "image_metadata": {"image_id": image_id, "inspect_sha256": hashlib.sha256(raw_image).hexdigest(), "platform": "linux/amd64", "offline_environment": required, "workdir": "/code", "command": image["Config"]["Cmd"], "entrypoint_empty": True},
        "smoke_readonly_observation": {"image_id_matches": True, "container_status": container["State"]["Status"], "network": "none", "data_bind_readonly": True, "completed_trace_rows_observed": len(partial), "partial_execution_errors": sum(bool(row.get("execution_error")) for row in partial), "partial_timeouts": sum(bool(row.get("timed_out")) for row in partial), "terminal_success_not_established": True, "watchdog_seconds": 7200, "scope": "B owns the running third CPU attempt; no start, stop, exec or container mutation performed."},
        "production_limits": {"hard_seconds": manifest["watchdog_seconds"], "internal_seconds": manifest["internal_seconds"], "context_limit": manifest["context_limit"]},
        "prior_qualification_prereview": {"path": "outputs/handoff/v22/C/v26B-corrected-s1-prereview.json", "sha256": sha(handoff / "C/v26B-corrected-s1-prereview.json")},
        "script_sha256": sha(Path(__file__)), "tar_go": False,
        "remaining": ["Completed exact-image network-none three-sample smoke and validator", "Post-smoke VM restoration", "Tar integrity, exact docker-load image identity and image payload audit"],
    }
    out = handoff / "C/v26B-s1-static-prereview.json"
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    inspect_path = handoff / "C/v26B-s1-image-inspect.json"
    with inspect_path.open("xb") as stream:
        stream.write(raw_image)
    assert sha(inspect_path) == report["image_metadata"]["inspect_sha256"]
    ack = {"time": now, "status": report["status"], "report": str(out.relative_to(repo)), "report_sha256": sha(out), "image_id": image_id, "llm_conservative_elements": models["llm"]["conservative_elements"], "total_conservative_elements": total, "sealed_context_files_accounted": len(actual), "offline_image_environment_verified": True, "running_smoke_network_none_and_readonly_data_verified": True, "tar_go": False, "remaining": report["remaining"], "scope": report["parameter_scope"] + " " + report["context_inventory"]["scope"]}
    patch(handoff / "C2B.json", {"v26_s1_static_prereview": ack, "updated_at": now})
    patch(handoff / "C2A.json", {"v26_S1_static_prereview": ack, "updated_at": now})
    print(json.dumps(ack))


if __name__ == "__main__":
    main()
