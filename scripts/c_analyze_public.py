"""C2/C3 analysis-only public disagreement reports; outputs are quarantined."""

from __future__ import annotations

import argparse
import json
import shlex
import wave
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from c_asr_common import (
    CLASSES,
    NUMBER_WORDS,
    align,
    canonical_tokens,
    class_of,
    distance,
    lexicons,
    load_transcripts,
    normalized_text,
    read_jsonl,
    strings,
    words,
)


def collect(prefix):
    traces, predictions, transcripts = {}, {}, {}
    for shard in [0, 1]:
        directory = Path("outputs/kaggle") / f"{prefix}-p{shard}-01/collected"
        for row in read_jsonl(directory / "public.traces.jsonl"):
            if row["id"] in traces:
                raise ValueError("Duplicate sample trace")
            traces[row["id"]] = row
            for seg in row.get("asr_segments", []):
                clip = seg["audio"]
                if clip in transcripts:
                    raise ValueError("Duplicate public segment")
                transcripts[clip] = seg
        for row in read_jsonl(directory / "public.jsonl"):
            predictions[row["id"]] = row
    return traces, predictions, transcripts


def slot_words(text, vocabulary, common):
    out = []
    for i, w in enumerate(words(text)):
        low = w.casefold()
        if (
            any(c.isdigit() for c in w)
            or low in NUMBER_WORDS - {"không", "năm", "ba", "tư"}
            or (i > 0 and w[:1].isupper())
            or (low in vocabulary and low not in common and len(w) >= 3)
        ):
            out.append(low)
    return canonical_tokens(" ".join(out))


def suspects(first, second, lex, vocabulary, common, seconds, low_cps):
    if first is None or second is None:
        return {
            "classes": ["E8"],
            "disagreement": None,
            "slot_disagreement": None,
            "signals": ["unlogged_transcript"],
            "suspicion_score": 12,
        }
    a, b = normalized_text(first).split(), normalized_text(second).split()
    aw, bw = words(first), words(second)
    tags = set()
    domain_changed = False
    for op, i, ie, j, je in align(a, b):
        if op == "equal":
            continue
        domain_changed |= any(
            t in vocabulary and t not in common and len(t) >= 3
            for t in a[i:ie] + b[j:je]
        )
        left, right = " ".join(aw[i:ie]), " ".join(bw[j:je])
        tags.add(class_of(left, right, op, lex, at_start=i == 0))
        tags.add(
            class_of(
                right,
                left,
                {"insert": "delete", "delete": "insert"}.get(op, op),
                lex,
                at_start=j == 0,
            )
        )
    sa, sb = (
        slot_words(first, vocabulary, common),
        slot_words(second, vocabulary, common),
    )
    dis = distance(a, b) / max(1, len(a), len(b))
    sd = distance(sa, sb) / max(1, len(sa), len(sb))
    if not domain_changed:
        tags.discard("E3")
    signals = []
    if not first.strip():
        tags.add("E8")
        signals.append("observed_empty_wpm")
    if len(normalized_text(first)) / max(seconds, 0.1) < low_cps:
        tags.add("E8")
        signals.append("low_characters_per_second_wpm")
    if len(normalized_text(first)) < 0.45 * len(normalized_text(second)):
        tags.add("E8")
        signals.append("short_relative_to_asr2")
    unknown = [
        w
        for w in words(first)
        if w.casefold() not in lex["train"] | vocabulary and not w.isdigit()
    ]
    if unknown:
        signals.append("outside_train_and_installed_spec_vocabulary")
    if any(w.isascii() and w.isalpha() and len(w) >= 4 for w in unknown):
        tags.add("E4")
        signals.append("unknown_latin_token_name_or_gibberish")
    if not tags and first != second:
        tags.add("E9")
    return {
        "classes": sorted(tags),
        "disagreement": dis,
        "slot_disagreement": sd,
        "signals": signals,
        "unknown_wpm_tokens": unknown,
        "suspicion_score": 8 * ("E8" in tags) + 4 * sd + dis + 0.25 * len(unknown),
    }


