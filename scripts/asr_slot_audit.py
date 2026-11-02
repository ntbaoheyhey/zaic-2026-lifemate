"""Offline slot-presence heuristic for P4 filtering and later E8 diagnostics.

No model, replay, hidden state or transcript repair. A missing gold slot is
reported separately from an ASR loss. Training eligibility is conservative:
every non-fuzzy string/number target must occur in the ASR user turns.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from lifemate.data import select_rows, tools_from_catalog
from lifemate.run_io import atomic_json

DIGITS = dict(
    zip(
        ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"],
        range(10),
    )
)
DIGITS.update({"mốt": 1, "tư": 4, "lăm": 5})
SCALES = {"nghìn": 1000, "ngàn": 1000, "triệu": 1000000, "tỷ": 1000000000}
NUMBER_WORDS = (
    set(DIGITS) | set(SCALES) | {"mười", "mươi", "trăm", "linh", "lẻ", "phẩy"}
)


def small_integer(words):
    if len(words) == 1:
        if words[0] in DIGITS:
            return DIGITS[words[0]]
        if re.fullmatch(r"0|[1-9]\d*", words[0]):
            return int(words[0])
    hundreds = 0
    if len(words) >= 2 and words[0] in DIGITS and words[1] == "trăm":
        hundreds = DIGITS[words[0]] * 100
        words = words[2:]
        if not words:
            return hundreds
        if words[0] in {"linh", "lẻ"}:
            return (
                hundreds + DIGITS[words[1]]
                if len(words) == 2 and words[1] in DIGITS
                else None
            )
    if words == ["mười"]:
        return hundreds + 10
    if len(words) == 2 and words[0] == "mười" and words[1] in DIGITS:
        return hundreds + 10 + DIGITS[words[1]]
    if len(words) in {2, 3} and DIGITS.get(words[0], 0) >= 2 and words[1] == "mươi":
        unit = 0 if len(words) == 2 else DIGITS.get(words[2])
        if unit is not None:
            return hundreds + DIGITS[words[0]] * 10 + unit
    return None


def integer_words(words):
    total, chunk, previous = 0, [], float("inf")
    for word in words:
        if word not in SCALES:
            chunk.append(word)
            continue
        scale = SCALES[word]
        value = small_integer(chunk)
        if value is None or not 0 < value < 1000 or scale >= previous:
            return None
        total += value * scale
        previous, chunk = scale, []
    if not chunk:
        return total if total else None
    value = small_integer(chunk)
    if value is None or (total and value >= previous):
        return None
    return total + value


def numeric_literal(word):
    # Unambiguous 3-digit groups; a single comma otherwise denotes a decimal.
    if re.fullmatch(r"[+-]?\d{1,3}([.,]\d{3})+", word):
        word = word.replace(",", "").replace(".", "")
    elif word.count(",") == 1 and "." not in word:
        word = word.replace(",", ".")
    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", word):
        return word
    # Preserve leading-zero identifiers instead of interpreting them as quantities.
    if re.match(r"[+-]?0\d", word):
        return word
    try:
        return format(Decimal(word).normalize(), "f")
    except InvalidOperation:
        return word


def normalize_tokens(text):
    words = re.findall(
        r"[+-]?\d+(?:[.,]\d+)*|\w+", unicodedata.normalize("NFC", str(text)).casefold()
    )
    words = [numeric_literal(w) for w in words]
    out, index = [], 0
    while index < len(words):
        end = index
        while end < len(words) and (
            words[end] in NUMBER_WORDS or re.fullmatch(r"0|[1-9]\d*", words[end])
        ):
            end += 1
        if end == index:
            out.append(words[index])
            index += 1
            continue
        phrase = words[index:end]
        if phrase.count("phẩy") == 1:
            point = phrase.index("phẩy")
            whole, fractional = integer_words(phrase[:point]), phrase[point + 1 :]
            fraction = "".join(str(DIGITS[w]) if w in DIGITS else w for w in fractional)
            value = (
                f"{whole}.{fraction}"
                if whole is not None and fraction.isdigit()
                else None
            )
        else:
            value = integer_words(phrase)
        out.extend([numeric_literal(str(value))] if value is not None else phrase)
        index = end
    return out


def present(value, turns):
    needle = normalize_tokens(value)
    if not needle:
        return False
    # Never join the end of one utterance with the start of another.
    return any(
        any(
            tokens[i : i + len(needle)] == needle
            for i in range(len(tokens) - len(needle) + 1)
        )
        for tokens in map(normalize_tokens, turns)
    )


def scalar_slots(value, schema, path=()):
    if schema.get("x-match") == "fuzzy":
        return
    if isinstance(value, dict):
        for key, child in value.items():
            yield from scalar_slots(
                child, schema.get("properties", {}).get(key, {}), (*path, key)
            )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from scalar_slots(child, schema.get("items", {}), (*path, index))
    elif type(value) in {str, int, float} and str(value).strip():
        yield path, value


def audit_sample(row, catalog, transcripts):
    turns = [t for t in row.get("history", []) if t.get("role") == "user"] + [row]
    gold, predicted = [], []
    for turn in turns:
        text = transcripts.get(turn["audio"])
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing/non-string ASR transcript; no gold fallback")
        gold.append(turn["audio_text"])
        predicted.append(text)
    slots = []
    for index, call in enumerate(row["label"]["tool_calls"]):
        if call["name"] not in catalog:
            raise ValueError("Unknown gold tool schema")
        for path, value in scalar_slots(
            call.get("arguments", {}), catalog[call["name"]].get("parameters", {})
        ):
            in_gold, in_asr = present(value, gold), present(value, predicted)
            slots.append(
                {
                    "call_index": index,
                    "path": list(path),
                    "value": value,
                    "in_gold": in_gold,
                    "in_asr": in_asr,
                    "lost_by_asr": in_gold and not in_asr,
                }
            )
    return {
        "id": row["id"],
        "slots": slots,
        "eligible": all(s["in_asr"] for s in slots),
    }


def check_selection(manifest, original, partition):
    if manifest["dataset_sha256"] != original["dataset_sha256"]:
        raise ValueError("Dataset provenance mismatch")
    ids = manifest["partitions"][partition]
    source = "dev" if partition == "dev-A" else "train"
    if len(ids) != len(set(ids)) or not set(ids) <= set(original["partitions"][source]):
        raise ValueError("Selection outside allowed original partition")
    if partition in {"train", "train-heldout"} and set(
        manifest["partitions"].get("train", [])
    ) & set(manifest["partitions"].get("train-heldout", [])):
        raise ValueError("Train-heldout overlaps train")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    p.add_argument(
        "--partition", choices=["train", "train-heldout", "dev-A"], required=True
    )
    p.add_argument("--transcripts", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    args = p.parse_args()
    if args.output_dir.exists():
        raise ValueError("Output already exists; never overwrite")
    if not args.output_dir.resolve().is_relative_to(Path("outputs").resolve()):
        raise ValueError("Raw slot details must stay under local outputs/")
    check_selection(
        json.loads(args.manifest.read_text()),
        json.loads(args.original_manifest.read_text()),
        args.partition,
    )
    rows = select_rows(args.root, "train", args.manifest, args.partition)
    catalog = tools_from_catalog(args.root, "train")
    transcripts = json.loads(args.transcripts.read_text())
    counts, eligible, details = Counter(), [], []
    for row in rows:
        detail = audit_sample(row, catalog, transcripts)
        details.append(detail)
        counts["samples"] += 1
        counts["eligible_samples"] += detail["eligible"]
        counts["slots"] += len(detail["slots"])
        counts["samples_without_scalar_slots"] += not detail["slots"]
        for slot in detail["slots"]:
            counts["gold_present_slots"] += slot["in_gold"]
            counts["gold_absent_slots"] += not slot["in_gold"]
            counts["asr_absent_slots"] += not slot["in_asr"]
            counts["lost_by_asr_slots"] += slot["lost_by_asr"]
        if detail["eligible"]:
            eligible.append(row["id"])
    report = {
        "kind": "Offline slot-presence heuristic, not model score or causal attribution",
        "partition": args.partition,
        "counts": dict(counts),
        "lost_fraction_of_gold_present": counts["lost_by_asr_slots"]
        / counts["gold_present_slots"]
        if counts["gold_present_slots"]
        else None,
        "filter": "All non-fuzzy scalar targets present in ASR user turns; gold-absent slots remain conservative exclusions",
        "limitations": "Basic Vietnamese integer/decimal normalization only; no relative date/time resolution, colloquial money expansion, semantic enums, inferred/read-result IDs or unit conversion. Gold-absent does not establish ASR loss.",
        "sha256": {
            str(path): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [
                Path(__file__),
                args.manifest,
                args.original_manifest,
                args.transcripts,
            ]
        },
    }
    args.output_dir.mkdir(parents=True, exist_ok=False)
    with (args.output_dir / "details.jsonl").open("x") as out:
        for detail in details:
            out.write(json.dumps(detail, ensure_ascii=False) + "\n")
    atomic_json(
        args.output_dir / "eligible.json",
        {"partition": args.partition, "ids": eligible},
    )
    atomic_json(args.output_dir / "summary.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
