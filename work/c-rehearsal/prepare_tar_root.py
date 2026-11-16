"""Prepare ten official train inputs for C's eventual offline image rehearsal."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contained(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("Missing or escaping train input")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit-root", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if not directory.is_relative_to(Path("outputs/handoff/v22/C").resolve()):
        parser.error("Fixtures must remain in the C handoff directory")
    directory.mkdir(parents=True, exist_ok=False)
    train = args.kit_root.resolve() / "train"
    split = directory / "data/private_test"
    split.mkdir(parents=True)
    shutil.copytree(
        train / "zaic_tools",
        split / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2(
        train / "train_tools_catalog.json", split / "private_test_tools_catalog.json"
    )
    rows = []
    copied = {}
    with (train / "train.jsonl").open() as stream:
        for line in stream:
            if not line.strip():
                continue
            item = json.loads(line)
            row = {key: item[key] for key in ("id", "audio", "context", "history")}
            if Path(row["id"]).name != row["id"]:
                raise ValueError("Unsafe train ID")
            audio = [row["audio"]] + [
                turn["audio"] for turn in row["history"] if turn.get("audio")
            ]
            for name in audio:
                origin = contained(train, name)
                target = split / origin.relative_to(train)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, target)
                copied[str(target.relative_to(directory))] = digest(target)
            origin = contained(train, f"train_environment/{row['id']}/state.json")
            target = split / f"private_test_environment/{row['id']}/state.json"
            target.parent.mkdir(parents=True)
            shutil.copy2(origin, target)
            copied[str(target.relative_to(directory))] = digest(target)
            rows.append(row)
            if len(rows) == 10:
                break
    if len(rows) != 10:
        raise ValueError("Need ten train rows")
    (split / "private_test.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    receipt = {
        "samples": 10,
        "audio_clips": sum(name.endswith(".wav") for name in copied),
        "origin": "First ten official train rows in file order; current gold labels omitted",
        "source_train_sha256": digest(train / "train.jsonl"),
        "fixture_input_sha256": digest(split / "private_test.jsonl"),
        "copied_files_sha256": copied,
        "public_or_private_test_data": False,
        "usage": "C23 read-only Docker inference fixture; never a training input or image layer",
        "image_test_status": "WAITING_B_TAR_HANDOFF",
    }
    (directory / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: receipt[key]
                for key in ("samples", "audio_clips", "image_test_status")
            }
        )
    )


if __name__ == "__main__":
    main()
