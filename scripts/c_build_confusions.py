"""Crossfit TRAIN clips only, syllable edit alignment with weighted short spans."""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path


def fold(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
        if not unicodedata.combining(c)
    )


def align(reference, hypothesis):
    a, b = reference, hypothesis
    dp = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(
                min(
                    row[-1] + 1,
                    dp[-1][j] + 1,
                    dp[-1][j - 1] + (x.casefold() != y.casefold()),
                )
            )
        dp.append(row)
    i, j = len(a), len(b)
    result = []
    while i or j:
        if (
            i
            and j
            and dp[i][j]
            == dp[i - 1][j - 1] + (a[i - 1].casefold() != b[j - 1].casefold())
        ):
            if a[i - 1].casefold() != b[j - 1].casefold():
                result.append(
                    (a[i - 1], b[j - 1], a[i - 2].casefold() if i > 1 else "", i - 1)
                )
            i, j = i - 1, j - 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            result.append((a[i - 1], "", a[i - 2].casefold() if i > 1 else "", i - 1))
            i -= 1
        else:
            result.append(("", b[j - 1], a[i - 1].casefold() if i else "", i))
            j -= 1
    return result


NUMBERS = {
        "không",
        "một",
        "mốt",
        "hai",
        "ba",
        "bốn",
        "tư",
        "năm",
        "lăm",
        "sáu",
        "bảy",
        "tám",
        "chín",
        "mười",
        "mươi",
        "trăm",
        "nghìn",
        "ngàn",
        "triệu",
        "tỷ",
    }


def category(a, b, position):
    if not a:
        return "insertions"
    if not b:
        return "deletions"
    if any(c.isdigit() for c in a + b) or a.lower() in NUMBERS or b.lower() in NUMBERS:
        return "numbers"
    if fold(a) == fold(b):
        return "tone_diacritic"
    if (position > 0 and a[:1].isupper()) or any(c in a.lower() for c in "fjwz"):
        return "names_english"
    return "consonant_other_syllable"


def build(gold_path, hyp_path, handoff, output):
    ready = json.loads(handoff.read_text())["crossfit_transcripts_wpm"]
    assert (
        ready["status"] == "READY" and ready["train_only"] and ready["source_disjoint"]
    )
    sha = hashlib.sha256(hyp_path.read_bytes()).hexdigest()
    assert sha == ready["transcripts_sha256"]
    gold = {r["clip"]: r for r in map(json.loads, gold_path.read_text().splitlines())}
    hyp = list(map(json.loads, hyp_path.read_text().splitlines()))
    assert len(hyp) == len(gold) == 5036 and len({r["clip"] for r in hyp}) == 5036
    counts, totals, occurrences = Counter(), Counter(), Counter()
    for row in hyp:
        ref = gold[row["clip"]]
        assert (
            row["source_id"] == ref["source_id"]
            and row["source_id"].startswith("train_")
            and row["turn"] == ref["turn"]
            and row["fold"] == ref["fold"]
        )
        a, b = re.findall(r"\w+", ref["text"]), re.findall(r"\w+", row["text"])
        occurrences.update(x.casefold() for x in a)
        for x, y, context, pos in align(a, b):
            cat = category(x, y, pos)
            counts[(x.casefold(), y.casefold(), context if not x else "", cat)] += 1
            totals[cat] += 1
    patterns = [
        {
            "from": a,
            "to": b,
            "left_context": context,
            "category": cat,
            "count": n,
            "weight": n,
            "empirical_rate": n / max(1, occurrences[a or context]),
        }
        for (a, b, context, cat), n in counts.most_common(2000)
    ]
    result = {
        "version": 1,
        "source": "W-PM source-disjoint train crossfit",
        "clips": 5036,
        "transcripts_sha256": sha,
        "gold_sha256": hashlib.sha256(gold_path.read_bytes()).hexdigest(),
        "cer_reference": ready["cer"],
        "syllable_error_counts": dict(totals),
        "patterns": patterns,
        "classification_note": "Names/English and consonant/other labels are heuristics. Insertions condition on the preceding train syllable. No full transcripts, sample IDs or audio are included.",
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "clips": 5036,
                "patterns": len(patterns),
                "counts": dict(totals),
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--gold", type=Path, required=True)
    p.add_argument("--transcripts", type=Path, required=True)
    p.add_argument("--handoff", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    build(args.gold, args.transcripts, args.handoff, args.output)
