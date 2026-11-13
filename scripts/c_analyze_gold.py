"""C1: gold-only ASR alignment, exact surface slot damage and fusion ceilings."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from c_asr_common import (
    CLASSES,
    align,
    broken_slots,
    class_of,
    distance,
    lattice_cer_errors,
    lattice_has_slot,
    lexicons,
    load_transcripts,
    normalized_text,
    read_jsonl,
    slot_inventory,
    span_oracle,
    spans,
)


def analyze(manifest, hypotheses, train, lex, name):
    if set(hypotheses) != {r["clip"] for r in manifest}:
        raise ValueError("Transcript coverage must exactly match the manifest")
    totals = Counter()
    categories = {k: Counter() for k in CLASSES}
    sample_sets = defaultdict(set)
    details = []
    for row in manifest:
        clip, ref, hyp = row["clip"], row["text"], hypotheses[row["clip"]]
        a, b = normalized_text(ref), normalized_text(hyp)
        word_spans = spans(ref, hyp, lex)
        cops = align(a, b)
        char_spans = [
            {
                "op": op,
                "ref_range": [i, ie],
                "hyp_range": [j, je],
                "ref": a[i:ie],
                "hyp": b[j:je] if len(b[j:je].split()) < 6 else None,
                "class": class_of(a[i:ie], b[j:je], op, lex, empty=not b),
            }
            for op, i, ie, j, je in cops
            if op != "equal"
        ]
        ce = sum(max(ie - i, je - j) for op, i, ie, j, je in cops if op != "equal")
        we = distance(a.split(), b.split())
        inventory = (
            slot_inventory(train[row["source_id"]], ref, lex)
            if row["turn"] == "current"
            else []
        )
        broken = broken_slots(inventory, hyp)
        tags = {s["class"] for s in word_spans}
        truncated = bool(a) and bool(b) and len(b) < 0.45 * len(a)
        if not b or truncated:
            tags.add("E8")
        # Keep long hypothesis phrases in their original read-only source only.
        # The report stores offsets for every edit and short reviewable fragments.
        for span in word_spans:
            if len(span["hyp"].split()) >= 6:
                span["hyp"] = None
        for k in tags:
            categories[k]["clips"] += 1
            if row["turn"] == "current":
                categories[k]["current_clips"] += 1
        for s in word_spans:
            categories[s["class"]]["word_spans"] += 1
        for s in inventory:
            categories[s["class"]]["eligible_arguments"] += 1
        for s in broken:
            categories[s["class"]]["broken_arguments"] += 1
            sample_sets[s["class"]].add(row["source_id"])
        totals.update(
            {
                "clips": 1,
                "chars": len(a),
                "char_errors": ce,
                "words": len(a.split()),
                "word_errors": we,
                "empty": not b,
                "truncated": truncated,
                "current_clips": row["turn"] == "current",
                "eligible_arguments": len(inventory),
                "broken_arguments": len(broken),
                "samples_with_broken": bool(broken),
                "current_with_eligible_arguments": bool(inventory),
            }
        )
        details.append(
            {
                "dataset": name,
                "clip": clip,
                "source_id": row["source_id"],
                "turn": row["turn"],
                "ref": ref,
                "hyp_sha256": hashlib.sha256(hyp.encode()).hexdigest(),
                "char_errors": ce,
                "chars": len(a),
                "word_errors": we,
                "words": len(a.split()),
                "classes": sorted(tags),
                "empty": not b,
                "truncated": truncated,
                "word_spans": word_spans,
                "char_spans": char_spans,
                "eligible_arguments": inventory,
                "broken_arguments": broken,
            }
        )
    for k in CLASSES:
        categories[k]["samples_with_broken"] = len(sample_sets[k])
    return {
        **totals,
        "cer": totals["char_errors"] / totals["chars"],
        "wer": totals["word_errors"] / totals["words"],
        "classes": {k: dict(v) for k, v in categories.items()},
    }, details


def oracle(manifest, aa, bb, train, lex):
    out = {k: {} for k in ["clip_cer", "clip_slots", "span_gold_aligned"]}
    for row in manifest:
        clip, ref = row["clip"], row["text"]
        a, b = aa[clip], bb[clip]
        na = normalized_text(ref)
        inv = (
            slot_inventory(train[row["source_id"]], ref, lex)
            if row["turn"] == "current"
            else []
        )
        cands = [a, b]
        out["clip_cer"][clip] = min(
            cands, key=lambda h: distance(na, normalized_text(h))
        )
        out["clip_slots"][clip] = min(
            cands,
            key=lambda h: (len(broken_slots(inv, h)), distance(na, normalized_text(h))),
        )
        out["span_gold_aligned"][clip] = span_oracle(ref, a, b)
    result = {
        k: analyze(manifest, hyp, train, lex, "oracle_" + k)[0]
        for k, hyp in out.items()
        if k != "span_gold_aligned"
    }
    ce, chars, lost, affected = 0, 0, 0, 0
    for row in manifest:
        ref, a, b = row["text"], aa[row["clip"]], bb[row["clip"]]
        ce += lattice_cer_errors(ref, a, b)
        chars += len(normalized_text(ref))
        inv = (
            slot_inventory(train[row["source_id"]], ref, lex)
            if row["turn"] == "current"
            else []
        )
        missing = sum(not lattice_has_slot(s["value"], ref, a, b) for s in inv)
        lost += missing
        affected += bool(missing)
    result["span_gold_aligned"] = {
        "cer": ce / chars,
        "char_errors": ce,
        "chars": chars,
        "broken_arguments": lost,
        "samples_with_broken": affected,
        "note": "Exact CER minimum through a gold-anchored word network; each slot independently tests reachability through a normalized network. Objectives are separate; no single transcript is asserted to attain all minima.",
    }
    return result


def validate_crossfit(path, manifest):
    """Bind the extension to B's completed source-disjoint receipt."""
    receipt = json.loads(path.with_suffix(".receipt.json").read_text())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if not (
        receipt.get("status") == "READY"
        and receipt.get("source_disjoint") is True
        and receipt.get("train_only") is True
        and receipt.get("fixed_epoch_without_fold_selection") is True
        and receipt.get("transcripts_sha256") == digest
        and receipt.get("clips") == len(manifest)
    ):
        raise ValueError("Cross-fit receipt is missing, incomplete or mismatched")
    rows = read_jsonl(path)
    expected = {r["clip"]: r for r in manifest}
    if len(rows) != len(expected) or {r["clip"] for r in rows} != set(expected):
        raise ValueError("Cross-fit coverage is not exact")
    source_folds = {}
    for row in rows:
        gold = expected[row["clip"]]
        if any(row.get(k) != gold[k] for k in ("source_id", "turn", "fold")):
            raise ValueError("Cross-fit source, turn or fold mismatch")
        source = row["source_id"]
        if source_folds.setdefault(source, row["fold"]) != row["fold"]:
            raise ValueError("One source crosses held-out folds")
    if receipt.get("sources") != len(source_folds):
        raise ValueError("Cross-fit source count differs from receipt")
    return receipt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=Path("outputs/handoff/v22/C"))
    ap.add_argument("--crossfit-wpm", type=Path)
    args = ap.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    previous_path = output / "c1-summary.json"
    previous = json.loads(previous_path.read_text()) if previous_path.exists() else {}
    if previous and (
        not args.crossfit_wpm or previous.get("crossfit_extension") == "DONE"
    ):
        raise SystemExit("Requested C1 measurement already exists; do not repeat it")
    base = Path("outputs")
    train_rows = read_jsonl(args.data_root / "train/train.jsonl")
    train = {r["id"]: r for r in train_rows}
    lex = lexicons(
        train_rows,
        [
            args.data_root / "train/train_tools_catalog.json",
            args.data_root / "public_test/public_test_tools_catalog.json",
        ],
    )
    dev = read_jsonl(base / "handoff/v22/asr-data/asr_dev.jsonl")
    all_rows = read_jsonl(base / "handoff/v22/asr-data/clips.jsonl")
    paths = {
        "wpm_e4_dev": base
        / "kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/epoch-04-transcripts.jsonl",
        "wpm_e6_dev": base
        / "kaggle/v22b-asr-wpm-continue-01/collected/asr-screen/W-PM/epoch-06-transcripts.jsonl",
        "asr2_dev": base
        / "kaggle/v181-a3-acoustic-screen-02/results/asr2/transcripts.jsonl",
        "asr2_crossfit": base / "handoff/v22/asr-crossfit-transcripts.jsonl",
    }
    if args.crossfit_wpm:
        validate_crossfit(args.crossfit_wpm, all_rows)
        paths["wpm_crossfit"] = args.crossfit_wpm
    summaries = previous.get("models", {}).copy()
    records = read_jsonl(output / "c1-dev-errors.jsonl") if previous else []
    hypotheses = {}
    for name, path in paths.items():
        if name in summaries:
            if (
                previous["sources"][name]["sha256"]
                != hashlib.sha256(path.read_bytes()).hexdigest()
            ):
                raise ValueError("Retained baseline source changed; cannot extend")
            continue
        hypotheses[name] = load_transcripts(path)
        manifest = all_rows if "crossfit" in name else dev
        summary, detail = analyze(manifest, hypotheses[name], train, lex, name)
        summaries[name] = summary
        records.extend(detail)
        print(
            json.dumps(
                {
                    "dataset": name,
                    "clips": summary["clips"],
                    "cer": summary["cer"],
                    "broken_arguments": summary["broken_arguments"],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    ceilings = previous.get("oracle", {}).copy()
    if "dev" not in ceilings:
        ceilings["dev"] = oracle(
            dev, hypotheses["wpm_e4_dev"], hypotheses["asr2_dev"], train, lex
        )
    if args.crossfit_wpm:
        if "asr2_crossfit" not in hypotheses:
            hypotheses["asr2_crossfit"] = load_transcripts(paths["asr2_crossfit"])
        ceilings["crossfit"] = oracle(
            all_rows,
            hypotheses["wpm_crossfit"],
            hypotheses["asr2_crossfit"],
            train,
            lex,
        )
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "models": summaries,
        "oracle": ceilings,
        "sources": {
            k: {"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for k, p in paths.items()
        },
        "metric": "Current-turn scalar argument surface loss; conservative coverage, not final-state score. Gold values absent from reference are excluded.",
        "classification": "Deterministic lexical heuristic, not manually adjudicated; E8 tags are independent and classes can overlap per clip.",
        "fit_check": previous.get(
            "fit_check",
            "PENDING: no W-PM e4 ASR_TRAIN inference found; deterministic 300-clip request for B.",
        ),
        "crossfit_extension": "DONE" if args.crossfit_wpm else "PENDING B2A READY",
    }
    (output / "c1-summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    with (output / "c1-dev-errors.jsonl").open("w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    lines = [
        "# C1: gold-only ASR errors",
        "",
        report["metric"],
        "",
        "All ASR_DEV hypotheses cover the exact same 534 clips from 152 sources. ASR2 file has 152 sample records, flattened to 534 segments. CER uses the existing lowercased NFC word-surface metric (punctuation removed; number words and digits differ). Slots use an independent numeric-aware normalization. Only the current turn is attributed to the current gold tool arguments. Repeated call arguments are counted separately; sample totals are deduplicated.",
        "",
        "| Hypothesis | Clips | CER % | WER % | Eligible arguments | Broken arguments | Samples with broken | Empty |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k, s in summaries.items():
        lines.append(
            f"| {k} | {s['clips']} | {100 * s['cer']:.3f} | {100 * s['wer']:.3f} | {s['eligible_arguments']} | {s['broken_arguments']} | {s['samples_with_broken']} | {s['empty']} |"
        )
    lines += [
        "",
        "## Class breakdown",
        "",
        report["classification"],
        "",
        "Broken-argument classes describe the lost value (E1/E2/E3/E4), whereas span classes describe acoustic edits. A deleted function word can change intent without a literal argument value disappearing; that effect is not measurable by this conservative surface metric. History can also rescue a missing value downstream. Neither clip counts nor missing values are a causal score attribution.",
        "",
    ]
    for name, s in summaries.items():
        lines += [
            f"### {name}",
            "",
            "| Class | Error clips | Word spans | Eligible arguments | Broken arguments | Samples with broken |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for k, c in s["classes"].items():
            lines.append(
                f"| {k}: {CLASSES[k]} | {c.get('clips', 0)} | {c.get('word_spans', 0)} | {c.get('eligible_arguments', 0)} | {c.get('broken_arguments', 0)} | {c.get('samples_with_broken', 0)} |"
            )
        lines.append("")
    lines += [
        "## Fusion oracle",
        "",
        "The per-clip CER chooser and per-clip slot chooser use different objectives and are reported separately. The span oracle uses gold reference alignment and computes exact minimum CER through the two-hypothesis word network; normalized slots independently test reachability. It is an optimistic gold-aligned ROVER-like ceiling, not an achievable decoder or a prediction. CER and slot minima use separate objectives. Different slots may require incompatible choices; this is an optimistic ceiling, not a claim of joint attainability.",
        "",
        "| Set / chooser | CER % | Broken arguments | Samples with broken |",
        "|---|---:|---:|---:|",
    ]
    for dataset, os in ceilings.items():
        for k, s in os.items():
            lines.append(
                f"| {dataset} / {k} | {100 * s['cer']:.3f} | {s['broken_arguments']} | {s['samples_with_broken']} |"
            )
    lines += [
        "",
        "## Fit check",
        "",
        report["fit_check"],
        "",
        "Train CER close to dev would support under-fitting; much lower train CER would support over-fitting. No conclusion before the requested inference. A cross-fit result is held-out and cannot substitute for the trained-on fit check.",
        "",
        "## Cross-fit extension",
        "",
        report["crossfit_extension"],
        "",
        "No audio copied, no model loaded, no public transcript used to derive these diagnostics. Tool catalogs are allowed runtime specifications. Class labels need human review before being treated as exact semantic categories.",
    ]
    (output / "c1-dev-errors.md").write_text("\n".join(lines) + "\n")
    if not (output / "c1-fit300-clips.jsonl").exists():
        selected = random.Random(2301).sample(
            read_jsonl(base / "handoff/v22/asr-data/asr_train.jsonl"), 300
        )
        (output / "c1-fit300-clips.jsonl").write_text(
            "".join(
                json.dumps({k: r[k] for k in ["clip", "source_id", "turn"]}) + "\n"
                for r in selected
            )
        )


if __name__ == "__main__":
    main()
