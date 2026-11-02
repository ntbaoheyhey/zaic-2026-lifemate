"""Read-only structural audit; no state-file reads or public-test labelling.

Only aggregate statistics are written to the chosen report directory.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import statistics
import unicodedata
import wave
from pathlib import Path


def distribution(values):
    values = sorted(values)
    if not values:
        return {}
    return {
        "n": len(values),
        "min": values[0],
        "median": statistics.median(values),
        "mean": statistics.mean(values),
        "p95": values[int((len(values) - 1) * 0.95)],
        "max": values[-1],
        "sum": sum(values),
    }


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def profile(root, split):
    folder = root / split
    rows = read_jsonl(folder / f"{split}.jsonl")
    catalog = json.loads((folder / f"{split}_tools_catalog.json").read_text())
    tools = {t["name"]: t for app in catalog["apps"] for t in app["tools"]}
    apps = {a["id"] for a in catalog["apps"]}
    roles = collections.Counter()
    missing_audio = []
    audio_refs = set()
    latest_audio = set()
    for row in rows:
        latest_audio.add(row["audio"])
        audio_refs.add(row["audio"])
        for turn in row.get("history", []):
            roles[turn.get("role", "unknown")] += 1
            if turn.get("audio"):
                audio_refs.add(turn["audio"])
    durations = {}
    formats = collections.Counter()
    audio_errors = []
    for name in sorted(audio_refs):
        p = folder / name
        if not p.is_file():
            missing_audio.append(name)
            continue
        try:
            with wave.open(str(p), "rb") as f:
                durations[name] = f.getnframes() / f.getframerate()
                formats[
                    f"{f.getframerate()}Hz/{f.getnchannels()}ch/{8 * f.getsampwidth()}bit"
                ] += 1
        except Exception as e:  # noqa: BLE001 - record each malformed audio file in the audit
            audio_errors.append({"audio": name, "error": str(e)})
    sample_audio_seconds = []
    for row in rows:
        names = {row["audio"]} | {
            t["audio"] for t in row.get("history", []) if t.get("audio")
        }
        sample_audio_seconds.append(
            sum(durations.get(name, 0) for name in sorted(names))
        )
    result = {
        "samples": len(rows),
        "duplicate_ids": len(rows) - len({r["id"] for r in rows}),
        "top_level_keys": sorted(set().union(*(set(r) for r in rows))),
        "catalog_apps_including_sys": len(apps),
        "catalog_tools": len(tools),
        "tool_kinds": dict(collections.Counter(t.get("kind") for t in tools.values())),
        "samples_with_history": sum(bool(r.get("history")) for r in rows),
        "history_turn_count": distribution([len(r.get("history", [])) for r in rows]),
        "history_roles": dict(roles),
        "installed_app_count": distribution(
            [len(r["context"]["installed_apps"]) for r in rows]
        ),
        "available_tool_count_excluding_implicit_sys": distribution(
            [
                sum(
                    len(v.get("tools", []))
                    for v in r["context"]["installed_apps"].values()
                )
                for r in rows
            ]
        ),
        "referenced_audio_files": len(audio_refs),
        "wav_formats": dict(formats),
        "latest_audio_duration_seconds": distribution(
            [durations[a] for a in latest_audio if a in durations]
        ),
        "all_referenced_audio_duration_seconds": distribution(list(durations.values())),
        "per_sample_all_user_audio_seconds": distribution(sample_audio_seconds),
        "missing_audio": missing_audio,
        "audio_header_errors": audio_errors,
        "jsonl_sha256": hashlib.sha256(
            (folder / f"{split}.jsonl").read_bytes()
        ).hexdigest(),
        "catalog_sha256": hashlib.sha256(
            (folder / f"{split}_tools_catalog.json").read_bytes()
        ).hexdigest(),
    }
    if split == "train":
        calls = [r["label"]["tool_calls"] for r in rows]
        flat = [c for cs in calls for c in cs]
        normalized = collections.Counter(
            " ".join(unicodedata.normalize("NFC", r["audio_text"]).lower().split())
            for r in rows
        )
        result["labels"] = {
            "empty_call_samples": sum(not cs for cs in calls),
            "samples_with_ask_missing_info": sum(
                any(c["name"] == "sys.ask_missing_info" for c in cs) for cs in calls
            ),
            "ask_with_other_calls": sum(
                any(c["name"] == "sys.ask_missing_info" for c in cs)
                and any(c["name"] != "sys.ask_missing_info" for c in cs)
                for cs in calls
            ),
            "samples_with_write": sum(
                any(tools.get(c["name"], {}).get("kind") == "write" for c in cs)
                for cs in calls
            ),
            "samples_with_multiple_app_calls": sum(
                len(
                    {
                        c["name"].split(".")[0]
                        for c in cs
                        if not c["name"].startswith("sys.")
                    }
                )
                > 1
                for cs in calls
            ),
            "call_count_histogram": dict(
                sorted(collections.Counter(map(len, calls)).items())
            ),
            "call_count": distribution(list(map(len, calls))),
            "kind_histogram": dict(
                collections.Counter(
                    tools.get(c["name"], {}).get("kind", "UNKNOWN") for c in flat
                )
            ),
            "most_common_tools": collections.Counter(
                c["name"] for c in flat
            ).most_common(20),
            "distinct_used_tools": len({c["name"] for c in flat}),
            "tool_sequence_groups": len({tuple(c["name"] for c in cs) for cs in calls}),
            "unique_normalized_transcripts": len(normalized),
            "repeated_transcript_groups": sum(n > 1 for n in normalized.values()),
            "samples_in_repeated_transcript_groups": sum(
                n for n in normalized.values() if n > 1
            ),
        }
    return result, apps, tools


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    report = {
        "dataset_root": str(args.root),
        "version": (args.root / "VERSION").read_text().strip(),
    }
    report["train"], train_apps, train_tools = profile(args.root, "train")
    report["public_test"], test_apps, test_tools = profile(args.root, "public_test")
    report["catalog_comparison"] = {
        "public_apps_not_in_train": sorted(test_apps - train_apps),
        "train_apps_not_in_public": sorted(train_apps - test_apps),
        "public_tools_not_in_train": sorted(test_tools.keys() - train_tools.keys()),
        "shared_tool_parameter_schemas_changed": [
            name
            for name in sorted(train_tools.keys() & test_tools.keys())
            if train_tools[name].get("parameters") != test_tools[name].get("parameters")
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
