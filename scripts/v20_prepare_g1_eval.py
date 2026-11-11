"""Stage held-out visible inputs separately from the frozen G1 training bundle."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from v20_g1_evaluate import sha

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json


def export_bundle(root, panels, output):
    root, output = Path(root), Path(output)
    if output.exists():
        raise ValueError("Never overwrite a prepared evaluation bundle")
    selected = {sid for ids in panels.values() for sid in ids}
    if any(not re.fullmatch(r"train_\d+", sid) for sid in selected):
        raise ValueError("Evaluation must use the fixed train held-outs")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime = load_runtime(root, "train")
    destination = output / "data/train"
    destination.mkdir(parents=True)
    for mode, panel in (("gold", "H150"), ("audio", "A152")):
        fields = (
            "id",
            "context",
            "history",
            "audio_text" if mode == "gold" else "audio",
        )
        visible = [{k: raw[sid][k] for k in fields} for sid in panels[panel]]
        (output / f"{mode}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in visible)
        )
        if mode == "audio":
            for row in visible:
                relative = Path(row["audio"])
                source = (root / "train" / relative).resolve()
                if relative.is_absolute() or not source.is_relative_to(
                    (root / "train").resolve()
                ):
                    raise ValueError("Audio path escapes the input tree")
                target = destination / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    shutil.copy2(
        root / "train/train_tools_catalog.json",
        destination / "train_tools_catalog.json",
    )
    shutil.copytree(
        root / "train/zaic_tools",
        destination / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    initial = {}
    for sid in sorted(selected):
        initial[sid] = runtime.ToolEnv("train", sid, root=root).get_state_hash()
        target = destination / "train_environment" / sid
        target.mkdir(parents=True)
        shutil.copy2(
            root / "train/train_environment" / sid / "state.json", target / "state.json"
        )
    manifest = {
        "panels": panels,
        "initial_state_hashes": initial,
        "files_sha256": {
            str(p.relative_to(output)): sha(p)
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "training_eligible": False,
        "audio_has_gold_transcripts": False,
    }
    atomic_json(output / "manifest.json", manifest)
    return manifest


def prepare(repo, root, output):
    manifest = json.loads(
        (Path(repo) / "outputs/handoff/v20/g1-manifest-01/manifest.json").read_text()
    )
    panels = manifest["heldout"]
    if set(panels) != {"H150", "A152"} or any(
        len(panels[k]) != n or len(set(panels[k])) != n
        for k, n in (("H150", 150), ("A152", 152))
    ):
        raise ValueError("Frozen G1 held-out panels changed")
    if set(manifest["train_source_ids"]) & {
        sid for ids in panels.values() for sid in ids
    }:
        raise ValueError("G1 training overlaps the held-outs")
    return export_bundle(root, panels, output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    result = prepare(a.repo, a.root, a.output)
    print(
        json.dumps(
            {
                "panels": {k: len(v) for k, v in result["panels"].items()},
                "files": len(result["files_sha256"]),
            }
        )
    )


if __name__ == "__main__":
    main()
