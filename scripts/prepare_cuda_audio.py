"""Create a fresh private dev-A audio bundle from a verified gold snapshot."""

import argparse
import json
import shutil
from pathlib import Path

from cuda_latency import digest, verify_bundle

from lifemate.asr import audio_path, audio_references


def strip_transcripts(row):
    row = json.loads(json.dumps(row))
    row.pop("audio_text", None)
    for turn in row.get("history", []):
        if turn.get("role") == "user":
            turn.pop("audio_text", None)
            turn.pop("text", None)
    return row


def prepare(gold, root, output, registry, state):
    gold, root, output = Path(gold), Path(root), Path(output)
    if output.exists() or not output.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        raise ValueError("Choose a fresh directory under gitignored outputs")
    bundle, ids = verify_bundle(gold)
    best = state["best"]
    if any(bundle["best"].get(k) != best.get(k) for k in ("id", "controller", "flags")):
        raise ValueError("Gold bundle is stale relative to the working best")
    entry = registry["qwen3-asr"]
    if not entry.get("base_revision"):
        raise ValueError("Original ASR revision must be pinned first")
    rows = [
        strip_transcripts(json.loads(line))
        for line in (gold / "data/train/train.jsonl").read_text().splitlines()
    ]
    references = sorted(
        {relative for row in rows for relative in audio_references(row)}
    )
    sources = {relative: audio_path(root, "train", relative) for relative in references}
    shutil.copytree(gold, output)
    (output / "mlx-parity10.json").unlink()
    for name in ("notebooks", "docs"):
        if (output / name).exists():
            shutil.rmtree(output / name)
    data = output / "data/train/train.jsonl"
    data.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    (output / "dev-a.json").write_text(
        json.dumps(
            {"dataset_sha256": digest(data), "partitions": {"dev-A": ids}}, indent=2
        )
        + "\n"
    )
    for relative, source in sources.items():
        target = output / "data/train" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name in (
        "cuda_audio.py",
        "cuda_latency.py",
        "submission_runtime.py",
        "download_cuda_models.py",
        "prepare_asr_hf.py",
        "count_model_tensors.py",
    ):
        shutil.copy2(Path("scripts") / name, output / "scripts" / name)
    changed_source = []
    for path in sorted(Path("src/lifemate").glob("*.py")):
        relative = str(Path("src/lifemate") / path.name)
        if digest(path) != bundle["files_sha256"].get(relative):
            changed_source.append(relative)
        shutil.copy2(path, output / relative)
    (output / "models-allowlist.json").write_text(json.dumps(registry, indent=2) + "\n")
    bundle.update(
        kind="Private dev-A audio deployment candidate; no quality or CUDA pass claimed",
        input_mode="audio",
        audio_files=len(references),
        parity_samples=0,
        source_changes_since_gold_snapshot=changed_source,
        asr={
            "repo_id": entry["base_model"],
            "revision": entry["base_revision"],
            "base_parameter_count": entry["base_parameter_count"],
            "license": entry["license"],
        },
        restrictions="Private dev-A only. Gold transcripts stripped. No dev-B/validation, supervision labels, final states, weights or credentials. Initial states are ToolEnv-only. Live ASR and tools share the 30-second watchdog. No portal submission.",
    )
    bundle["files_sha256"] = {
        str(p.relative_to(output)): digest(p)
        for p in sorted(output.rglob("*"))
        if p.is_file() and p.name != "bundle.json"
    }
    (output / "bundle.json").write_text(json.dumps(bundle, indent=2) + "\n")
    verify_bundle(output, audio=True)
    return bundle


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gold-bundle", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    p.add_argument("--state", type=Path, default=Path("outputs/autopilot-state.json"))
    args = p.parse_args()
    bundle = prepare(
        args.gold_bundle,
        args.root,
        args.output,
        json.loads(args.registry.read_text()),
        json.loads(args.state.read_text()),
    )
    print(
        json.dumps(
            {
                "samples": bundle["samples"],
                "audio_files": bundle["audio_files"],
                "hashes": len(bundle["files_sha256"]),
                "executed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
