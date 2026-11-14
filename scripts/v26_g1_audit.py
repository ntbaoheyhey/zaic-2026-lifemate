"""Independent v26-C provenance and five-gram checks, without training or models.

These are component receipts, never a final G1 launch authorization. Public
strings stay in memory; reports contain counts, hashes and input row numbers.
There is deliberately no implicit train-corpus exemption from the five-gram gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def rows(path):
    with Path(path).open() as stream:
        for line_number, line in enumerate(stream, 1):
            if line.strip():
                value = json.loads(line)
                require(isinstance(value, dict), "JSONL row must be an object")
                yield line_number, value


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def source_hash(ids):
    return hashlib.sha256("\n".join(sorted(set(ids))).encode()).hexdigest()


def canonical_turn(value):
    # ASR receipts use integer history indices; A uses history:<index>.
    return f"history:{value}" if type(value) is int else value


def train_clips(path):
    clips, sources = {}, set()
    for _, row in rows(path):
        sid = row["id"]
        require(
            re.fullmatch(r"train_\d+", sid) and sid not in sources, "Invalid train ID"
        )
        require("label" in row, "Missing train label")
        sources.add(sid)
        turns = [("current", row)] + [
            (f"history:{i}", turn)
            for i, turn in enumerate(row.get("history", []))
            if turn.get("role") == "user"
        ]
        for turn_name, turn in turns:
            clip = turn["audio"]
            require(
                clip.startswith(f"audio/{sid}/") and clip not in clips,
                "Duplicate or non-train clip",
            )
            require(isinstance(turn["audio_text"], str), "Missing train gold text")
            clips[clip] = {
                "source_id": sid,
                "turn": turn_name,
                "text": turn["audio_text"],
                "calls": row["label"].get("tool_calls", []),
            }
    require(clips and sources, "Empty train corpus")
    return clips, sources


def crossfit(path, pin, clips, sources, kaggle_root):
    require(
        pin.get("status") == "READY"
        and pin.get("source_disjoint") is True
        and pin.get("fixed_epoch_without_fold_selection") is True
        and pin.get("transcripts_sha256") == sha(path),
        "Missing or mismatched cross-fit pin",
    )
    records, folds = {}, {}
    for _, row in rows(path):
        clip, sid, fold = row["clip"], row["source_id"], row["fold"]
        require(
            clip in clips and clip not in records, "Unknown or duplicate cross-fit clip"
        )
        require(
            sid == clips[clip]["source_id"]
            and canonical_turn(row["turn"]) == clips[clip]["turn"]
            and type(fold) is int
            and fold in (0, 1)
            and isinstance(row["text"], str),
            "Cross-fit source, turn or fold mismatch",
        )
        require(sid not in folds or folds[sid] == fold, "Source crosses folds")
        folds[sid] = fold
        records[clip] = row
    require(set(records) == set(clips), "Cross-fit does not cover train clips exactly")
    require(set(folds.values()) == {0, 1}, "Both cross-fit folds required")
    job = pin["job"]
    require(Path(job).name == job, "Invalid job path")
    evidence = []
    for fold in (0, 1):
        directory = Path(kaggle_root) / job / "collected/asr-followup" / f"fold{fold}"
        expected = pin["fold_files_sha256"][str(fold)]
        epoch_file = f"epoch-{pin['epochs']:02d}-transcripts.jsonl"
        require(
            all(
                name in expected
                for name in ("identity.json", "complete.json", epoch_file)
            ),
            "Incomplete fold receipt pins",
        )
        for name in ("identity.json", "complete.json", epoch_file):
            require(
                sha(directory / name) == expected[name], "Fold artifact hash mismatch"
            )
        identity = json.loads((directory / "identity.json").read_text())
        heldout = {sid for sid, value in folds.items() if value == fold}
        require(
            identity.get("mode") == "crossfit"
            and identity.get("fold") == fold
            and identity.get("epochs") == pin["epochs"]
            and identity.get("evaluation_sources_sha256") == source_hash(heldout)
            and identity.get("train_sources_sha256") == source_hash(sources - heldout),
            "Fold identity does not prove source-disjoint fit and evaluation",
        )
        raw = {}
        for _, row in rows(directory / epoch_file):
            require(row["clip"] not in raw, "Duplicate raw fold clip")
            raw[row["clip"]] = row
        wanted = {clip for clip, row in records.items() if row["fold"] == fold}
        require(set(raw) == wanted, "Raw fold coverage differs from aggregate")
        for clip in wanted:
            require(
                all(
                    raw[clip].get(k) == records[clip][k]
                    for k in ("source_id", "turn", "fold", "text")
                ),
                "Aggregate transcript differs from pinned raw fold",
            )
        require(
            identity.get("dev_clips") == len(wanted)
            and identity.get("train_clips") == len(clips) - len(wanted),
            "Fold clip counts mismatch",
        )
        evidence.append(
            {
                "fold": fold,
                "heldout_sources": len(heldout),
                "heldout_clips": len(wanted),
                "pins": expected,
            }
        )
    return records, evidence


def span_matches(text, token_span, char_span, value):
    text = unicodedata.normalize("NFC", text)
    tokens = list(re.finditer(r"\w+", text))
    if not isinstance(token_span, list) or len(token_span) != 2:
        return False
    start, end = token_span
    if any(type(i) is not int for i in token_span) or not 0 <= start <= end <= len(
        tokens
    ):
        return False
    left = tokens[start].start() if start < len(tokens) else len(text)
    right = tokens[end - 1].end() if end > start else left
    return char_span == [left, right] and value == text[left:right]


def string_fields(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from string_fields(child, (*path, str(key)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from string_fields(child, (*path, str(index)))
    elif isinstance(value, str):
        yield ".".join(path), value


def argument_match_valid(match, gold):
    index = match.get("call_index")
    if type(index) is not int or not 0 <= index < len(gold["calls"]):
        return False
    call = gold["calls"][index]
    fields = dict(string_fields(call.get("arguments", {})))
    value = match.get("value")
    span = match.get("tokens")
    if (
        match.get("tool") != call.get("name")
        or not isinstance(value, str)
        or fields.get(match.get("field")) != value
        or not isinstance(span, list)
        or len(span) != 2
        or any(type(i) is not int for i in span)
    ):
        return False
    tokens = re.findall(r"\w+", unicodedata.normalize("NFC", gold["text"]).casefold())
    expected = re.findall(r"\w+", unicodedata.normalize("NFC", value).casefold())
    return (
        0 <= span[0] < span[1] <= len(tokens) and tokens[span[0] : span[1]] == expected
    )


def audit_errors(data_root, bus, kaggle_root, error_dir):
    data_root, bus, error_dir = map(Path, (data_root, bus, error_dir))
    request = json.loads((bus / "A2C.json").read_text())["g1_error_table_ready"]
    stats_path, errors_path = (
        error_dir / "error-stats.json",
        error_dir / "error-table.jsonl",
    )
    require(sha(stats_path) == request["stats_sha256"], "A stats handoff hash mismatch")
    require(
        sha(errors_path) == request["error_table_sha256"],
        "A error handoff hash mismatch",
    )
    stats = json.loads(stats_path.read_text())
    train = data_root / "train/train.jsonl"
    require(
        sha(train) == stats["inputs_sha256"]["train/train.jsonl"], "Train hash mismatch"
    )
    clips, sources = train_clips(train)
    b2a = json.loads((bus / "B2A.json").read_text())
    transcripts, evidence = {}, {}
    for name, filename, key in [
        ("W-PM", "asr-crossfit-wpm-transcripts.jsonl", "crossfit_transcripts_wpm"),
        ("ASR2", "asr-crossfit-transcripts.jsonl", "crossfit_transcripts"),
    ]:
        path = bus / filename
        require(
            sha(path) == stats["inputs_sha256"][filename],
            "Cross-fit stats hash mismatch",
        )
        transcripts[name], evidence[name] = crossfit(
            path, b2a[key], clips, sources, kaggle_root
        )
    for name in ("error-table.jsonl", "clip-stats.jsonl"):
        require(
            sha(error_dir / name) == stats["outputs_sha256"][name],
            "Error output hash mismatch",
        )
    failures, classes, pairs = [], Counter(), Counter()
    total = 0
    for number, row in rows(errors_path):
        total += 1
        source, clip = row["asr_source"], row["clip"]
        reasons = []
        if source not in transcripts or clip not in clips:
            reasons.append("unknown ASR source or train clip")
        else:
            gold, asr = clips[clip], transcripts[source][clip]
            if (
                any(row.get(key) != asr[key] for key in ("source_id", "fold"))
                or row.get("turn") != gold["turn"]
            ):
                reasons.append("source, turn or fold mismatch")
            for prefix, text in (("gold", gold["text"]), ("asr", asr["text"])):
                if not span_matches(
                    text,
                    row.get(prefix + "_tokens"),
                    row.get(prefix + "_chars"),
                    row.get(prefix + "_span"),
                ):
                    reasons.append(prefix + " span not present at pinned clip offsets")
            if any(
                not argument_match_valid(match, gold)
                for match in row.get("argument_matches", [])
            ):
                reasons.append("argument annotation differs from gold calls or clip")
        if reasons:
            failures.append({"line": number, "reasons": reasons})
        classes[row["class"]] += 1
        pairs[(source, clip)] += 1
    seen = set()
    for _, row in rows(error_dir / "clip-stats.jsonl"):
        key = (row["asr_source"], row["clip"])
        require(
            key not in seen and key[0] in transcripts and key[1] in clips,
            "Invalid clip-stat key",
        )
        seen.add(key)
        require(row["errors"] == pairs[key], "Clip-stat error count mismatch")
    require(
        seen == {(source, clip) for source in transcripts for clip in clips},
        "Clip stats incomplete",
    )
    require(
        total == stats["errors"] and dict(classes) == stats["exclusive_class_counts"],
        "Error totals differ from stats",
    )
    return {
        "component": "error_table_provenance",
        "status": "FAIL" if failures else "PASS",
        "sources": len(sources),
        "clips": len(clips),
        "error_rows": total,
        "offending_rows": failures,
        "fold_evidence": evidence,
        "inputs_sha256": stats["inputs_sha256"],
        "outputs_sha256": stats["outputs_sha256"],
        "final_g1_go": False,
        "scope": "C1 criteria 1/2 for the error table only; final G1 rows, five-gram gate, synthetic receipts and ToolEnv receipts remain required.",
    }


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def fivegrams(text):
    tokens = re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())
    return {tuple(tokens[i : i + 5]) for i in range(len(tokens) - 4)}


def public_texts(row):
    sid = row.get("id", row.get("source_id", ""))
    public_row = isinstance(sid, str) and bool(re.fullmatch(r"public_\d+", sid))
    for segment in row.get("asr_segments", []):
        clip = segment.get("audio", segment.get("clip", ""))
        if public_row or re.search(r"(?:^|/)public_\d+/", clip):
            require(
                isinstance(segment.get("text"), str), "Public ASR segment missing text"
            )
            yield segment["text"]
    clip = row.get("clip", row.get("audio", ""))
    if (public_row or re.search(r"(?:^|/)public_\d+/", clip)) and "text" in row:
        require(isinstance(row["text"], str), "Public transcript missing text")
        yield row["text"]


def corpus_index(roots, environment_root):
    corpus, manifest, parsed = set(), [], {}
    transcript_count = 0
    for root in roots:
        require(Path(root).is_dir(), "Public scan root missing")
    paths = sorted(
        {
            p
            for root in roots
            for p in Path(root).rglob("*.jsonl")
            if any(s in p.name.casefold() for s in ("trace", "transcript", "asr"))
        }
    )
    for path in paths:
        digest = sha(path)
        if digest not in parsed:
            count = 0
            for _, row in rows(path):
                for text in public_texts(row):
                    corpus.update(fivegrams(text))
                    count += 1
            parsed[digest] = count
            transcript_count += count
        if parsed[digest]:
            manifest.append({"sha256": digest, "segments": parsed[digest]})
        require(sha(path) == digest, "Transcript input changed during scan")
    environment_root = Path(environment_root)
    require(environment_root.is_dir(), "Public environment directory missing")
    # Finder metadata is not an environment document.
    ignored_metadata = [p for p in environment_root.rglob(".DS_Store") if p.is_file()]
    environments = sorted(
        p for p in environment_root.rglob("*") if p.is_file() and p.name != ".DS_Store"
    )
    require(environments and transcript_count, "Empty public comparison corpus")
    for path in environments:
        require(path.suffix == ".json", "Unexpected public environment file")
        for value in strings(json.loads(path.read_text())):
            corpus.update(fivegrams(value))
    return corpus, {
        "candidate_files": len(paths),
        "public_transcript_files": len(manifest),
        "unique_transcript_files": len({p["sha256"] for p in manifest}),
        "transcript_segments": transcript_count,
        "environment_files": len(environments),
        "ignored_finder_metadata_files": len(ignored_metadata),
        "fivegrams": len(corpus),
        "transcript_manifest_sha256": hashlib.sha256(
            json.dumps(manifest, sort_keys=True).encode()
        ).hexdigest(),
        "environment_manifest_sha256": source_hash(sha(p) for p in environments),
    }


def read_exceptions(path):
    if path is None:
        return {}, []
    entries = json.loads(Path(path).read_text())
    allowed = {}
    for entry in entries:
        phrase = entry.get("phrase", "")
        grams = fivegrams(phrase)
        require(
            len(re.findall(r"\w+", phrase)) == 5
            and len(grams) == 1
            and entry.get("status") == "APPROVED_GENERIC"
            and entry.get("reason"),
            "Each generic exception requires exactly five words and an explicit approval reason",
        )
        gram = next(iter(grams))
        require(gram not in allowed, "Duplicate generic exception")
        allowed[gram] = entry
    return allowed, entries


def scan_rows(paths, corpus, allowed):
    result = []
    for path in paths:
        checked, offenders, raw_count, exempt_count = 0, [], 0, 0
        for number, row in rows(path):
            checked += 1
            hits = set().union(*(fivegrams(s) & corpus for s in strings(row)))
            forbidden = hits - set(allowed)
            raw_count += len(hits)
            exempt_count += len(hits) - len(forbidden)
            if forbidden:
                offenders.append({"line": number, "fivegrams": len(forbidden)})
        require(checked, "Empty G1 rows input")
        result.append(
            {
                "file": str(path),
                "sha256": sha(path),
                "rows": checked,
                "raw_row_fivegram_matches": raw_count,
                "generic_row_fivegram_matches": exempt_count,
                "nonexempt_row_fivegram_matches": raw_count - exempt_count,
                "offending_rows": offenders,
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    errors = commands.add_parser("errors")
    errors.add_argument("--data-root", type=Path, required=True)
    errors.add_argument("--bus", type=Path, required=True)
    errors.add_argument("--kaggle-root", type=Path, required=True)
    errors.add_argument("--error-dir", type=Path, required=True)
    scan = commands.add_parser("fivegrams")
    scan.add_argument("--rows", type=Path, nargs="+", required=True)
    scan.add_argument("--public-roots", type=Path, nargs="+", required=True)
    scan.add_argument("--environment-root", type=Path, required=True)
    scan.add_argument("--exceptions", type=Path)
    for command in (errors, scan):
        command.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "errors":
        report = audit_errors(
            args.data_root, args.bus, args.kaggle_root, args.error_dir
        )
    else:
        corpus, evidence = corpus_index(args.public_roots, args.environment_root)
        allowed, exceptions = read_exceptions(args.exceptions)
        files = scan_rows(args.rows, corpus, allowed)
        report = {
            "component": "fivegram_scan",
            "status": "FAIL" if any(f["offending_rows"] for f in files) else "PASS",
            "corpus": evidence,
            "files": files,
            "generic_exceptions": exceptions,
            "final_g1_go": False,
            "scope": "All supplied row strings against available public ASR and every public environment string; no implicit train/spec exemption. Final provenance and execution receipts are separate gates.",
        }
    report["time"] = datetime.now(timezone.utc).isoformat()
    report["auditor_sha256"] = sha(__file__)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    require(
        not args.report.exists(), "Preserve prior receipts; choose a fresh report path"
    )
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ("files", "fold_evidence", "offending_rows")
            },
            ensure_ascii=False,
        )
    )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
