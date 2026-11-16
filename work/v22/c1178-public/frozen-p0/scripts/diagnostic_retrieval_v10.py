"""Fixed BM25 nearest-train baseline with transcript/context slot transfer.

No gold target argument is used for retrieval or transfer. Labels enter only
the post-inference local evaluation and structural data analysis.
"""

import argparse
import collections
import copy
import datetime as dt
import difflib
import json
import math
import re
import statistics
import unicodedata
from pathlib import Path

from diagnose_v10 import replay, selected

from lifemate.data import load_runtime, tools_from_catalog
from lifemate.run_io import atomic_json


def tokens(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).lower())


def replacements(source, target):
    a, b = source["audio_text"].split(), target["audio_text"].split()
    out = []
    for tag, i, j, k, l in difflib.SequenceMatcher(
        None, a, b, autojunk=False
    ).get_opcodes():
        if tag == "replace" and 0 < j - i <= 5 and 0 < l - k <= 5:
            out.append((" ".join(a[i:j]), " ".join(b[k:l])))
    for key in ("user_profile", "location"):
        sa, ta = source.get("context", {}).get(key), target.get("context", {}).get(key)
        if isinstance(sa, str) and isinstance(ta, str):
            out.append((sa, ta))
        elif isinstance(sa, dict) and isinstance(ta, dict):
            out.extend(
                (v, ta[k])
                for k, v in sa.items()
                if isinstance(v, str) and isinstance(ta.get(k), str)
            )
    return sorted(out, key=lambda pair: -len(pair[0]))


def transfer(value, mapping):
    if isinstance(value, str):
        for a, b in mapping:
            value = re.sub(
                re.escape(a),
                lambda _, replacement=b: replacement,
                value,
                flags=re.IGNORECASE,
            )
        return value
    if isinstance(value, list):
        return [transfer(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: transfer(v, mapping) for k, v in value.items()}
    return value


def date_shift(value, source_time, target_time):
    if isinstance(value, dict):
        return {k: date_shift(v, source_time, target_time) for k, v in value.items()}
    if isinstance(value, list):
        return [date_shift(v, source_time, target_time) for v in value]
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d(?:T.*)?", value):
        try:
            source = dt.datetime.fromisoformat(source_time)
            target = dt.datetime.fromisoformat(target_time)
            parsed = dt.datetime.fromisoformat(value)
            if abs((parsed.date() - source.date()).days) <= 14:
                shifted = parsed + (target.date() - source.date())
                return (
                    shifted.date().isoformat()
                    if len(value) == 10
                    else shifted.isoformat()
                )
        except (ValueError, TypeError):
            pass
    return value


def structural_signature(row):
    return tuple(
        (c["name"], tuple(sorted(c.get("arguments", {}))))
        for c in row["label"]["tool_calls"]
    )


def stats(rows, catalog):
    lengths = [len(tokens(r["audio_text"])) for r in rows]
    calls = [c for r in rows for c in r["label"]["tool_calls"]]
    args = collections.Counter()
    for c in calls:
        props = catalog.get(c["name"], {}).get("parameters", {}).get("properties", {})
        for k in c.get("arguments", {}):
            spec = props.get(k, {})
            kind = (
                "entity_ref"
                if spec.get("x-ref")
                else "fuzzy_text"
                if spec.get("x-match") == "fuzzy"
                else "enum"
                if "enum" in spec
                else str(spec.get("type", "unknown"))
            )
            args[kind] += 1
    return {
        "samples": len(rows),
        "gold_empty": sum(not r["label"]["tool_calls"] for r in rows),
        "with_history": sum(bool(r.get("history")) for r in rows),
        "call_count_distribution": dict(
            sorted(
                collections.Counter(len(r["label"]["tool_calls"]) for r in rows).items()
            )
        ),
        "tools": dict(collections.Counter(c["name"] for c in calls).most_common()),
        "argument_types": dict(args),
        "request_words_mean": statistics.mean(lengths),
        "request_words_median": statistics.median(lengths),
        "request_words_max": max(lengths),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior baseline")
    train, dev = selected(args.root, "train"), selected(args.root, "dev-A")
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    corpus = [collections.Counter(tokens(r["audio_text"])) for r in train]
    df = collections.Counter(t for doc in corpus for t in doc)
    avg = statistics.mean(sum(c.values()) for c in corpus)
    records = []
    for row in dev:
        query = tokens(row["audio_text"])
        scores = []
        for index, doc in enumerate(corpus):
            score = sum(
                math.log(1 + (len(train) - df[t] + 0.5) / (df[t] + 0.5))
                * doc[t]
                * 2.5
                / (doc[t] + 1.5 * (0.25 + 0.75 * sum(doc.values()) / avg))
                for t in query
                if doc[t]
            )
            scores.append((score, -index))
        similarity, index = max(scores)
        source = train[-index]
        mapping = replacements(source, row)
        calls = transfer(copy.deepcopy(source["label"]["tool_calls"]), mapping)
        calls = date_shift(
            calls,
            source["context"].get("current_time"),
            row["context"].get("current_time"),
        )
        allowed = {
            n for app in row["context"]["installed_apps"].values() for n in app["tools"]
        } | {"sys.ask_missing_info"}
        calls = [c for c in calls if c["name"] in allowed]
        result = replay(row, calls, catalog, runtime, args.root)
        result.update(
            source_id=source["id"],
            bm25=similarity,
            mappings=mapping,
            source_request=source["audio_text"],
            target_request=row["audio_text"],
        )
        records.append(result)
    signatures = {structural_signature(r) for r in train}
    literal = {" ".join(tokens(r["audio_text"])) for r in train}
    report = {
        "method": "BM25 k1=1.5,b=.75, nearest original-train transcript, short changed transcript spans/context string transfer, relative date shift up to14days, installed-tools filter; no target gold used for prediction",
        "score": 100 * statistics.mean(r["score"] for r in records),
        "state_matches": sum(r["state_match"] for r in records),
        "records": records,
        "train": stats(train, catalog),
        "dev-A": stats(dev, catalog),
        "train-heldout": stats(selected(args.root, "train-heldout"), catalog),
        "dev_structural_template_seen": sum(
            structural_signature(r) in signatures for r in dev
        ),
        "dev_exact_normalized_transcript_seen": sum(
            " ".join(tokens(r["audio_text"])) in literal for r in dev
        ),
        "template_caveat": "Structural template = ordered tool names and argument key sets, not a semantic equivalence oracle.",
    }
    atomic_json(args.output, report)
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in {"records", "train", "dev-A", "train-heldout"}
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
