"""Package a specifically authorized pipeline without claiming a passed gate."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from artifact_copy import copy_artifact
from cuda_latency import digest
from seal_cuda_package import safe_file
from submission_entrypoint import verify_package

RUNTIME_TAG = "lifemate-runtime:v7-c-py313-02"
RUNTIME_ID = "sha256:85fcd34ab84e0f3870e840514ce6327403f2ebd15d44eb8088beafefcea15171"


def prepare(request_path, measured_package, measured_run, output):
    request = json.loads(Path(request_path).read_text())
    measured_package, output = Path(measured_package), Path(output)
    template = Path(request["source_snapshot"])
    original = verify_package(template)
    package = json.loads(measured_package.read_text())
    run = json.loads(Path(measured_run).read_text())
    if (
        request["id"] not in {"pipeline-01", "pipeline-02"}
        or request["gate_passed"] is not False
        or request["config"] != package["best_id"]
        or digest(measured_package) != request["package_sha256"]
        or package["files_sha256"] != request["source_sha256"]
        or package.get("requires_model_download")
        or package.get("template_sha256") != digest(template / "package.json")
        or package["config"]["timeout"] != 30
        or run.get("status") != "complete"
        or run["config"]["package_sha256"] != request["package_sha256"]
        or run["source_sha256"] != request["source_sha256"]
    ):
        raise ValueError("Pipeline authorization, package or source pin differs")
    for key, value in original.items():
        if (
            key not in {"files_sha256", "requires_model_download"}
            and package.get(key) != value
        ):
            raise ValueError("Sealed package changed the frozen configuration")
    for relative, expected in original["files_sha256"].items():
        if package["files_sha256"].get(relative) != expected:
            raise ValueError("Sealed package changed source snapshot bytes")
    sources = {}
    generated = {}
    for relative, expected in package["files_sha256"].items():
        source = safe_file(template, relative)
        if not source.is_file():
            parts = Path(relative).parts
            if len(parts) != 3 or parts[:1] != ("models",):
                raise ValueError("Missing frozen source file")
            role, name = parts[1:]
            pin = request["checkpoint_pins"][role]
            if pin["files_sha256"].get(name) != expected:
                raise ValueError("Checkpoint file is not pinned by the request")
            if name == "download-manifest.json":
                raw = (
                    json.dumps(
                        run["models"][role]["manifest"], ensure_ascii=False, indent=2
                    )
                    + "\n"
                ).encode()
                if hashlib.sha256(raw).hexdigest() != expected:
                    raise ValueError("Cannot reproduce measured checkpoint manifest")
                generated[relative] = raw
                continue
            source = safe_file(Path(request["checkpoints"][role]), name)
        if digest(source) != expected:
            raise ValueError("Source or checkpoint bytes differ from the request")
        sources[relative] = source
    for role, key in (("llm", "model"), ("asr", "asr")):
        pin = request["checkpoint_pins"][role]
        if any(pin[k] != package[key][k] for k in ("repo_id", "revision")):
            raise ValueError("Checkpoint revision differs from the request")
        for name, expected in pin["files_sha256"].items():
            if package["files_sha256"].get(f"models/{role}/{name}") != expected:
                raise ValueError("Checkpoint inventory differs from the request")
    if output.exists() or not output.resolve().is_relative_to(
        Path("outputs/release").resolve()
    ):
        raise ValueError("Choose a fresh directory under outputs/release")
    output.mkdir(parents=True)
    for relative, source in sources.items():
        target = safe_file(output / "package", relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_artifact(source, target)
    for relative, raw in generated.items():
        safe_file(output / "package", relative).write_bytes(raw)
    shutil.copy2(measured_package, output / "package/package.json")
    verify_package(output / "package")
    shutil.copy2(
        Path(__file__).with_name("cuda_release_entrypoint.py"),
        output / "cuda_release_entrypoint.py",
    )
    runtime = request["runtime"]
    runtime["packages"] = {
        **runtime["packages"],
        "huggingface-hub": "1.10.1",
        "flash-linear-attention": "0.6.0",
        "fla-core": "0.6.0",
    }
    release = {
        "id": request["id"],
        "name": request["id"] + " — chưa qua cổng timeout",
        "best_id": request["config"],
        "best_commit": request["best_commit"],
        "source_commit": request["source_commit"],
        "source_snapshot": request["source_snapshot"],
        "package_sha256": request["package_sha256"],
        "entrypoint_sha256": digest(output / "cuda_release_entrypoint.py"),
        "backend": request["backend"],
        "runtime": runtime,
        "runtime_image": RUNTIME_TAG,
        "runtime_image_id": RUNTIME_ID,
        "architecture": "linux/amd64",
        "watchdog_seconds": 30,
        "gate_passed": False,
        "final_candidate": False,
        "gpu_smoke_passed": False,
        "structural_smoke_passed": False,
        "status": "prepared-not-validated",
        "dtype_note": "Frozen source uses GPU capability: FP16 on T4, BF16 on A30. Only T4 measured; A30 not validated.",
    }
    (output / "release.json").write_text(
        json.dumps(release, ensure_ascii=False, indent=2) + "\n"
    )
    (output / "Dockerfile").write_text(
        f"FROM --platform=linux/amd64 {RUNTIME_TAG}\n"
        'LABEL org.opencontainers.image.title="' + release["name"] + '"\n'
        "ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data\n"
        "WORKDIR /opt/lifemate\n"
        "RUN mkdir -p /result && ln -s /result result\n"
        "COPY package/ package/\n"
        "COPY release.json cuda_release_entrypoint.py ./\n"
        "RUN python -c \"import json; from cuda_release_entrypoint import verify_runtime; verify_runtime(json.load(open('release.json'))['runtime'], structural=True)\"\n"
        'ENTRYPOINT ["python", "/opt/lifemate/cuda_release_entrypoint.py", "--release", "/opt/lifemate/release.json", "--output", "/result/submission.jsonl"]\n'
    )
    (output / ".dockerignore").write_text(
        "**/__pycache__\n**/*.pyc\n*.tar*\nverification/\n*.log\n"
    )
    (output / "README.md").write_text(
        f"# {release['name']}\n\n"
        "Gate FAIL: control dev-A 152 có 10 timeout, vượt giới hạn 3. Đây là pipeline thử được người dùng cho phép đóng gói; chưa chứng minh chất lượng/latency A30.\n\n"
        "1. Kiểm SHA256SUMS trước khi chuyển máy.\n"
        "2. Cài Docker, NVIDIA Container Toolkit và driver hỗ trợ CUDA 13.0 trên máy linux/amd64 có GPU.\n"
        "3. Nạp image: `docker load -i pipeline-01-chua-qua-cong-timeout.tar`.\n"
        "4. Chuẩn bị thư mục input theo docs/submission-format.md: input JSONL, audio, catalog, zaic_tools và environment cùng split.\n"
        "5. Tạo thư mục result trống; không tái sử dụng output cũ.\n"
        '6. Chạy: `docker run --rm --network none --gpus \'"device=0"\' -v "$PWD/input:/input:ro" -v "$PWD/result:/result" lifemate:pipeline-01-chua-qua-cong-timeout`.\n'
        "7. Lấy `result/submission.jsonl`; mỗi dòng gồm id, tool_calls, state_hash. Watchdog 30 giây gồm ASR; giữ mọi call thực tế.\n"
        "8. Đọc bằng chứng trong verification.json. Smoke5 chỉ kiểm vận hành/format; không thay cổng timeout152. Source gốc chọn FP16 trên T4 và BF16 trên A30; A30 chưa kiểm.\n"
        "9. Người dùng tự upload Drive và chia sẻ theo yêu cầu BTC; không có thao tác upload/nộp tự động.\n"
    )
    return release


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--measured-package", type=Path, required=True)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(
        args.request, args.measured_package, args.measured_run, args.output
    )
    print(json.dumps({"id": result["id"], "status": result["status"]}))


if __name__ == "__main__":
    main()