def count_rows(rows):
    classes = {
        k: {
            "clips": sum(k in r["classes"] for r in rows),
            "samples": len({r["source_id"] for r in rows if k in r["classes"]}),
        }
        for k in CLASSES
    }
    observed = [r for r in rows if r["disagreement"] is not None]
    return {
        "clips": len(rows),
        "samples": len({r["source_id"] for r in rows}),
        "comparable_clips": len(observed),
        "disagreeing_clips": sum(r["disagreement"] > 0 for r in observed),
        "slot_disagreeing_clips": sum(r["slot_disagreement"] > 0 for r in observed),
        "mean_disagreement": sum(r["disagreement"] for r in observed)
        / max(1, len(observed)),
        "mean_slot_disagreement": sum(r["slot_disagreement"] for r in observed)
        / max(1, len(observed)),
        "classes": classes,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, required=True)
    args = ap.parse_args()
    c = Path("outputs/handoff/v22/C")
    out = c / "analysis-public"
    out.mkdir(exist_ok=True)
    if not (c / "DONE-C1").exists():
        raise ValueError("C1 must finish before public analysis")
    train = read_jsonl(args.data_root / "train/train.jsonl")
    inputs = read_jsonl(args.data_root / "public_test/public_test.jsonl")
    lex = lexicons(
        train,
        [
            args.data_root / "train/train_tools_catalog.json",
            args.data_root / "public_test/public_test_tools_catalog.json",
        ],
    )
    train_apps = {app for r in train for app in r["context"]["installed_apps"]}
    catalog = json.loads(
        (args.data_root / "public_test/public_test_tools_catalog.json").read_text()
    )
    train_catalog = json.loads(
        (args.data_root / "train/train_tools_catalog.json").read_text()
    )
    catalog["apps"] = train_catalog["apps"] + catalog["apps"]
    app_words = {
        a["id"]: set(normalized_text(" ".join(strings(a))).split())
        for a in catalog["apps"]
    }
    counts = Counter(
        w
        for r in train
        for t in [*r.get("history", []), r]
        for w in normalized_text(t.get("audio_text", "")).split()
    )
    common = {w for w, _ in counts.most_common(60)}
    train_clips = read_jsonl(Path("outputs/handoff/v22/asr-data/asr_train.jsonl"))
    speeds = sorted(
        len(normalized_text(r["text"])) / max(0.1, r["seconds"]) for r in train_clips
    )
    low_cps = speeds[int(0.01 * len(speeds))]
    wt, wp, ws = collect("v22b-c1178-wpm-public")
    _at, apred, ass = collect("v22a-c2-c1178-public")
    if set(wp) != set(apred) or set(wp) != {r["id"] for r in inputs}:
        raise ValueError("Prediction sample coverage mismatch")
    records = []
    expected = set()
    for sample in inputs:
        sid = sample["id"]
        installed = set(sample["context"]["installed_apps"])
        vocabulary = set().union(*(app_words[a] for a in installed))
        new_apps = sorted(installed - train_apps)
        turns = [
            (t, "history") for t in sample.get("history", []) if t.get("role") == "user"
        ] + [(sample, "current")]
        for turn, kind in turns:
            clip = turn["audio"]
            expected.add(clip)
            with wave.open(str(args.data_root / "public_test" / clip), "rb") as wav:
                seconds = wav.getnframes() / wav.getframerate()
            first = ws.get(clip, {}).get("text")
            second = ass.get(clip, {}).get("text")
            detail = suspects(first, second, lex, vocabulary, common, seconds, low_cps)
            records.append(
                {
                    "clip": clip,
                    "source_id": sid,
                    "turn": kind,
                    "new_app_sample": bool(new_apps),
                    "new_apps": new_apps,
                    "seconds": seconds,
                    "wpm": first,
                    "asr2": second,
                    "wpm_status": "unlogged"
                    if first is None
                    else ("empty" if not first.strip() else "nonempty"),
                    "asr2_status": "unlogged"
                    if second is None
                    else ("empty" if not second.strip() else "nonempty"),
                    "wpm_empty_calls": not wp[sid].get("tool_calls"),
                    "calls_changed": wp[sid].get("tool_calls")
                    != apred[sid].get("tool_calls"),
                    "wpm_asr_error": wt.get(sid, {}).get(
                        "error", wt.get(sid, {}).get("stop_reason")
                    ),
                    "log_probs": None,
                    **detail,
                }
            )
    disk = {
        str(p.relative_to(args.data_root / "public_test"))
        for p in (args.data_root / "public_test/audio").glob("*/*.wav")
    }
    if disk != expected or len(records) != len(expected):
        raise ValueError("Audio inventory or turn coverage mismatch")
    summary = count_rows(records)
    summary.update(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "labels_used": False,
            "low_cps_threshold_train_percentile_1": low_cps,
            "wpm_transcript_states": dict(Counter(r["wpm_status"] for r in records)),
            "asr2_transcript_states": dict(Counter(r["asr2_status"] for r in records)),
            "empty_calls_wpm": sum(not r.get("tool_calls") for r in wp.values()),
            "empty_calls_asr2": sum(not r.get("tool_calls") for r in apred.values()),
            "samples_calls_changed": sum(
                wp[k].get("tool_calls") != apred[k].get("tool_calls") for k in wp
            ),
            "strata": {
                k: count_rows([r for r in records if pred(r)])
                for k, pred in {
                    "current": lambda r: r["turn"] == "current",
                    "history": lambda r: r["turn"] == "history",
                    "new_app": lambda r: r["new_app_sample"],
                    "old_app": lambda r: not r["new_app_sample"],
                }.items()
            },
            "log_probability_availability": "not logged in these trace sets",
            "interpretation": "Disagreement/suspicion only, no reference labels. Empty calls are downstream association and not evidence that ASR caused failure.",
        }
    )
    (out / "c2-clips.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    )
    (out / "c2-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    )
    lines = [
        "# C2: public transcript suspects",
        "",
        summary["interpretation"],
        "",
        f"Expected {len(expected)} clips; all covered. Comparable {summary['comparable_clips']}; disagreeing {summary['disagreeing_clips']}; slot-disagreeing {summary['slot_disagreeing_clips']}.",
        f"W-PM states: {summary['wpm_transcript_states']}; ASR2 states: {summary['asr2_transcript_states']}.",
        f"Empty call lists: W-PM {summary['empty_calls_wpm']}, ASR2 {summary['empty_calls_asr2']}; changed call lists {summary['samples_calls_changed']}.",
        "",
        "A missing logged segment is UNKNOWN, not an observed empty ASR output. E8 includes this availability signal and separately flags observed empties, low speaking density and severe relative shortening. Capitalization and Latin heuristics confuse names and gibberish; no categorical truth is asserted. Confidence/log-probability/no-speech values are unavailable.",
        f"Low characters/sec threshold {low_cps:.3f} = first percentile of train gold clips. Slot tokens: digits/number words, noninitial capitalized tokens and installed-spec terms excluding the 60 most frequent train words; numeric-aware normalization precedes disagreement. This is not a gold slot extractor.",
        "",
        "| Stratum | Clips | Samples | Comparable | Disagree | Slot disagree |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, s in summary["strata"].items():
        lines.append(
            f"| {k} | {s['clips']} | {s['samples']} | {s['comparable_clips']} | {s['disagreeing_clips']} | {s['slot_disagreeing_clips']} |"
        )
    lines += ["", "| Suspected class | Clips | Samples |", "|---|---:|---:|"]
    for k, s in summary["classes"].items():
        lines.append(f"| {k} {CLASSES[k]} | {s['clips']} | {s['samples']} |")
    (out / "c2-summary.md").write_text("\n".join(lines) + "\n")
    # C3 compares identical suspicion detectors on paired gold-dev hypotheses.
    dev = read_jsonl("outputs/handoff/v22/asr-data/asr_dev.jsonl")
    g = json.loads((c / "c1-summary.json").read_text())
    gold_details = read_jsonl(c / "c1-dev-errors.jsonl")
    gold_details = {r["clip"]: r for r in gold_details if r["dataset"] == "wpm_e4_dev"}
    wa = load_transcripts(g["sources"]["wpm_e4_dev"]["path"])
    ab = load_transcripts(g["sources"]["asr2_dev"]["path"])
    byid = {r["id"]: r for r in train}
    dev_suspects = []
    for r in dev:
        installed = set(byid[r["source_id"]]["context"]["installed_apps"])
        vocab = set().union(*(app_words[a] for a in installed))
        detail = suspects(
            wa[r["clip"]], ab[r["clip"]], lex, vocab, common, r["seconds"], low_cps
        )
        dev_suspects.append(
            {
                **r,
                **detail,
                "broken": len(gold_details[r["clip"]]["broken_arguments"]),
                "eligible": len(gold_details[r["clip"]]["eligible_arguments"]),
            }
        )
    config = [
        ("E1", "new", 0.10, "runtime context / fusion"),
        ("E1", "old", 0.10, "runtime context / fusion"),
        ("E2", "new", 0.10, "number normalization / fusion"),
        ("E2", "old", 0.10, "number normalization / fusion"),
        ("E3", "new", 0.10, "context biasing / spec-based data"),
        ("E3", "old", 0.10, "runtime context / spec-based data"),
        ("E4", "all", 0.10, "context biasing / fusion"),
        ("E8", "all", 0.50, "fallback / decode settings"),
        ("E6", "all", 0.05, "decode settings"),
        ("E7", "all", 0.05, "decode settings"),
        ("E5", "all", 0.03, "train reweighting"),
    ]
    clusters = []
    for cls, context, prob in [(x[0], x[1], x[2]) for x in config]:
        selected = [
            r
            for r in records
            if cls in r["classes"]
            and (context == "all" or r["new_app_sample"] == (context == "new"))
        ]
        ds = [r for r in dev_suspects if cls in r["classes"]]
        current = [r for r in ds if r["turn"] == "current"]
        eligible = sum(r["eligible"] for r in current)
        broken = sum(r["broken"] for r in current)
        n = len({r["source_id"] for r in selected})
        public_den = sum(
            context == "all" or r["new_app_sample"] == (context == "new")
            for r in records
        )
        gold_rate = len(ds) / len(dev)
        pub_rate = len(selected) / max(1, public_den)
        examples = sorted(selected, key=lambda r: r["suspicion_score"], reverse=True)[
            :3
        ]
        family = next(x[3] for x in config if x[:2] == (cls, context))
        clusters.append(
            {
                "class": cls,
                "context": context,
                "clips": len(selected),
                "samples": n,
                "gold_eligible_arguments_in_suspected_current_clips": eligible,
                "gold_broken_arguments_in_suspected_current_clips": broken,
                "gold_samples_with_broken": sum(bool(r["broken"]) for r in current),
                "gold_current_clips": len(current),
                "gold_suspect_prevalence": gold_rate,
                "public_suspect_prevalence": pub_rate,
                "larger_on_public": pub_rate > 1.5 * gold_rate,
                "assumed_zero_probability": prob,
                "points_at_stake": 100 * n * prob / len(inputs),
                "examples": [r["clip"] for r in examples],
                "fix_family": family,
            }
        )
    clusters.sort(key=lambda r: r["points_at_stake"], reverse=True)
    (out / "c3-clusters.json").write_text(
        json.dumps(clusters, ensure_ascii=False, indent=2) + "\n"
    )
    lines = [
        "# C3: ASR error clusters and public suspects",
        "",
        "Analysis only: never training data, lexicon or correction rules. All public rows are suspicions. Counts overlap and points must not be summed. Points at stake = distinct affected samples / 634 * 100 * assumed probability that the suspected issue zeroes the sample: 10% E1-E4, 50% E8, 5% E6/E7, 3% E5. These probabilities are explicit planning assumptions, not measured accuracy or promised gains; UNKNOWN logged segments can inflate E8. Listening precision is not yet measured.",
        "Gold rate below = missing literal arguments / eligible literal arguments among current dev clips tagged by the SAME two-ASR suspicion detector; sample damage is shown separately. It is a surface proxy, not causal final-state loss. Public growth compares suspicion prevalence with the identical detector on dev; >1.5x is flagged, not proof of a domain shift. New and old refer to whether any installed app was absent in train.",
        "",
        "| Cluster | Gold broken args / eligible; affected samples / current clips | Public clips / samples | Points at stake | Growth vs gold | Three clip examples | Trait | Fix family |",
        "|---|---|---:|---:|---|---|---|---|",
    ]
    for r in clusters:
        lines.append(
            f"| {r['class']} × {r['context']} | {r['gold_broken_arguments_in_suspected_current_clips']}/{r['gold_eligible_arguments_in_suspected_current_clips']}; {r['gold_samples_with_broken']}/{r['gold_current_clips']} | {r['clips']}/{r['samples']} | {r['points_at_stake']:.2f} | {'LARGER' if r['larger_on_public'] else 'not flagged'} ({r['public_suspect_prevalence']:.1%}/{r['gold_suspect_prevalence']:.1%}) | {'; '.join(r['examples'])} | {CLASSES[r['class']]} | {r['fix_family']} |"
        )
    (out / "c3-clusters.md").write_text("\n".join(lines) + "\n")
    ordered = sorted(
        records,
        key=lambda r: r["suspicion_score"] + 1.5 * r["new_app_sample"],
        reverse=True,
    )
    selected = []
    seen = set()
    for r in ordered:
        if r["source_id"] not in seen:
            selected.append(r)
            seen.add(r["source_id"])
        if len(selected) == 25:
            break
    lines = [
        "# C3 listening sheet",
        "",
        "ANALYSIS ONLY. Never use this sheet, listening corrections or its examples for training, lexicons, hotwords, correction tables or synthetic sentences. No clips have been listened to by this session. Fill the field, then class precision can be counted; no unverified transcript is ground truth.",
        "",
    ]
    for i, r in enumerate(selected, 1):
        audio = args.data_root / "public_test" / r["clip"]
        lines += [
            f"## {i}. {r['clip']}",
            "",
            "`afplay " + shlex.quote(str(audio)) + "`",
            "",
            "W-PM: "
            + (
                r["wpm"]
                if r["wpm"] is not None
                else "[NOT LOGGED; not proof of empty ASR]"
            ),
            "ASR2: " + (r["asr2"] if r["asr2"] is not None else "[NOT LOGGED]"),
            f"Suspected: {', '.join(r['classes'])}; {r['turn']}; {'new-app' if r['new_app_sample'] else 'old-app'}; signals: {', '.join(r['signals'])}.",
            "",
            "Nghe được: ___",
            "",
        ]
    (out / "c3-nghe.md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "clips",
                    "comparable_clips",
                    "disagreeing_clips",
                    "slot_disagreeing_clips",
                    "wpm_transcript_states",
                    "asr2_transcript_states",
                    "empty_calls_wpm",
                    "samples_calls_changed",
                ]
            }
        )
    )
    print(
        json.dumps(
            [
                {
                    k: r[k]
                    for k in ["class", "context", "clips", "samples", "points_at_stake"]
                }
                for r in clusters[:5]
            ]
        )
    )


if __name__ == "__main__":
    main()
