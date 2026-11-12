"""Keep gold trajectories while replacing every spoken user turn with external ASR."""

import copy
import json
import re

from asr_slot_audit import present

CURRENT_PREFIX = "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n"


def cached_probe_rows(visible_audio_rows, traces, ids):
    """Build a fixed text probe from retained ASR2, without gold fallbacks."""
    if len(ids) != 20 or len(set(ids)) != 20:
        raise ValueError("Require twenty fixed probe IDs")
    raw = {row["id"]: row for row in visible_audio_rows}
    retained = {trace["id"]: trace for trace in traces}
    result = []
    for sid in ids:
        row, trace = raw[sid], retained[sid]
        if set(row) != {"id", "context", "history", "audio"}:
            raise ValueError("Probe source contains nonvisible fields")
        transcripts = {part["audio"]: part["text"] for part in trace["asr_segments"]}
        noisy = copy.deepcopy(row)
        for turn in [*noisy["history"], noisy]:
            if "audio" not in turn:
                continue
            ref = turn.pop("audio")
            if ref not in transcripts or not isinstance(transcripts[ref], str):
                raise ValueError("Cached ASR turn missing; no gold-text fallback")
            turn["audio_text"] = transcripts[ref]
        result.append(noisy)
    return result


def required_numbers(value, schema, path=()):
    if isinstance(value, dict):
        required = set(schema.get("required", []))
        for key, child in value.items():
            if key in required:
                yield from required_numbers(
                    child, schema.get("properties", {}).get(key, {}), (*path, key)
                )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from required_numbers(child, schema.get("items", {}), (*path, index))
    elif type(value) in (int, float) or (
        isinstance(value, str) and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", value)
    ):
        yield path, value


def augment(source, raw, transcripts):
    """Return a noisy copy, or an explicit empty/irrecoverable-number exclusion.

    Names and partial recognition errors are retained. Numeric loss is tested
    against observations available before the corresponding gold action, never
    against its future response. The original source is never mutated.
    """
    sid = raw["id"]
    if (
        source["id"] != sid
        or source.get("parent_id") != sid
        or source.get("function_masked")
    ):
        raise ValueError("Require an exact unmasked original gold trajectory")
    turns = [turn for turn in raw.get("history", []) if turn.get("role") == "user"] + [
        raw
    ]
    messages = source["messages"]
    indices = [i for i, m in enumerate(messages) if m["role"] == "user"]
    if len(indices) != len(turns) or indices[-1] != source["first_current_message"] - 1:
        raise ValueError("User-turn alignment differs from the retained trajectory")
    texts = []
    for index, turn in enumerate(turns):
        if turn["audio"] not in transcripts:
            raise ValueError("Missing transcript; never fall back to gold text")
        text = transcripts[turn["audio"]]
        if not isinstance(text, str) or not text.strip():
            return None, {"id": sid, "reason": "empty-transcript", "turn": index}
        texts.append(text.strip())
    noisy = copy.deepcopy(source)
    for n, (index, turn, text) in enumerate(zip(indices, turns, texts, strict=True)):
        prefix = CURRENT_PREFIX if n == len(turns) - 1 else ""
        if messages[index]["content"] != prefix + turn["audio_text"]:
            raise ValueError("Retained user message is not the original gold turn")
        noisy["messages"][index]["content"] = prefix + text
    tools = {t["function"]["name"]: t["function"] for t in source["tools"]}
    gold_turns = [t["audio_text"] for t in turns]
    observed = [json.dumps(raw.get("context", {}), ensure_ascii=False)]
    for index, message in enumerate(messages):
        if message["role"] == "tool" or (
            index < source["first_current_message"] and message["role"] == "assistant"
        ):
            observed.append(message.get("content", ""))
        if index < source["first_current_message"] or message["role"] != "assistant":
            continue
        for call in message.get("tool_calls", []):
            function = call["function"]
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            schema = tools[function["name"]].get("parameters", {})
            for path, value in required_numbers(arguments, schema):
                if (
                    present(value, gold_turns)
                    and not present(value, texts)
                    and not present(value, observed)
                ):
                    return None, {
                        "id": sid,
                        "reason": "unrecoverable-required-number",
                        "call_index": index,
                        "path": list(path),
                    }
    noisy.update(id=sid + ":zipformer", kind="zipformer", input_mode="external-asr")
    # Observations, schemas, assistant actions and all-turn supervision stay exact.
    assert [m for m in noisy["messages"] if m["role"] != "user"] == [
        m for m in messages if m["role"] != "user"
    ]
    return noisy, {"id": sid, "reason": "kept", "turns": len(turns)}


def paired_rows(sources, raw, transcripts, excluded):
    excluded = set(excluded)
    eligible = {sid for sid in raw if sid not in excluded}
    clean = {r["id"]: r for r in sources if r.get("kind") == "gold"}
    if set(clean) != eligible or any(not sid.startswith("train_") for sid in eligible):
        raise ValueError(
            "Gold coverage must equal all train sources minus dev ancestry"
        )
    rows, decisions = [], []
    for sid in sorted(eligible):
        noisy, decision = augment(clean[sid], raw[sid], transcripts)
        decisions.append(decision)
        if noisy is not None:
            rows.extend([copy.deepcopy(clean[sid]), noisy])
    return rows, decisions
