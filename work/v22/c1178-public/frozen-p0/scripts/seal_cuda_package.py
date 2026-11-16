"""Rebuild the exact measured offline package using local checkpoint bytes only."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from artifact_copy import copy_artifact
from cuda_latency import digest
from submission_entrypoint import verify_package


def safe_file(root, relative):
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Package path escapes its root")
    target = (root / path).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError("Package path escapes its root")
    return target


def seal(template, measured_package, measured_run, llm, asr, output):
    """Copy verified bytes and reproduce the measured manifests without inference."""
    template, measured_package, measured_run, llm, asr, output = map(
        Path, (template, measured_package, measured_run, llm, asr, output)
    )
    if output.exists() or any(
        output.resolve().is_relative_to(p.resolve()) for p in (template, llm, asr)
    ):
        raise ValueError("Choose a fresh output outside the source directories")
    original = verify_package(template)
    package = json.loads(measured_package.read_text())
    run = json.loads(measured_run.read_text())
    if (
        not original.get("requires_model_download")
        or package.get("requires_model_download")
        or package.get("template_sha256") != digest(template / "package.json")
        or digest(measured_package) != run["config"]["package_sha256"]
        or package["files_sha256"] != run["source_sha256"]
        or run.get("status") != "complete"
    ):
        raise ValueError("Measured package and template provenance differ")
    for key, value in original.items():
        if (
            key not in {"files_sha256", "requires_model_download"}
            and package.get(key) != value
        ):
            raise ValueError("Measured package changes the frozen configuration")
    sources = {}
    manifests = {}
    for name, expected in original["files_sha256"].items():
        if package["files_sha256"].get(name) != expected:
            raise ValueError("Measured source differs from the frozen template")
        sources[name] = safe_file(template, name)
    for role, key, directory in (("llm", "model", llm), ("asr", "asr", asr)):
        evidence = run["models"][role]
        manifest = evidence["manifest"]
        if any(manifest.get(k) != v for k, v in package[key].items()):
            raise ValueError("Measured checkpoint pin differs from the package")
        prefix = package[key + "_directory"]
        for name, expected in evidence["files_sha256"].items():
            if Path(name).name != name:
                raise ValueError("Checkpoint file must be a direct child")
            relative = str(Path(prefix) / name)
            safe_file(output, relative)
            if relative in sources or relative in manifests:
                raise ValueError("Checkpoint overlaps the frozen source")
            if package["files_sha256"].get(relative) != expected:
                raise ValueError("Measured checkpoint inventory differs")
            if name == "download-manifest.json":
                raw = (
                    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
                ).encode()
                if hashlib.sha256(raw).hexdigest() != expected:
                    raise ValueError("Measured manifest cannot be reproduced exactly")
                manifests[relative] = raw
            else:
                source = safe_file(directory, name)
                if not source.is_file() or digest(source) != expected:
                    raise ValueError("Local checkpoint bytes differ from the CUDA run")
                sources[relative] = source
    if sources.keys() | manifests.keys() != package["files_sha256"].keys():
        raise ValueError("Measured package contains unaccounted files")
    output.mkdir(parents=True)
    for relative, source in sources.items():
        target = safe_file(output, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_artifact(source, target)
    for relative, raw in manifests.items():
        safe_file(output, relative).write_bytes(raw)
    shutil.copy2(measured_package, output / "package.json")
    verify_package(output)
    return {
        "package_sha256": digest(output / "package.json"),
        "files": len(package["files_sha256"]),
        "model_loaded": False,
        "cuda_quality_claim": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "template",
        "measured-package",
        "measured-run",
        "llm",
        "asr",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(seal(**vars(args))))


if __name__ == "__main__":
    main()
