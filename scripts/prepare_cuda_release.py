"""Prepare an offline Docker context from an exact, complete CUDA quality gate."""

import argparse
import json
import re
import shutil
from pathlib import Path

from artifact_copy import copy_artifact
from cuda_latency import digest
from kaggle_public_gate import frozen_backend_plan
from submission_entrypoint import verify_package


def runtime_constraints(freeze, runtime):
    """Constrain installed dependencies without copying unrelated Kaggle packages."""
    pins = {}
    for line in freeze.splitlines():
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+!-]+)", line.strip())
        if match:
            name, version = match.groups()
            key = re.sub(r"[-_.]+", "-", name).lower()
            if key in pins and pins[key] != version:
                raise ValueError("Ambiguous dependency versions in CUDA freeze")
            pins[key] = version
    expected = {
        **runtime["packages"],
        "torch": runtime["torch_version"],
        "huggingface-hub": "1.10.1",
        "flash-linear-attention": "0.6.0",
        "fla-core": "0.6.0",
    }
    if any(
        pins.get(re.sub(r"[-_.]+", "-", k).lower()) != v for k, v in expected.items()
    ):
        raise ValueError("CUDA dependency freeze differs from the measured runtime")
    return "".join(f"{name}=={pins[name]}\n" for name in sorted(pins))


def dockerfile(base_image, runtime, python_image=None):
    image_pattern = r"[a-z0-9./:_-]+@sha256:[0-9a-f]{64}"
    if not re.fullmatch(image_pattern, base_image):
        raise ValueError("Pin the linux/amd64 CUDA base image by registry digest")
    python_stage, python_install = "", ""
    if python_image is not None:
        if not re.fullmatch(image_pattern, python_image):
            raise ValueError("Pin the matching CPython stage by registry digest")
        if not re.fullmatch(r"[0-9.]+\+cu[0-9]+", runtime["torch_version"]):
            raise ValueError("Require an official CUDA Torch wheel version")
        wheel_index = runtime["torch_version"].split("+")[1]
        python_stage = f"FROM --platform=linux/amd64 {python_image} AS python-runtime\n"
        python_install = f"""COPY --from=python-runtime /usr/local/ /usr/local/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libexpat1 libffi8 libssl3t64 libbz2-1.0 liblzma5 zlib1g libsqlite3-0 libreadline8t64 libncursesw6 libuuid1 && rm -rf /var/lib/apt/lists/* && ldconfig
RUN python -m pip install --no-cache-dir --only-binary=:all: -c gate-constraints.txt torch=={runtime["torch_version"]} --index-url https://download.pytorch.org/whl/{wheel_index} --extra-index-url https://pypi.org/simple
"""
    requirements = {
        **runtime["packages"],
        "huggingface-hub": "1.10.1",
        "flash-linear-attention": "0.6.0",
        "fla-core": "0.6.0",
    }
    if any(
        not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
        or not re.fullmatch(r"[A-Za-z0-9_.+!-]+", version)
        for name, version in requirements.items()
    ):
        raise ValueError("Unsupported dependency pin")
    pins = " ".join(f"{name}=={version}" for name, version in requirements.items())
    return f"""{python_stage}FROM --platform=linux/amd64 {base_image}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
RUN mkdir -p /result && ln -s /result result
COPY gate-constraints.txt ./
{python_install}RUN python -m pip uninstall -y causal-conv1d && python -m pip install --no-cache-dir --only-binary=:all: -c gate-constraints.txt {pins}
COPY package/ package/
COPY release.json cuda_release_entrypoint.py ./
RUN python -c "import json; from cuda_release_entrypoint import verify_runtime; verify_runtime(json.load(open('release.json'))['runtime'], structural=True)"
ENTRYPOINT ["python", "/opt/lifemate/cuda_release_entrypoint.py", "--release", "/opt/lifemate/release.json", "--output", "/result/submission.jsonl"]
"""


