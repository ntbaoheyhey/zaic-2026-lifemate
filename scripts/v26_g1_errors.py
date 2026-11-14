"""Extract G1 syllable errors exclusively from pinned train cross-fit speech."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from lifemate.asr import edit_distance
from lifemate.run_io import atomic_json

MEANING_WORDS = {
    "thêm",
    "tạo",
    "sửa",
    "xóa",
    "xoá",
    "hủy",
    "huỷ",
    "đặt",
    "mua",
    "bán",
    "gửi",
    "nhắn",
    "gọi",
    "chuyển",
    "dời",
    "đổi",
    "tìm",
    "mở",
    "đóng",
    "bật",
    "tắt",
    "lưu",
    "nhắc",
    "trả",
    "thanh",
    "toán",
    "đăng",
    "ký",
    "giữ",
    "giảm",
    "tăng",
    "nếu",
    "không",
    "thì",
    "khi",
    "chỉ",
    "trừ",
    "hoặc",
    "và",
    "trước",
    "sau",
    "hơn",
    "dưới",
    "trên",
    "ít",
    "nhiều",
    "một",
    "hai",
    "ba",
    "bốn",
    "tư",
    "năm",
    "sáu",
    "bảy",
    "tám",
    "chín",
    "mười",
    "trăm",
    "nghìn",
    "ngàn",
    "triệu",
    "nửa",
    "đôi",
    "cả",
    "tất",
    "mỗi",
    "hết",
}
NUMBER_WORDS = dict(
    zip(
        [
            "không",
            "một",
            "hai",
            "ba",
            "bốn",
            "năm",
            "sáu",
            "bảy",
            "tám",
            "chín",
            "mười",
        ],
        map(str, range(11)),
    )
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def syllables(text):
    text = unicodedata.normalize("NFC", text)
    return text, [
        (m.group().casefold(), m.start(), m.end()) for m in re.finditer(r"\w+", text)
    ]


def align(gold, asr, boundaries=()):
    """Minimum-edit syllable alignment, with deterministic substitution ties."""
    n, m = len(gold), len(asr)
    costs = [list(range(m + 1))]
    for i, left in enumerate(gold, 1):
        row = [i]
        for j, right in enumerate(asr, 1):
            row.append(
                min(
                    costs[i - 1][j] + 1,
                    row[j - 1] + 1,
                    costs[i - 1][j - 1] + (left != right),
                )
            )
        costs.append(row)
    operations, i, j = [], n, m
    while i or j:
        if i and j and costs[i][j] == costs[i - 1][j - 1] + (gold[i - 1] != asr[j - 1]):
            op = "equal" if gold[i - 1] == asr[j - 1] else "substitution"
            operations.append((op, i - 1, i, j - 1, j))
            i, j = i - 1, j - 1
        elif i and costs[i][j] == costs[i - 1][j] + 1:
            operations.append(("deletion", i - 1, i, j, j))
            i -= 1
        else:
            operations.append(("insertion", i, i, j - 1, j))
            j -= 1
    groups, current = [], []
    for step in reversed(operations):
        if current and step[1] in boundaries and step[1] != current[0][1]:
            groups.append(current)
            current = []
        if step[0] == "equal":
            if current:
                groups.append(current)
                current = []
        else:
            current.append(step)
    if current:
        groups.append(current)
    return [
        {
            "operation": group[0][0] if len({s[0] for s in group}) == 1 else "mixed",
            "gold_tokens": [group[0][1], group[-1][2]],
            "asr_tokens": [group[0][3], group[-1][4]],
        }
        for group in groups
    ]


def string_arguments(value, prefix=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from string_arguments(child, prefix + "." + str(key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from string_arguments(child, prefix + "." + str(index))
    elif isinstance(value, str) and value.strip():
        yield prefix.lstrip("."), value


def argument_mentions(tokens, calls):
    mentions = []
    for index, call in enumerate(calls):
        for field, value in string_arguments(call.get("arguments", {})):
            value_tokens = [t[0] for t in syllables(value)[1]]
            for start in range(len(tokens) - len(value_tokens) + 1):
                if (
                    value_tokens
                    and tokens[start : start + len(value_tokens)] == value_tokens
                ):
                    mentions.append(
                        {
                            "call_index": index,
                            "tool": call["name"],
                            "field": field,
                            "value": value,
                            "tokens": [start, start + len(value_tokens)],
                        }
                    )
    return mentions


def span_text(text, tokens, start, end):
    left = tokens[start][1] if start < len(tokens) else len(text)
    right = tokens[end - 1][2] if end > start else left
    return text[left:right], [left, right]


def extract(gold, asr, calls):
    gold, gt = syllables(gold)
    asr, at = syllables(asr)
    gv, av = [t[0] for t in gt], [t[0] for t in at]
    mentions = argument_mentions(gv, calls)
    errors = []
    boundaries = {index for mention in mentions for index in mention["tokens"]}
    for span in align(gv, av, boundaries):
        start, end = span["gold_tokens"]
        astart, aend = span["asr_tokens"]
        matches = [
            m
            for m in mentions
            if (
                start < m["tokens"][1] and end > m["tokens"][0]
                if start != end
                else m["tokens"][0] < start < m["tokens"][1]
            )
        ]
        before, after = gv[start:end], av[astart:aend]
        equivalent = [NUMBER_WORDS.get(t, t) for t in before] == [
            NUMBER_WORDS.get(t, t) for t in after
        ]
        meaning = not equivalent and any(
            t in MEANING_WORDS or t.isnumeric() for t in before + after
        )
        classes = (["entity_errors"] if matches else []) + (
            ["meaning_errors"] if meaning else []
        )
        if not classes:
            classes = ["other_errors"]
        gold_span, gold_chars = span_text(gold, gt, start, end)
        asr_span, asr_chars = span_text(asr, at, astart, aend)
        errors.append(
            {
                **span,
                "gold_span": gold_span,
                "asr_span": asr_span,
                "gold_chars": gold_chars,
                "asr_chars": asr_chars,
                "class": classes[0],
                "classes": classes,
                "number_format_equivalent": equivalent,
                "argument_matches": matches,
            }
        )
    clean_gold, clean_asr = " ".join(gv), " ".join(av)
    cer = edit_distance(clean_gold, clean_asr) / max(1, len(clean_gold))
    return errors, cer


def train_clips(rows):
    result = {}
    for row in rows:
        if not re.fullmatch(r"train_\d+", row["id"]) or "label" not in row:
            raise ValueError("Only original labelled train samples are allowed")
        turns = [
            (f"history:{i}", t)
            for i, t in enumerate(row.get("history", []))
            if t.get("role") == "user"
        ] + [("current", row)]
        for turn, item in turns:
            clip = item["audio"]
            if clip in result or not clip.startswith("audio/" + row["id"] + "/"):
                raise ValueError("Duplicate or non-train clip provenance")
            result[clip] = (row, turn, item["audio_text"])
    return result


def validate_crossfit(records, clips, pin, file_sha):
    if (
        pin.get("status") != "READY"
        or pin.get("source_disjoint") is not True
        or pin.get("fixed_epoch_without_fold_selection") is not True
        or pin.get("transcripts_sha256") != file_sha
    ):
        raise ValueError("Require a pinned source-disjoint fixed-epoch cross-fit")
    if len(records) != len(clips) or {r["clip"] for r in records} != set(clips):
        raise ValueError("Cross-fit clips must exactly cover labelled train")
    folds = {}
    for row in records:
        source = clips[row["clip"]][0]["id"]
        if row["source_id"] != source or row.get("fold") not in {0, 1}:
            raise ValueError("Invalid cross-fit source or fold")
        if not isinstance(row.get("text"), str):
            raise TypeError("Cross-fit transcript must be text")
        if source in folds and folds[source] != row["fold"]:
            raise ValueError("A source crosses held-out folds")
        folds[source] = row["fold"]
    if set(folds.values()) != {0, 1}:
        raise ValueError("Both held-out folds are required")


def read_rows(path):
    return [
        json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()
    ]


def build(root, bus, output):
    root, bus, output = map(Path, (root, bus, output))
    train_path = root / "train/train.jsonl"
    raw = read_rows(train_path)
    clips = train_clips(raw)
    b2a = json.loads((bus / "B2A.json").read_text())
    sources = [
        ("W-PM", "asr-crossfit-wpm-transcripts.jsonl", "crossfit_transcripts_wpm"),
        ("ASR2", "asr-crossfit-transcripts.jsonl", "crossfit_transcripts"),
    ]
    validated = []
    for name, filename, key in sources:
        path = bus / filename
        records = read_rows(path)
        validate_crossfit(records, clips, b2a[key], sha(path))
        validated.append((name, filename, records, sha(path)))
    output.mkdir(parents=True, exist_ok=True)
    errors_path, clips_path = output / "error-table.jsonl", output / "clip-stats.jsonl"
    if errors_path.exists() or clips_path.exists():
        raise ValueError("Preserve existing G1 data; use a fresh output directory")
    counts, classes, source_counts = Counter(), Counter(), defaultdict(Counter)
    examples = defaultdict(list)
    with errors_path.open("x") as errors_file, clips_path.open("x") as clips_file:
        for name, filename, records, file_sha in validated:
            for transcript in records:
                clip = transcript["clip"]
                row, turn, gold = clips[clip]
                errors, cer = extract(
                    gold, transcript["text"], row["label"]["tool_calls"]
                )
                identity = {
                    "clip": clip,
                    "source_id": row["id"],
                    "turn": turn,
                    "fold": transcript["fold"],
                    "asr_source": name,
                }
                clip_classes = set()
                for error in errors:
                    item = {**identity, **error}
                    errors_file.write(json.dumps(item, ensure_ascii=False) + "\n")
                    counts[error["class"]] += 1
                    classes.update(error["classes"])
                    source_counts[name].update(error["classes"])
                    clip_classes.update(error["classes"])
                    if len(examples[error["class"]]) < 4:
                        examples[error["class"]].append(item)
                clips_file.write(
                    json.dumps(
                        {
                            **identity,
                            "cer": cer,
                            "errors": len(errors),
                            "classes": sorted(clip_classes),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
    report = {
        "schema_version": 1,
        "purpose": "G1 train-only real ASR error table; no public inputs",
        "sources": len(raw),
        "unique_clips": len(clips),
        "clip_source_pairs": sum(len(r[2]) for r in validated),
        "errors": sum(counts.values()),
        "exclusive_class_counts": dict(counts),
        "overlapping_class_counts": dict(classes),
        "by_asr_source": {k: dict(v) for k, v in source_counts.items()},
        "examples": dict(examples),
        "inputs_sha256": {
            "train/train.jsonl": sha(train_path),
            **{filename: file_sha for _, filename, _, file_sha in validated},
        },
        "outputs_sha256": {p.name: sha(p) for p in (errors_path, clips_path)},
        "alignment": "Minimum Levenshtein edit distance over NFC casefold word/syllable tokens",
        "cer": "Character edit distance over casefold syllables joined by spaces",
        "entity_tag": "Overlap of an exact token-sequence string argument mention",
        "meaning_tag": "Changed verb, condition or quantity tokens; number-format equivalence excluded",
        "insertions": "Entity overlap requires insertion strictly inside an argument mention",
        "public_or_private_test_inputs": 0,
        "crossfit_source_disjoint_pins_verified": True,
        "training_launch_authorized": False,
    }
    atomic_json(output / "error-stats.json", report)
    return {k: v for k, v in report.items() if k != "examples"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--bus", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.bus, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
