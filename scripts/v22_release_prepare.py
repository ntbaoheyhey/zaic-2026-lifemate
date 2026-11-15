"""Create the v22 offline source context; model sealing is a separate verified step."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from v20_g1_evaluate import sha
from v22_release_entrypoint import BASE, configuration
from v22_release_guideline import TOOLING, write_files


def dockerfile_recipe():
    """Use a real /code directory; retain the qualified dependency prefix."""
    return """ARG RUNTIME_IMAGE
FROM --platform=linux/amd64 ${RUNTIME_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONHASHSEED=2026 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
COPY runtime-requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r runtime-requirements.txt
WORKDIR /code
COPY package/ package/
COPY ["Dockerfile", "Dockerfile"]
COPY release.json runtime-requirements.txt ./
COPY predict.sh start_jupyter.sh predict_notebook.ipynb README.md ./
COPY training_code/ training_code/
COPY qualification/ qualification/
RUN mkdir -p /result && chmod 755 /code/predict.sh /code/start_jupyter.sh
EXPOSE 9777
ENTRYPOINT []
CMD ["bash", "/code/predict.sh"]
"""


def prepare(repo, output, packages, controller):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError("Never replace an existing release context")
    config = configuration(controller)
    names = subprocess.check_output(
        ["git", "ls-files", "scripts/*.py", "src/*.py"], cwd=repo, text=True
    ).splitlines()
    names.extend(str(p.relative_to(repo)) for p in (repo / "scripts").glob("v22_*.py"))
    output.mkdir(parents=True)
    for name in sorted(set(names)):
        target = output / "package" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / name, target)
    required_files = write_files(output)
    packages = {
        k: v
        for k, v in packages.items()
        if k not in {"flash-linear-attention", "fla-core"}
    }
    release = {
        "format": "v22-offline",
        "status": "source-only",
        "base_model": BASE,
        "watchdog_seconds": 30,
        "internal_seconds": 27,
        "context_limit": 16384,
        "clock_assumption": "model initialization before sample dispatch",
        "controller": config,
        "packages": packages,
        "tooling_packages": TOOLING,
        "training_reproduction": "pending-frozen-selection",
        "source_sha256": {
            str(p.relative_to(output)): sha(p)
            for p in sorted((output / "package").rglob("*.py"))
        },
    }
    release["source_sha256"].update(
        {name: sha(output / name) for name in required_files}
    )
    (output / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    (output / "runtime-requirements.txt").write_text(
        "".join(f"{k}=={v}\n" for k, v in sorted({**packages, **TOOLING}.items()))
    )
    (output / "Dockerfile").write_text(dockerfile_recipe())
    return {
        "status": "source-only",
        "source_files": len(release["source_sha256"]),
        "weights_copied": False,
        "docker_built": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "output", "plan", "spec"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.repo,
                args.output,
                json.loads(args.plan.read_text())["packages"],
                json.loads(args.spec.read_text())["controller"],
            )
        )
    )


if __name__ == "__main__":
    main()