def prepare(
    gate_job,
    handoff,
    sealed_package,
    base_image,
    output,
    python_image=None,
    *,
    retrieval_score=None,
    retrieval_arm=None,
):
    gate_job, sealed_package, output = map(Path, (gate_job, sealed_package, output))
    deployment = json.loads((gate_job / "run.json").read_text())
    best = json.loads(Path("outputs/BEST.json").read_text())
    if bool(retrieval_score) != bool(retrieval_arm):
        raise ValueError("Retrieval release needs both score and selected arm")
    if retrieval_score:
        from retrieval_public_gate import (
            load_retrieval_reference,
            select_retrieval_snapshot,
        )

        run, report = load_retrieval_reference(gate_job, retrieval_score, retrieval_arm)
        best = select_retrieval_snapshot(deployment, best, report)
        freeze = gate_job / "results/paired-retrieval-requirements.txt"
    else:
        if deployment["best_snapshot"] != best:
            raise ValueError("BEST changed since the CUDA gate")
        reports = [r for r in handoff["runs"] if r["id"] == deployment["id"]]
        if len(reports) != 1:
            raise ValueError("Require one verified gate report")
        report = reports[0]
        run = json.loads((gate_job / "results/b1-fla.run.json").read_text())
        freeze = gate_job / "results/b1-fla-requirements.txt"
    if (
        run["config"]["device"].get("dtype_policy") != "float16"
        or run["config"]["device"].get("dtype") != "float16"
    ):
        raise ValueError("A30 release needs a gate with explicitly fixed FP16 dtype")
    backend = frozen_backend_plan(
        gate_job / "kernel/notebook.ipynb",
        deployment,
        run,
        report,
        gate_job / "payload/package",
    )
    package = verify_package(sealed_package)
    if (
        package.get("requires_model_download")
        or digest(sealed_package / "package.json") != report["package_sha256"]
        or package["files_sha256"] != run["source_sha256"]
    ):
        raise ValueError("Offline model/source bytes must match the measured package")
    constraints = runtime_constraints(freeze.read_text(), run["config"]["device"])
    docker = dockerfile(base_image, run["config"]["device"], python_image)
    if output.exists() or not output.resolve().is_relative_to(
        Path("outputs/release").resolve()
    ):
        raise ValueError("Choose a fresh directory under outputs/release")
    output.mkdir(parents=True)
    shutil.copytree(
        sealed_package,
        output / "package",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".cache"),
        copy_function=copy_artifact,
    )
    shutil.copy2(
        Path(__file__).with_name("cuda_release_entrypoint.py"),
        output / "cuda_release_entrypoint.py",
    )
    release = {
        "best_id": best["id"],
        "gate_id": deployment["id"],
        "final_candidate": best.get("final_candidate", False),
        "backend": backend,
        "runtime": run["config"]["device"],
        "package_sha256": report["package_sha256"],
        "base_image": base_image,
        "python_image": python_image,
        "architecture": "linux/amd64",
        "watchdog_seconds": 30,
        "gpu_docker_gate_passed": False,
        "structural_smoke_passed": False,
        "status": "prepared-not-validated",
    }
    (output / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    (output / "gate-constraints.txt").write_text(constraints)
    (output / "Dockerfile").write_text(docker)
    (output / ".dockerignore").write_text("**/__pycache__\n**/*.pyc\n*.tar*\n")
    (output / "README.md").write_text(
        "# Docker ứng viên — chưa khuyến nghị nộp\n\n"
        "1. Xác minh BEST và cổng CUDA152 trong release.json vẫn hiện hành.\n"
        "2. Build linux/amd64 với nice -n 19; kiểm runtime trong build phải PASS.\n"
        "3. Chạy cùng release entrypoint trên Kaggle đủ152 dev-A audio; áp lại cổng CUDA.\n"
        "4. Khi A không chạy public634, chạy Docker CPU với nice -n 19 và --structural-smoke; không tạo prediction.\n"
        "5. Chạy inference offline với --network none, một GPU, mount input chỉ đọc và result ghi được.\n"
        "6. Xác minh result/submission.jsonl và summary; không tự nộp portal.\n"
        "7. docker save rồi nén vào thư mục release mới, tạo SHA256; giữ tarball ngoài Git.\n"
        "8. Chỉ người dùng upload Drive, chia sẻ BTC và nộp solution; tối đa2 lần, chấm bản cuối.\n"
    )
    return release


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-job", type=Path, required=True)
    parser.add_argument("--sealed-package", type=Path, required=True)
    parser.add_argument("--base-image", required=True)
    parser.add_argument("--python-image")
    parser.add_argument("--retrieval-score", type=Path)
    parser.add_argument("--retrieval-arm")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--handoff", type=Path, default=Path("outputs/handoff/cuda.json")
    )
    args = parser.parse_args()
    release = prepare(
        args.gate_job,
        None if args.retrieval_score else json.loads(args.handoff.read_text()),
        args.sealed_package,
        args.base_image,
        args.output,
        args.python_image,
        retrieval_score=args.retrieval_score,
        retrieval_arm=args.retrieval_arm,
    )
    print(json.dumps({"output": str(args.output), "status": release["status"]}))


if __name__ == "__main__":
    main()
