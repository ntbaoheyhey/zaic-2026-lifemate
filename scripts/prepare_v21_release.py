"""Create the source-only Qwen3-2507 Docker context before BEST selection."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from v21_release import BASE, TRANSFORM, sha


def prepare(repo, output, packages):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError("Never rebuild an existing release context")
    output.mkdir(parents=True)
    names = subprocess.check_output(
        ["git", "ls-files", "scripts/*.py", "src/*.py"], cwd=repo, text=True
    ).splitlines()
    names += ["scripts/v21_release.py", "scripts/prepare_v21_release.py"]
    for name in sorted(set(names)):
        target = output / "package" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
    packages = {
        k: v
        for k, v in packages.items()
        if k not in {"flash-linear-attention", "fla-core"}
    }
    release = {
        "format": "v21-solution2",
        "status": "source-only",
        "best_id": None,
        "base_model": BASE,
        "inference_transform": TRANSFORM,
        "watchdog_seconds": 30,
        "context_limit": 16384,
        "packages": packages,
        "source_sha256": {
            str(p.relative_to(output)): sha(p)
            for p in sorted((output / "package").rglob("*.py"))
        },
    }
    (output / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    (output / "runtime-requirements.txt").write_text(
        "".join(f"{k}=={v}\n" for k, v in sorted(packages.items()))
    )
    (output / "Dockerfile").write_text("""ARG RUNTIME_IMAGE
FROM --platform=linux/amd64 ${RUNTIME_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
COPY runtime-requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r runtime-requirements.txt
COPY package/ package/
COPY release.json model-spec.json ./
RUN mkdir -p /result
ENTRYPOINT ["python", "/opt/lifemate/package/scripts/v21_release.py", "--output", "/result/submission.jsonl"]
""")
    (output / "README.md").write_text(
        "# Qwen3-2507 Solution 2 source context\n\n"
        "Source-only: no selected weights, Docker build or CUDA smoke is claimed. "
        "The entrypoint reuses G1AudioSample, its I10 untied LoRA merge, optional WiSE alpha, "
        "ASR2 and the parent-enforced 30-second watchdog. It accepts flat or nested official "
        "input folders and writes the standard JSONL output.\n\n"
        "Before sealing, select the promoted BEST, populate package/models/llm, "
        "package/models/asr and package/models/training from their exact pins, preserve "
        "the original training provenance/checkpoint record, add model-spec.json, and "
        "record its SHA256 and BEST id in release.json. Set status to sealed only after "
        "verification. Build with a digest-pinned linux/amd64 RUNTIME_IMAGE. Keep inference "
        "network disabled. Compare the exact package on 20 public IDs with the retained "
        "Kaggle runner before shipping. This source context does not replace Solution 1.\n"
    )
    return {
        "status": "source-only",
        "source_files": len(release["source_sha256"]),
        "weights_copied": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.repo, args.output, json.loads(args.plan.read_text())["packages"]
            )
        )
    )


if __name__ == "__main__":
    main()
