"""Create a fresh model-pinned offline deployment candidate without test data."""

import argparse
import copy
import json
import re
import shutil
from pathlib import Path

from artifact_copy import copy_artifact
from cuda_audio import verify_checkpoint
from submission_entrypoint import BOOLEAN_FLAGS, digest, runtime_config, verify_package


def best_config(best):
    config = {
        "controller": best["controller"],
        "timeout": 30,
        "max_steps": 10,
        "max_tokens": 256,
        "context_limit": 16384,
    }
    inference = best.get("inference", {})
    if set(inference) - {"timeout", "max_steps", "max_tokens", "context_limit"}:
        raise ValueError("Best contains an unpackaged inference option")
    config.update(inference)
    flags = iter(best.get("flags", []))
    bank = None
    for flag in flags:
        key = flag.removeprefix("--").replace("-", "_")
        if key in BOOLEAN_FLAGS:
            config[key] = True
        elif key in {
            "soft_stop_seconds",
            "min_generation_seconds",
            "soft_deadline_seconds",
        }:
            config[key] = float(next(flags))
        elif key == "fewshot_bank":
            bank = Path(next(flags))
        elif key == "fewshot_token_budget":
            config[key] = int(next(flags))
        else:
            raise ValueError(
                "Best contains an unpackaged option; do not silently omit it"
            )
    if bank is not None and config["controller"] != "native":
        raise ValueError("Portable demonstrations require the native controller")
    return runtime_config(config), bank


def portable_bank(source, original_manifest, output):
    from lifemate.fewshot import FewShotBank

    source_bank = FewShotBank(source, original_manifest)
    original = json.loads(Path(original_manifest).read_text())
    data = output / "data"
    data.mkdir()
    membership = data / "train-membership.json"
    membership.write_text(
        json.dumps(
            {
                "dataset_sha256": original["dataset_sha256"],
                "partitions": {"train": original["partitions"]["train"]},
            },
            indent=2,
        )
        + "\n"
    )
    target = data / "fewshot"
    target.mkdir()
    shutil.copy2(Path(source) / "examples.jsonl", target / "examples.jsonl")
    manifest = copy.deepcopy(json.loads((Path(source) / "manifest.json").read_text()))
    manifest["upstream_original_manifest_sha256"] = manifest["original_manifest_sha256"]
    manifest["upstream_manifest_sha256"] = source_bank.pin["manifest_sha256"]
    manifest["original_manifest_sha256"] = digest(membership)
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    result = FewShotBank(target, membership)
    if result.pin["examples_sha256"] != source_bank.pin["examples_sha256"]:
        raise ValueError("Portable demonstration bytes changed")
    return {
        "directory": "data/fewshot",
        "original_manifest": "data/train-membership.json",
        "source_pin": source_bank.pin,
        "runtime_pin": result.pin,
        "examples": len(result.examples),
    }


def checkpoint_spec(entry):
    return {
        "repo_id": entry["base_model"],
        "revision": entry["base_revision"],
        "base_parameter_count": entry["base_parameter_count"],
        "license": entry["license"],
    }


