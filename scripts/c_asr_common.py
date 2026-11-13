"""Lane C offline diagnostics. No model, shipping code or public-derived lexicon."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from asr_slot_audit import DIGITS, NUMBER_WORDS, normalize_tokens

from lifemate.asr import normalized_text

CLASSES = {
    "E1": "proper/foreign name",
    "E2": "number/time/date/money/code",
    "E3": "keyword/domain word",
    "E4": "English/brand",
    "E5": "dialect",
    "E6": "short deletion",
    "E7": "insertion/hallucination",
    "E8": "empty/truncated",
    "E9": "spacing/punctuation/case only",
}


def read_jsonl(path):
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for value in obj.values():
            yield from strings(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from strings(value)


def words(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text))


def load_transcripts(path):
    result = {}
    for row in read_jsonl(path):
        parts = row.get("asr_segments", [row])
        for part in parts:
            clip = part.get("clip", part.get("audio"))
            if clip is None or not isinstance(part.get("text"), str):
                raise ValueError("Invalid transcript schema")
            if clip in result:
                raise ValueError("Duplicate transcript clip")
            result[clip] = part["text"]
    return result


def align(a, b):
    """Minimum Levenshtein alignment, coalesced opcodes; exact matches tie first."""
    if a == b:
        return [("equal", 0, len(a), 0, len(b))] if a else []
    matrix = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(
                min(matrix[-1][j] + 1, row[-1] + 1, matrix[-1][j - 1] + (x != y))
            )
        matrix.append(row)
    i, j, back = len(a), len(b), []
    while i or j:
        if i and j and matrix[i][j] == matrix[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            back.append(
                ("equal" if a[i - 1] == b[j - 1] else "replace", i - 1, i, j - 1, j)
            )
            i, j = i - 1, j - 1
        elif i and matrix[i][j] == matrix[i - 1][j] + 1:
            back.append(("delete", i - 1, i, j, j))
            i -= 1
        else:
            back.append(("insert", i, i, j - 1, j))
            j -= 1
    result = []
    for op, i, ie, j, je in reversed(back):
        if result and result[-1][0] == op:
            old = result[-1]
            result[-1] = (op, old[1], ie, old[3], je)
        else:
            result.append((op, i, ie, j, je))
    return result


def distance(a, b):
    return sum(max(ie - i, je - j) for op, i, ie, j, je in align(a, b) if op != "equal")


def lexicons(train_rows, catalog_paths):
    text = "\n".join(
        t.get("audio_text", "") for r in train_rows for t in [*r.get("history", []), r]
    )
    train_vocab = set(normalized_text(text).split())
    catalog = [json.loads(Path(p).read_text()) for p in catalog_paths]
    spec_vocab = set(
        normalized_text(" ".join(s for c in catalog for s in strings(c))).split()
    )
    # These categories are filtered against observed TRAIN words; no public text is consulted.
    dialect = {
        "nghen",
        "hổng",
        "dùm",
        "mô",
        "ni",
        "rứa",
        "tê",
        "nớ",
        "dzậy",
        "bển",
        "bữa",
        "hen",
        "nghẹ",
    } & train_vocab
    english = set()
    for c in catalog:
        for app in c.get("apps", []):
            english.update(re.findall(r"[a-z]+", app.get("id", "")))
            for tool in app.get("tools", []):
                for val in strings(tool.get("parameters", {})):
                    if re.fullmatch(r"[a-zA-Z][a-zA-Z_-]{2,}", val):
                        english.update(re.findall(r"[a-z]+", val.lower()))
    return {
        "train": train_vocab,
        "spec": spec_vocab,
        "dialect": dialect,
        "english": english,
    }


def class_of(ref, hyp, op, lex, *, at_start=False, empty=False):
    if empty:
        return "E8"
    if op == "insert":
        return "E7"
    toks = words(ref)
    low = [w.casefold() for w in toks]
    if any(
        any(c.isdigit() for c in w) or w in NUMBER_WORDS - {"không", "năm", "ba", "tư"}
        for w in low
    ):
        return "E2"
    if any(w in lex["dialect"] for w in low):
        return "E5"
    if any(
        w.isascii()
        and (
            (len(w) >= 5 and w.lower() in lex["english"])
            or any(c.isupper() for c in w[1:])
        )
        for w in toks
    ):
        return "E4"
    if any(w[:1].isupper() for w in toks[1 if at_start else 0 :]):
        return "E1"
    if op == "delete" and len(toks) <= 2:
        return "E6"
    return "E3"


def spans(ref, hyp, lex):
    a, b = words(ref), words(hyp)
    ops = align([w.casefold() for w in a], [w.casefold() for w in b])
    result = []
    for op, i, ie, j, je in ops:
        if op == "equal":
            continue
        left, right = " ".join(a[i:ie]), " ".join(b[j:je])
        result.append(
            {
                "op": op,
                "ref_range": [i, ie],
                "hyp_range": [j, je],
                "ref": left,
                "hyp": right,
                "class": class_of(left, right, op, lex, at_start=i == 0, empty=not b),
            }
        )
    if not result and ref != hyp:
        result.append(
            {
                "op": "format",
                "ref_range": [0, len(a)],
                "hyp_range": [0, len(b)],
                "ref": "",
                "hyp": "",
                "class": "E9",
            }
        )
    return result


def canonical_tokens(text):
    """Evaluation normalization: punctuation, numeric quantities, times and digit codes.

    This is a metric, never a production correction table. Negative words are
    preserved unless explicitly inside a numeric sequence. ISO inferred dates
    are intentionally not reduced to isolated day/month numbers.
    """
    text = unicodedata.normalize("NFC", str(text)).casefold()
    text = re.sub(r"(?<=\d)[h:](?=\d)", " giờ ", text)
    text = re.sub(
        r"\b(\d{1,2}) giờ (\d{1,2})(?: phút)?\b",
        lambda m: f"{int(m[1])} giờ {int(m[2])} phút",
        text,
    )
    text = re.sub(r"\b(\d+)k\b", lambda m: str(int(m[1]) * 1000), text)
    # Protect a standalone negation and the year noun from numeric parsing.
    text = re.sub(
        r"\bkhông\b(?!\s+(?:" + "|".join(sorted(set(DIGITS) | {"trăm"})) + r")\b)",
        "negationword",
        text,
    )
    tokens = normalize_tokens(text)
    tokens = ["không" if t == "negationword" else t for t in tokens]
    # Spoken digit sequences preserve leading zeroes; do not join quantity phrases.
    out, i = [], 0
    while i < len(tokens):
        end = i
        while end < len(tokens) and tokens[end] in DIGITS:
            end += 1
        if end - i >= 3:
            out.append("".join(str(DIGITS[t]) for t in tokens[i:end]))
            i = end
        else:
            out.append(tokens[i])
            i += 1
    return out


def token_occurrences(value, text):
    a, b = canonical_tokens(value), canonical_tokens(text)
    return [i for i in range(len(b) - len(a) + 1) if a and b[i : i + len(a)] == a]


def scalars(value, path=()):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from scalars(v, (*path, k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from scalars(v, (*path, i))
    elif type(value) in {str, int, float} and str(value).strip():
        yield path, value


def slot_inventory(row, ref, lex):
    result = []
    for ci, call in enumerate(row.get("label", {}).get("tool_calls", [])):
        for path, value in scalars(call.get("arguments", {})):
            if token_occurrences(value, ref):
                cls = class_of(str(value), "", "replace", lex)
                if cls not in {"E1", "E2", "E4"}:
                    cls = "E3"
                result.append(
                    {
                        "call_index": ci,
                        "tool": call["name"],
                        "path": list(path),
                        "value": value,
                        "class": cls,
                    }
                )
    return result


def broken_slots(inventory, hyp):
    return [s for s in inventory if not token_occurrences(s["value"], hyp)]


def span_oracle(ref, a, b):
    """Gold-aligned word-span upper bound, not an executable ROVER decoder."""
    r = normalized_text(ref).split()

    def buckets(text):
        h = normalized_text(text).split()
        bins = [[] for _ in r]
        ins = [[] for _ in range(len(r) + 1)]
        for op, i, ie, j, je in align(r, h):
            if op == "insert":
                ins[i].extend(h[j:je])
            elif op in {"equal", "replace"}:
                for ri, hi in zip(range(i, ie), range(j, je), strict=True):
                    bins[ri] = [h[hi]]
        return bins, ins

    aa, ai = buckets(a)
    bb, bi = buckets(b)
    out = []
    for i, token in enumerate(r):
        out.extend(min([ai[i], bi[i]], key=lambda x: len(" ".join(x))))
        out.extend(min([aa[i], bb[i]], key=lambda x: distance(token, " ".join(x))))
    out.extend(min([ai[-1], bi[-1]], key=lambda x: len(" ".join(x))))
    return " ".join(out)


def confusion_bins(reference, first, second):
    """Gold-anchored two-hypothesis network; each branch is observed, never gold."""

    def project(hyp):
        bins = [[] for _ in reference]
        insertions = [[] for _ in range(len(reference) + 1)]
        for op, i, ie, j, je in align(reference, hyp):
            if op == "insert":
                insertions[i].extend(hyp[j:je])
            elif op in {"equal", "replace"}:
                for ri, hi in zip(range(i, ie), range(j, je), strict=True):
                    bins[ri] = [hyp[hi]]
        return bins, insertions

    aa, ai = project(first)
    bb, bi = project(second)
    out = []
    for i in range(len(reference)):
        out.extend([[ai[i], bi[i]], [aa[i], bb[i]]])
    out.append([ai[-1], bi[-1]])
    return out


def lattice_cer_errors(ref, first, second):
    """Exact minimum character edit distance through a gold-anchored word network."""
    target = normalized_text(ref)
    network = confusion_bins(
        target.split(), normalized_text(first).split(), normalized_text(second).split()
    )
    target_with_space = target + " " if target else ""
    previous = list(range(len(target_with_space) + 1))
    empty_path = True
    for options in network:
        empty_path &= any(not x for x in options)
        branches = []
        for tokens in {tuple(x) for x in options}:
            row = previous[:]
            chunk = " ".join(tokens) + " " if tokens else ""
            for char in chunk:
                new = [row[0] + 1]
                for i, r in enumerate(target_with_space, 1):
                    new.append(min(row[i] + 1, new[-1] + 1, row[i - 1] + (r != char)))
                row = new
            branches.append(row)
        previous = [min(values) for values in zip(*branches, strict=True)]
    best = previous[-1]
    return min(best, len(target)) if empty_path else best


def lattice_has_slot(value, ref, first, second):
    """Exact substring reachability per normalized slot; slots choose independently."""
    needle = canonical_tokens(value)
    if not needle:
        return False
    network = confusion_bins(
        canonical_tokens(ref), canonical_tokens(first), canonical_tokens(second)
    )
    states = {0}
    for options in network:
        following = set()
        for initial in states:
            for tokens in options:
                state = initial
                for token in tokens:
                    suffix = needle[:state] + [token]
                    state = max(
                        k
                        for k in range(min(len(needle), len(suffix)) + 1)
                        if k == 0 or suffix[-k:] == needle[:k]
                    )
                    if state == len(needle):
                        return True
                following.add(state)
        states = following
    return False
