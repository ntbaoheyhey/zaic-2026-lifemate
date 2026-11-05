"""R4 deterministic text-only train augmentation, accepted only after real replay.

Entity aliases and explicit numeric literals are replaced consistently. Small
clock shifts apply only to requests expressed entirely as relative minutes.
No external model, TTS, heldout supervision, or original-data mutation.
"""

from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from lifemate.data import load_runtime, make_input, read_jsonl
from lifemate.run_io import atomic_json, timestamp

ENTITY_KEYS = {"name", "title", "room", "artist", "subject"}
NUMBER_KEYS = {
    "amount",
    "quantity",
    "value",
    "count",
    "temperature",
    "brightness",
    "volume",
}
SUFFIXES = ["An", "Bình", "Chi", "Dũng"]
NUMBER = re.compile(r"(?<![\w:./-])\d{1,7}(?![\w:./-])")
ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:[+-]\d{2}:\d{2}|Z)?\b")
CLOCK = re.compile(r"(?<![\wT:+-])\d{2}:\d{2}(?![:\w])")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scalar_fields(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from scalar_fields(child)
            else:
                yield key, child
    elif isinstance(value, list):
        for child in value:
            yield from scalar_fields(child)


def user_text(row):
    return " ".join(
        [
            row["audio_text"],
            *[t["audio_text"] for t in row.get("history", []) if t["role"] == "user"],
        ]
    )


def time_shift_allowed(row, initial, minutes):
    text = user_text(row).casefold()
    # Refuse calendar/daypart/hour anchors whose semantics a shift could alter.
    if not re.search(r"(?:sau|nữa).*phút|phút.*nữa", text) or re.search(
        r"ngày|tháng|tuần|thứ|sáng|trưa|chiều|tối|đêm|hôm|mai|qua|mốt|giờ|\d+:\d+|\d+/\d+",
        text,
    ):
        return False
    for _, value in scalar_fields([row, initial]):
        if not isinstance(value, str):
            continue
        for match in ISO.finditer(value):
            old = datetime.fromisoformat(match.group().replace("Z", "+00:00"))
            if (old + timedelta(minutes=minutes)).date() != old.date():
                return False
        for match in CLOCK.finditer(value):
            old = datetime.strptime(match.group(), "%H:%M")
            if (old + timedelta(minutes=minutes)).date() != old.date():
                return False
    return True


def build_mapping(row, initial, variant):
    entities = {}
    # A call's `name` is a protocol identifier, never an entity alias.
    content = [
        {k: v for k, v in initial.items() if k != "_meta"},
        *[c.get("arguments", {}) for c in row["label"]["tool_calls"]],
    ]
    for key, value in scalar_fields(content):
        if (
            key in ENTITY_KEYS
            and isinstance(value, str)
            and 2 <= len(value) <= 80
            and re.search(r"[^\W\d_]", value)
            and not re.search(r"[<>\n]|https?://|\d{4}-\d{2}-\d{2}", value)
        ):
            entities.setdefault(value.casefold(), value + " " + SUFFIXES[variant])
    text = user_text(row)
    literals = {int(m.group()) for m in NUMBER.finditer(text)}
    numbers = {}
    # Explicit literals only: never guess how a spoken number should be rewritten.
    if variant in {0, 2} and not re.search(
        r"giờ|phút|ngày|tháng|tuần|thứ|hôm|mai|qua|mốt|\d+[:/]\d+|"
        r"\bnếu\b|\bkhi\b|\btrên\b|\bdưới\b|\bhơn\b|\bchưa\b|so với|ít nhất|tối đa",
        text.casefold(),
    ):
        for call in row["label"]["tool_calls"]:
            for key, value in call.get("arguments", {}).items():
                if (
                    key in NUMBER_KEYS
                    and type(value) is int
                    and 2 <= value <= 999999
                    and value in literals
                    and sum(int(m.group()) == value for m in NUMBER.finditer(text)) == 1
                ):
                    if key == "temperature":
                        target = value + (1 if variant == 0 else -1)
                        if 16 <= target <= 30:
                            numbers[value] = target
                    elif key in {"brightness", "volume"}:
                        target = value + (10 if variant == 0 else -10)
                        if 0 <= target <= 100:
                            numbers[value] = target
                    else:
                        numbers[value] = value * (2 if variant == 0 else 3)
    shift = (variant + 1) * 5 if variant in {1, 3} else 0
    if shift and not time_shift_allowed(row, initial, shift):
        shift = 0
    return entities, numbers, shift


def entity_regex(entities):
    return (
        re.compile(
            r"(?<!\w)(?:"
            + "|".join(
                re.escape(s) for s in sorted(entities, key=lambda s: (-len(s), s))
            )
            + r")(?!\w)",
            re.IGNORECASE,
        )
        if entities
        else None
    )


def grounded_entities(entities, baseline):
    """Do not invent an alias in a call before the model can observe it.

    A replayable title can be inferred/paraphrased from the request rather than
    quoted there. Renaming that label alone would give an unchanged prompt a
    fabricated target. Read results can supply grounding, but only to later
    calls. Recheck after removing a longer alias that shadowed a shorter one.
    """
    kept = dict(entities)
    while kept:
        pattern = entity_regex(kept)
        change = transformer(kept, {}, 0)
        item = copy.deepcopy(baseline["item"])
        apps = item.get("context", {}).get("installed_apps")
        if apps is not None:
            item["context"]["installed_apps"] = list(apps)
        evidence = [v for _, v in scalar_fields(change(item)) if isinstance(v, str)]
        unsupported = set()
        for step in baseline["steps"]:
            for key, value in scalar_fields(step["action"].get("arguments", {})):
                if not isinstance(value, str) or key == "id" or key.endswith("_id"):
                    continue
                for match in pattern.finditer(value):
                    source = match.group().casefold()
                    alias = re.compile(
                        r"(?<!\w)" + re.escape(kept[source]) + r"(?!\w)",
                        re.IGNORECASE,
                    )
                    if not any(alias.search(text) for text in evidence):
                        unsupported.add(source)
            evidence.extend(
                v
                for _, v in scalar_fields(change(step["result"]))
                if isinstance(v, str)
            )
        if not unsupported:
            break
        kept = {k: v for k, v in kept.items() if k not in unsupported}
    return kept, sorted(entities.keys() - kept.keys())


def transformer(entities, numbers, shift_minutes):
    # A single regex substitution prevents replacement chains/collisions.
    entity_pattern = entity_regex(entities)

    def text(value):
        if entity_pattern:
            value = entity_pattern.sub(lambda m: entities[m.group().casefold()], value)
        if numbers:
            value = NUMBER.sub(
                lambda m: (
                    str(numbers.get(int(m.group()), int(m.group())))
                    if int(m.group()) in numbers
                    else m.group()
                ),
                value,
            )
        if shift_minutes:

            def iso_replace(match):
                old = match.group()
                parsed = datetime.fromisoformat(old.replace("Z", "+00:00"))
                new = (parsed + timedelta(minutes=shift_minutes)).isoformat(
                    timespec="seconds"
                    if re.search(r"T\d{2}:\d{2}:\d{2}", old)
                    else "minutes"
                )
                return new.replace("+00:00", "Z") if old.endswith("Z") else new

            value = ISO.sub(iso_replace, value)
            value = CLOCK.sub(
                lambda m: (
                    datetime.strptime(m.group(), "%H:%M")
                    + timedelta(minutes=shift_minutes)
                ).strftime("%H:%M"),
                value,
            )
        return value

    def transform(value, key=None):
        if isinstance(value, dict):
            return {
                k: v if k == "name" and "arguments" in value else transform(v, k)
                for k, v in value.items()
            }
        if isinstance(value, list):
            if key == "tools":
                return list(value)
            return [transform(v, key) for v in value]
        if isinstance(value, str):
            # Stable protocol/catalog/audio/sample references are not entity text.
            if key in {"audio", "id", "role", "tool_name", "timezone"} or (
                key and key.endswith("_id")
            ):
                return value
            return text(value)
        if type(value) is int and key in NUMBER_KEYS:
            return numbers.get(value, value)
        return value

    return transform


def replay(row, initial, runtime, root):
    sid = row["id"]
    path = root / "train/train_environment" / sid / "state.json"
    atomic_json(path, initial)
    env = runtime.ToolEnv("train", sid, root=root)
    expected = copy.deepcopy(env.get_state())
    expected.update(copy.deepcopy(row["label"]["final_state"]))
    steps = []
    for call in row["label"]["tool_calls"]:
        result = env.call(call["name"], call.get("arguments", {}))
        if result.get("ok") is False:
            return None, "replay_rejection"
        steps.append({"action": call, "result": result})
    if env.get_tool_calls() != row["label"]["tool_calls"]:
        return None, "actual_calls_mismatch"
    if env.get_state_hash() != runtime.state_hash(expected):
        return None, "target_state_hash_mismatch"
    return {
        "id": sid,
        "item": make_input(row, "train"),
        "steps": steps,
        "replay_hash": env.get_state_hash(),
    }, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Use a fresh relative output directory")
    paths = [
        Path(p)
        for p in [
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
        ]
    ]
    original, prepared, heldout = [json.loads(p.read_text()) for p in paths]
    allowed = set(prepared["partitions"]["train"]) - set(heldout["ids"])
    if (
        allowed & set(prepared["partitions"]["train-heldout"])
        or not allowed <= set(original["partitions"]["train"])
        or original["dataset_sha256"] != digest(args.root / "train/train.jsonl")
    ):
        raise ValueError("Train-only source provenance failed")
    rows = [
        r for r in read_jsonl(args.root / "train/train.jsonl") if r["id"] in allowed
    ]
    rows.sort(key=lambda r: hashlib.sha256(f"R11-R4:{r['id']}".encode()).digest())
    if args.limit:
        rows = rows[: args.limit]
    target_root = args.output / "data"
    (target_root / "train").mkdir(parents=True)
    (target_root / "train/train_tools_catalog.json").write_bytes(
        (args.root / "train/train_tools_catalog.json").read_bytes()
    )
    runtime = load_runtime(args.root, "train")
    counts, transforms = collections.Counter(), collections.Counter()
    source_counts = collections.Counter()
    seen = set()
    with (
        (args.output / "trajectories.jsonl").open("x") as trajectories,
        (target_root / "train/train.jsonl").open("x") as train,
        (args.output / "lineage.jsonl").open("x") as lineage,
    ):
        for row in rows:
            sid = row["id"]
            initial = json.loads(
                (args.root / "train/train_environment" / sid / "state.json").read_text()
            )
            baseline, error = replay(row, initial, runtime, target_root)
            if error:
                counts["source_" + error] += 1
                continue
            for variant in range(4):
                entities, numbers, shift = build_mapping(row, initial, variant)
                entities, removed = grounded_entities(entities, baseline)
                counts["unsupported_aliases_removed"] += len(removed)
                counts["variants_with_unsupported_aliases"] += bool(removed)
                transform = transformer(entities, numbers, shift)
                changed, changed_initial = transform(row), transform(initial)
                changed["id"] = f"{sid}_r4_{variant + 1}"
                result, error = replay(changed, changed_initial, runtime, target_root)
                if error:
                    counts[error] += 1
                    continue
                signature = hashlib.sha256(
                    json.dumps(
                        {"item": result["item"], "steps": result["steps"]},
                        sort_keys=True,
                        ensure_ascii=False,
                    ).encode()
                ).hexdigest()
                # Reject exact text/observation duplicates, even if hidden environment changed.
                if signature in seen:
                    counts["duplicate_render_input"] += 1
                    continue
                if (
                    result["item"] == baseline["item"]
                    and result["steps"] == baseline["steps"]
                ):
                    counts["unchanged_visible_trajectory"] += 1
                    continue
                seen.add(signature)
                result.update(
                    source_id=sid,
                    augmentation="entity-numeric-relative-time",
                    text_only=True,
                )
                trajectories.write(json.dumps(result, ensure_ascii=False) + "\n")
                train.write(json.dumps(changed, ensure_ascii=False) + "\n")
                lineage.write(
                    json.dumps(
                        {
                            "id": changed["id"],
                            "source_id": sid,
                            "variant": variant + 1,
                            "entities": entities,
                            "unsupported_aliases_removed": removed,
                            "numbers": numbers,
                            "shift_minutes": shift,
                            "signature": signature,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                counts["accepted"] += 1
                counts["accepted_empty"] += not bool(result["steps"])
                source_counts[sid] += 1
                transforms["entity"] += bool(entities)
                transforms["number"] += bool(numbers)
                transforms["relative_time"] += bool(shift)
    report = {
        "run": args.output.name,
        "time": timestamp(),
        "source_samples": len(rows),
        "source_no_call": sum(not r["label"]["tool_calls"] for r in rows),
        "attempts": len(rows) * 4,
        "counts": dict(counts),
        "accepted_transforms": dict(transforms),
        "sources_augmented": len(source_counts),
        "new_per_source": counts["accepted"] / len(rows),
        "total_with_original_multiplier": 1 + counts["accepted"] / len(rows),
        "source_coverage": dict(collections.Counter(source_counts.values())),
        "input_sha256": {
            str(p): digest(p) for p in [*paths, Path("scripts/r11_augment_entities.py")]
        },
        "files_sha256": {
            str(p): digest(p)
            for p in [
                args.output / "trajectories.jsonl",
                args.output / "lineage.jsonl",
                target_root / "train/train.jsonl",
            ]
        },
        "limits": "Text-only; no TTS, no new audio. Actual ToolEnv replay/hash match is necessary, not a proof of linguistic naturalness. Whole-value entity aliases are deterministic; number changes require visible digits; clock shifts refuse absolute anchors/day crossing. Balance empty-source ratio during SFT; do not upload labels/final_state.",
        "alias_grounding": "Changed call aliases must be visible in the transformed input or earlier observations; never use the current/future result or hidden environment as evidence.",
    }
    atomic_json(args.output / "report.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