def copy_checkpoint(source, target):
    names = {
        "config.json",
        "generation_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "preprocessor_config.json",
        "processor_config.json",
        "chat_template.json",
        "added_tokens.json",
        "special_tokens_map.json",
        "vocab.json",
        "merges.txt",
        "tokenizer.model",
        "chat_template.jinja",
        "model.safetensors.index.json",
        "README.md",
        "download-manifest.json",
        "run.json",
    }
    target.mkdir(parents=True)
    for path in source.iterdir():
        if path.is_file() and (
            path.name in names
            or path.suffix == ".safetensors"
            or path.name.startswith("LICENSE")
        ):
            copy_artifact(path, target / path.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, default=Path("outputs/autopilot-state.json"))
    p.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    p.add_argument(
        "--original-manifest", type=Path, default=Path("outputs/splits.json")
    )
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--asr-model", type=Path, required=True)
    p.add_argument("--base-image-digest", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists() or not args.output.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Choose a fresh directory under local gitignored outputs")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", args.base_image_digest):
        p.error("Resolve and pin the official Python image digest first")
    best = json.loads(args.state.read_text())["best"]
    registry = json.loads(args.registry.read_text())
    key = next(
        (
            k
            for k in ("qwen3-4b", "qwen3.5-4b")
            if Path(best["model"]).name == registry[k]["directory"]
        ),
        None,
    )
    if key is None:
        raise ValueError("Working best does not match an allowlisted checkpoint")
    config, bank = best_config(best)
    model, asr = checkpoint_spec(registry[key]), checkpoint_spec(registry["qwen3-asr"])
    lm_info = verify_checkpoint(args.model, model)
    asr_info = verify_checkpoint(args.asr_model, asr, converted=True)
    total = (
        lm_info["tensor_elements_conservative"]
        + asr_info["tensor_elements_conservative"]
    )
    if (
        lm_info["tensor_elements_conservative"] >= 5_000_000_000
        or total >= 6_000_000_000
    ):
        raise ValueError("Actual tensor budget exceeded")
    args.output.mkdir(parents=True)
    fewshot = portable_bank(bank, args.original_manifest, args.output) if bank else None
    shutil.copytree(
        "src/lifemate",
        args.output / "src/lifemate",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (args.output / "scripts").mkdir()
    for name in (
        "submission_entrypoint.py",
        "submission_runtime.py",
        "cuda_audio.py",
        "cuda_latency.py",
        "count_model_tensors.py",
    ):
        shutil.copy2(Path("scripts") / name, args.output / "scripts" / name)
    (args.output / "configs").mkdir()
    shutil.copy2(args.registry, args.output / "configs/models.json")
    shutil.copy2("pyproject.toml", args.output / "pyproject.toml")
    (args.output / "training").mkdir()
    for name in ("train_lora_cuda.py", "completion_dataset.py"):
        shutil.copy2(Path("scripts") / name, args.output / "training" / name)
    copy_checkpoint(args.model, args.output / "models/llm")
    copy_checkpoint(args.asr_model, args.output / "models/asr")
    dockerfile = f"""FROM python:3.11-slim-bookworm@{args.base_image_digest}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=data
RUN python -m pip install --no-cache-dir torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
RUN python -m pip install --no-cache-dir transformers==5.13.0 accelerate==1.12.0 numpy==2.4.6
COPY . lifemate/
RUN python -m pip install --no-deps --no-cache-dir -e lifemate && python -m pip freeze > runtime-requirements.txt
ENTRYPOINT ["python", "lifemate/scripts/submission_entrypoint.py", "--package", "lifemate", "--output", "result/submission.jsonl"]
"""
    (args.output / "Dockerfile").write_text(dockerfile)
    (args.output / ".dockerignore").write_text(
        "**/__pycache__\n**/*.pyc\n**/.cache\n**/*.egg-info\n"
    )
    (
        args.output / "README.md"
    ).write_text("""# Deployment candidate — chưa xác minh GPU/BTC

1. Đây là snapshot cấu hình best lúc chuẩn bị, chưa phải ứng viên cuối; không tự nộp portal hoặc chia sẻ công khai.
2. Kiểm package.json và model pins; package có code, checkpoint hợp lệ và bank train-only nếu bật few-shot; không có test data, environment, prediction hay credential.
3. Build trên máy có Docker: docker build --platform linux/amd64 -t lifemate-candidate .
4. Image dùng base Python đã pin digest và dependency cố định. Cần NVIDIA CUDA để chạy model; Mac chỉ kiểm build/CPU, không chứng minh A30.
5. Theo contract BTC, mount input vào đúng vị trí và chạy hoàn toàn offline. LIFEMATE_DATA_ROOT trỏ input; output là result/submission.jsonl.
6. EntryPoint nhận public_test/private_test dạng flat hoặc nested; không copy/open environment, chỉ tạo alias thư mục và dùng một ToolEnv/mẫu.
7. Giữ toàn bộ result/run/summary/watchdog. Không tự retry public/private; hash chưa biết sau timeout không được bịa. Cần đối chiếu scorer/schema BTC cho failure rows.
8. Chỉ sau số CUDA, quality gates và validation mới đóng gói image/checksum cuối; người dùng tự nộp. Docker này không chứa adapter vì current snapshot chưa fine-tune thành công.
""")
    files = {
        str(f.relative_to(args.output)): digest(f)
        for f in sorted(args.output.rglob("*"))
        if f.is_file()
    }
    package = {
        "kind": "offline deployment candidate; not final or GPU validated",
        "best_id": best["id"],
        "model_key": key,
        "config": config,
        "fewshot": fewshot,
        "model": model,
        "asr": asr,
        "model_directory": "models/llm",
        "asr_directory": "models/asr",
        "conservative_tensor_total": total,
        "base_image": "python:3.11-slim-bookworm@" + args.base_image_digest,
        "files_sha256": files,
        "cuda_verified": False,
        "portal_submission_performed": False,
        "training_status": "pretrained base; no adapter; Mac smoke failures preserved in journal",
    }
    (args.output / "package.json").write_text(json.dumps(package, indent=2) + "\n")
    verify_package(args.output)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "files": len(files),
                "best": best["id"],
                "tensor_total_conservative": total,
                "cuda_verified": False,
            }
        )
    )


if __name__ == "__main__":
    main()
