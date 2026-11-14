"""Replay train gold and stage G1 seeds before D's exact formats are available.

These are local preparation artifacts, never a launchable training dataset.
T1/T4 mutations still require D's contract and fresh ToolEnv execution.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from build_trajectories import replay
from v20_prepare_g0 import whole_messages
from v22_data import noisy_view, scalar_strings
from v26_g1_errors import (
    align,
    argument_mentions,
    read_rows,
    sha,
    syllables,
    train_clips,
)

from lifemate.data import load_runtime, tools_from_catalog
from lifemate.run_io import atomic_json

RELATIVE_DATE = re.compile(
    r"\b(mai|mốt|tuần sau|cuối tuần|thứ (hai|ba|tư|năm|sáu|bảy|[2-7])|chủ nhật)\b",
    re.IGNORECASE,
)
NON_TEXT_FIELDS = {"date", "date_from", "date_to", "since", "until", "type"}


def content_hash(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def checked_replay(row, catalog, env_factory, calls=None):
    """Execute every current call and compare the complete final state to gold."""
    env = env_factory(row["id"])
    expected = copy.deepcopy(env.get_state())
    expected.update(copy.deepcopy(row["label"]["final_state"]))
    changed = copy.deepcopy(row)
    if calls is not None:
        changed["label"]["tool_calls"] = copy.deepcopy(calls)
    trajectory = replay(changed, catalog, lambda _: env)
    actual = env.get_state()
    if content_hash(actual) != content_hash(expected):
        raise ValueError("Executed trajectory final state differs from gold")
    trajectory["state_receipt"] = {
        "expected_final_sha256": content_hash(expected),
        "actual_final_sha256": content_hash(actual),
        "actual_calls_sha256": content_hash(env.get_tool_calls()),
        "calls": len(trajectory["steps"]),
        "real_toolenv": True,
    }
    return trajectory


def free_text_fields(call, catalog):
    spec = catalog[call["name"]]
    if spec.get("kind") != "read":
        return []
    properties = spec.get("parameters", {}).get("properties", {})
    return [
        key
        for key, value in call.get("arguments", {}).items()
        if isinstance(value, str)
        and value.strip()
        and properties.get(key, {}).get("type") == "string"
        and not properties[key].get("enum")
        and not properties[key].get("x-ref")
        and not properties[key].get("format")
        and key not in NON_TEXT_FIELDS
        and key != "id"
        and not key.endswith(("_id", "_ids"))
    ]


def user_turns(row):
    return [t for t in row.get("history", []) if t.get("role") == "user"] + [row]


def noise_candidates(row, catalog, errors):
    """Transfer only witnessed matching spans, keeping unrelated request text."""
    candidates = {}
    for call_index, call in enumerate(row["label"]["tool_calls"]):
        fields = free_text_fields(call, catalog)
        if not fields:
            continue
        for turn in user_turns(row):
            text, tokens = syllables(turn["audio_text"])
            values = [t[0] for t in tokens]
            for mention in argument_mentions(values, [call]):
                if mention["field"] not in fields:
                    continue
                left, right = mention["tokens"]
                for error_index, error in errors:
                    if error.get("number_format_equivalent"):
                        continue
                    old = [t[0] for t in syllables(error["gold_span"])[1]]
                    if not old or not error["asr_span"].strip():
                        continue
                    for start in range(left, right - len(old) + 1):
                        if values[start : start + len(old)] != old:
                            continue
                        a, b = tokens[start][1], tokens[start + len(old) - 1][2]
                        c, d = tokens[left][1], tokens[right - 1][2]
                        corrupted = text[c:a] + error["asr_span"] + text[b:d]
                        changed = text[:a] + error["asr_span"] + text[b:]
                        if syllables(corrupted)[1] == syllables(text[c:d])[1]:
                            continue
                        own = error["clip"] == turn["audio"] and error[
                            "gold_chars"
                        ] == [a, b]
                        candidate = {
                            "source_id": row["id"],
                            "call_index": call_index,
                            "tool": call["name"],
                            "field": mention["field"],
                            "clip": turn["audio"],
                            "gold_query": call["arguments"][mention["field"]],
                            "corrupted_query": corrupted,
                            "corrupted_transcript": changed,
                            "gold_chars": [a, b],
                            "query_gold_tokens": [left, right],
                            "error_line": error_index,
                            "donor_clip": error["clip"],
                            "donor_source_id": error["source_id"],
                            "asr_source": error["asr_source"],
                            "own_clip_error": own,
                            "requires_D_format_and_execution": True,
                        }
                        key = content_hash(
                            [
                                row["id"],
                                call_index,
                                mention["field"],
                                turn["audio"],
                                changed,
                            ]
                        )
                        if key not in candidates or own:
                            candidates[key] = {"id": key, **candidate}
    return sorted(candidates.values(), key=lambda r: (not r["own_clip_error"], r["id"]))


def inventory_ids(result):
    if isinstance(result, dict):
        for key, value in result.items():
            if key == "id" and isinstance(value, str):
                yield value
            else:
                yield from inventory_ids(value)
    elif isinstance(result, list):
        for item in result:
            yield from inventory_ids(item)


def inventory_records(result):
    if isinstance(result, dict):
        if isinstance(result.get("id"), str):
            yield result
        for value in result.values():
            yield from inventory_records(value)
    elif isinstance(result, list):
        for value in result:
            yield from inventory_records(value)


def noisy_query_context(gold, asr, query_tokens, corrupted_query):
    """Retain real ASR context only when both query boundaries align clearly."""
    _, gold_tokens = syllables(gold)
    asr, asr_tokens = syllables(asr)
    edits = align([t[0] for t in gold_tokens], [t[0] for t in asr_tokens])

    def boundary(position):
        delta = 0
        for edit in edits:
            left, right = edit["gold_tokens"]
            a, b = edit["asr_tokens"]
            if position < left:
                return position + delta
            if position == left:
                return a
            if position < right:
                return None
            if position == right:
                return b
            delta = b - right
        return position + delta

    left, right = map(boundary, query_tokens)
    if left is None or right is None or left >= right:
        return None
    a, b = asr_tokens[left][1], asr_tokens[right - 1][2]
    return asr[:a] + corrupted_query + asr[b:]


def contextual_noise_views(row, candidate, transcripts):
    """Keep a witnessed query error in distinct train-only ASR contexts."""
    original = {turn["audio"]: turn["audio_text"] for turn in user_turns(row)}
    target_gold = original[candidate["clip"]]
    original[candidate["clip"]] = candidate["corrupted_transcript"]
    seen, views = set(), []
    sources = [("gold", {}), *transcripts.items()]
    pairs = [(source, source) for source, _ in sources]
    pairs.extend((a, b) for a, _ in sources for b, _ in sources if a != b)
    by_source = dict(sources)
    for target_source, context_source in pairs:
        texts = by_source[target_source]
        target = candidate["corrupted_transcript"]
        if texts.get(candidate["clip"], "").strip():
            target = noisy_query_context(
                target_gold,
                texts[candidate["clip"]],
                candidate["query_gold_tokens"],
                candidate["corrupted_query"],
            )
            if target is None:
                continue
        context_texts = by_source[context_source]
        context = {
            clip: context_texts[clip]
            for clip, text in original.items()
            if clip != candidate["clip"]
            and context_texts.get(clip, "").strip()
            and context_texts[clip] != text
        }
        signature = content_hash({**original, **context, candidate["clip"]: target})
        if signature in seen:
            continue
        seen.add(signature)
        views.append(
            {
                **candidate,
                "id": content_hash([candidate["id"], signature]),
                "query_candidate_id": candidate["id"],
                "corrupted_transcript": target,
                "asr_context": target_source + ":" + context_source,
                "target_asr_context": target_source,
                "history_asr_context": context_source,
                "context_transcripts": context,
            }
        )
    return views


def list_choice_candidates(row, trajectory, catalog):
    result = []
    for index, step in enumerate(trajectory["steps"]):
        name = step["action"]["name"]
        if catalog[name].get("kind") != "read":
            continue
        visible = set(inventory_ids(step["result"]))
        selected = {
            value
            for call in row["label"]["tool_calls"][index + 1 :]
            for key, argument in call.get("arguments", {}).items()
            if key == "id" or key.endswith(("_id", "_ids"))
            for value in scalar_strings(argument)
            if value in visible
        }
        # A selected record may be consumed through its phone number or code
        # rather than its internal ID. Bind that real returned record as well.
        downstream = {
            value
            for call in row["label"]["tool_calls"][index + 1 :]
            for value in scalar_strings(call.get("arguments", {}))
            if len(value) >= 3
        }
        for record in inventory_records(step["result"]):
            if downstream.intersection(scalar_strings(record)):
                selected.add(record["id"])
        if selected:
            result.append(
                {
                    "source_id": row["id"],
                    "call_index": index,
                    "tool": name,
                    "gold_arguments": step["action"]["arguments"],
                    "gold_selected_ids": sorted(selected),
                    "visible_id_count": len(visible),
                    "requires_D_format_and_execution": True,
                }
            )
    return result


def write_rows(path, rows):
    with path.open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def prepare(root, bus, errors_dir, output):
    root, bus, errors_dir, output = map(Path, (root, bus, errors_dir, output))
    report = json.loads((errors_dir / "error-stats.json").read_text())
    inputs = report["inputs_sha256"]
    if sha(root / "train/train.jsonl") != inputs["train/train.jsonl"]:
        raise ValueError("Train input changed after the pinned A1 table")
    for filename, expected in report["outputs_sha256"].items():
        if sha(errors_dir / filename) != expected:
            raise ValueError("A1 output hash changed")
    raw = read_rows(root / "train/train.jsonl")
    train_clips(raw)
    errors = [
        (i + 1, e)
        for i, e in enumerate(read_rows(errors_dir / "error-table.jsonl"))
        if "entity_errors" in e["classes"]
    ]
    transcripts = {}
    for name, filename in [
        ("W-PM", "asr-crossfit-wpm-transcripts.jsonl"),
        ("ASR2", "asr-crossfit-transcripts.jsonl"),
    ]:
        if sha(bus / filename) != inputs[filename]:
            raise ValueError("Cross-fit input changed after A1")
        transcripts[name] = {r["clip"]: r["text"] for r in read_rows(bus / filename)}
    hard = set()
    for clip in read_rows(errors_dir / "clip-stats.jsonl"):
        if clip["cer"] >= 0.15 or "meaning_errors" in clip["classes"]:
            hard.add((clip["source_id"], clip["asr_source"]))
    catalog = tools_from_catalog(root, "train")
    runtime = load_runtime(root, "train")
    output.mkdir(parents=True, exist_ok=False)
    gold, t1, t2, t4, dates, dropped = [], [], [], [], [], []
    for row in raw:
        try:
            trajectory = checked_replay(
                row, catalog, lambda sid: runtime.ToolEnv("train", sid, root=root)
            )
        except ValueError as error:
            dropped.append({"source_id": row["id"], "reason": str(error)})
            continue
        messages, tools, first = whole_messages(trajectory, catalog)
        base = {
            "id": row["id"],
            "parent_id": row["id"],
            "kind": "gold",
            "split": "train",
            "messages": messages,
            "tools": tools,
            "first_current_message": first,
            "function_masked": False,
            "state_receipt": trajectory["state_receipt"],
            "date_table_applied": False,
            "training_ready": False,
        }
        gold.append(base)
        grouped = defaultdict(list)
        for candidate in noise_candidates(row, catalog, errors):
            grouped[(candidate["call_index"], candidate["field"])].append(candidate)
        for values in grouped.values():
            for candidate in values[:24]:
                t1.extend(contextual_noise_views(row, candidate, transcripts))
        for name, texts in transcripts.items():
            if (row["id"], name) not in hard:
                continue
            view = noisy_view(base, row, texts, name)
            if view is not None:
                view.update(id=row["id"] + ":T2:" + name, kind="T2-seed")
                t2.append(view)
        t4.extend(list_choice_candidates(row, trajectory, catalog))
        if any(RELATIVE_DATE.search(t["audio_text"]) for t in user_turns(row)):
            dates.append({"source_id": row["id"], "oversample_factor": 2})
    t2_count = len(t2)
    t2 = sorted(t2, key=lambda r: content_hash(r["id"]))[:1500]
    rows_by_file = {
        "gold-replays.jsonl": gold,
        "T1-candidates.jsonl": t1,
        "T2-seeds.jsonl": t2,
        "T4-candidates.jsonl": t4,
        "T3-relative-dates.jsonl": dates,
        "dropped.jsonl": dropped,
    }
    for filename, rows in rows_by_file.items():
        write_rows(output / filename, rows)
    summary = {
        "status": "LOCAL_SEEDS_ONLY_WAIT_D_FORMATS",
        "training_ready": False,
        "g1_data_ready": False,
        "sources": len(raw),
        "gold_replay_pass": len(gold),
        "gold_replay_drop": len(dropped),
        "T1_candidates": len(t1),
        "T1_query_candidates": len({c["query_candidate_id"] for c in t1}),
        "T1_context_views": dict(Counter(c["asr_context"] for c in t1)),
        "T1_own_error_candidates": sum(c["own_clip_error"] for c in t1),
        "T1_source_samples": len({c["source_id"] for c in t1}),
        "T1_tools": dict(Counter(c["tool"] for c in t1)),
        "T2_eligible": t2_count,
        "T2_seeds": len(t2),
        "T4_candidates": len(t4),
        "T3_relative_date_sources": len(dates),
        "remaining": [
            "Apply D recovery_format and date_table_format exactly",
            "Execute T1 shortened and conditional empty recovery calls",
            "Execute T4 full-inventory reads and verify picked IDs",
            "Add date tables to every G1 and exact F4 replay row",
            "Render with the pinned tokenizer and assistant-only mask",
            "Build arm shares; pin all final files; obtain C GO",
        ],
        "inputs_sha256": inputs,
        "a1_stats_sha256": sha(errors_dir / "error-stats.json"),
        "files_sha256": {name: sha(output / name) for name in rows_by_file},
        "public_or_private_test_inputs": 0,
    }
    atomic_json(output / "seed-report.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["root", "bus", "errors-dir", "output"]:
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.root, args.bus, args.errors_dir, args.output)))


if __name__ == "__main__":
    main()
