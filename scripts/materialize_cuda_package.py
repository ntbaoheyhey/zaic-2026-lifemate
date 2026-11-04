"""Download missing base models and seal audited premerged ASR/LLM templates."""

import argparse
import json
from pathlib import Path

from prepare_asr_hf import convert, digest
from verify_hf_snapshot import verify_snapshot

from lifemate.run_io import atomic_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", required=True, type=Path)
    p.add_argument("--cache", required=True, type=Path)
    args = p.parse_args()
    package = args.package
    manifest = json.loads((package / "package.json").read_text())
    if not manifest.get("requires_model_download"):
        raise ValueError("Only a fresh weights-free template can be materialized")
    expected = manifest["files_sha256"]
    actual = {
        str(x.relative_to(package))
        for x in package.rglob("*")
        if x.is_file() and x.name != "package.json" and "__pycache__" not in x.parts
    }
    if set(expected) != actual or any(
        digest(package / name) != value for name, value in expected.items()
    ):
        raise ValueError("Template provenance mismatch")
    from huggingface_hub import HfApi, snapshot_download

    registry = json.loads((package / "configs/models.json").read_text())
    template_hash = digest(package / "package.json")
    merged = manifest.get("merged_checkpoints", {})
    if set(merged) - {"asr", "model"}:
        raise ValueError("Unsupported uploaded model role")
    if "model" in merged:
        from cuda_llm_handoff import verify_staged_llm

        verify_staged_llm(package, manifest)
    if "asr" in merged:
        from cuda_asr_handoff import verify_staged_asr

        verify_staged_asr(package, manifest)
    for role, key, target in (
        ("model", manifest["model_key"], package / manifest["model_directory"]),
        ("asr", "qwen3-asr", args.cache / "asr-original"),
    ):
        entry = registry[key]
        pin = manifest[role]
        if (
            pin["repo_id"] != entry["base_model"]
            or pin["revision"] != entry["base_revision"]
        ):
            raise ValueError("Template model differs from allowlisted base pin")
        if role in merged:
            continue
        if target.exists():
            raise ValueError("Model target already exists; preserve old run")
        info = HfApi().model_info(
            pin["repo_id"], revision=pin["revision"], files_metadata=True
        )
        snapshot_download(
            pin["repo_id"],
            revision=pin["revision"],
            local_dir=target,
            allow_patterns=[
                "*.json",
                "*.safetensors",
                "*.txt",
                "*.jinja",
                "README.md",
                "LICENSE*",
            ],
        )
        verified = verify_snapshot(
            target, info, repo_id=pin["repo_id"], revision=pin["revision"]
        )
        atomic_json(target / "download-manifest.json", {**pin, **verified})
        print(
            json.dumps({"role": role, "verified_files": len(verified["files_sha256"])}),
            flush=True,
        )
    if "asr" not in merged:
        convert(
            args.cache / "asr-original",
            package / manifest["asr_directory"],
            registry["qwen3-asr"],
        )
    manifest["requires_model_download"] = False
    manifest["template_sha256"] = template_hash
    manifest["files_sha256"] = {
        str(x.relative_to(package)): digest(x)
        for x in sorted(package.rglob("*"))
        if x.is_file()
        and x.name != "package.json"
        and "__pycache__" not in x.parts
        and ".cache" not in x.parts
    }
    atomic_json(package / "package.json", manifest)
    from submission_entrypoint import verify_package

    verify_package(package)
    print(
        json.dumps({"package_sealed": True, "template_sha256": template_hash}),
        flush=True,
    )


if __name__ == "__main__":
    main()
