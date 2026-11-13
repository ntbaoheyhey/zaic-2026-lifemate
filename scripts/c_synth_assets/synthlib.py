"""Portable train-schema replay and native-message rendering. Standard library only."""

import copy
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "kit"))
from zaic_tools import Session

CATALOG = json.loads((ROOT / "tools/all_tools.json").read_text())
SPECS = {t["name"]: t for a in CATALOG["apps"] for t in a["tools"]}
SYSTEM = (ROOT / "tools/trainer-system.txt").read_text()
PREFIX = "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n"


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def normalize(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield str(key)
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def load_rows(path):
    def invalid(value):
        raise ValueError("Nonfinite JSON: " + value)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result

    return [
        json.loads(line, parse_constant=invalid, object_pairs_hook=pairs)
        for line in Path(path).read_text().splitlines()
        if line.strip()
    ]


def write_rows(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        "".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            + "\n"
            for row in rows
        )
    )


def history_calls(row):
    for turn in row.get("history", []):
        if turn["role"] == "assistant":
            yield from turn.get("tool_calls", [])


def make_env(row):
    """Same Session returned by ToolEnv; no on-disk dataset is required."""
    return Session(row["id"], copy.deepcopy(row["environment"]), CATALOG)


def replay(row, *, replay_history=True):
    env = make_env(row)
    if replay_history:
        for action in history_calls(row):
            env.call(action["name"], action["arguments"])
    before = env.get_state()
    results = [env.call(c["name"], c["arguments"]) for c in row["label"]["tool_calls"]]
    return env, before, results


def render(row, *, noisy=False):
    """Matches native_agent.build_messages + whole_messages (default flags)."""
    context = {k: v for k, v in row["context"].items() if k != "installed_apps"}
    context["installed_apps"] = list(row["context"]["installed_apps"])
    messages = [
        {
            "role": "system",
            "content": SYSTEM
            + "\nCURRENT CONTEXT:\n"
            + json.dumps(context, ensure_ascii=False, separators=(",", ":")),
        }
    ]
    for turn_index, turn in enumerate(row["history"]):
        if turn["role"] == "user":
            text = (
                turn.get("audio_text_asr", turn["audio_text"])
                if noisy
                else turn["audio_text"]
            )
            messages.append({"role": "user", "content": text})
            continue
        calls, results = turn.get("tool_calls", []), turn.get("tool_results", [])
        content = turn.get("text") or ""
        if calls:
            content += "\n[Historical actions already applied; do not replay]"
        assistant = {"role": "assistant", "content": content}
        if calls:
            assistant["tool_calls"] = [
                {"id": f"history_{turn_index}_{i}", "type": "function", "function": c}
                for i, c in enumerate(calls)
            ]
        messages.append(assistant)
        for call, result in zip(assistant.get("tool_calls", []), results, strict=True):
            messages.append(
                {
                    "role": "tool",
                    "name": call["function"]["name"],
                    "tool_call_id": call["id"],
                    "content": json.dumps(
                        result, ensure_ascii=False, separators=(",", ":")
                    ),
                }
            )
    text = row.get("audio_text_asr", row["audio_text"]) if noisy else row["audio_text"]
    messages.append({"role": "user", "content": PREFIX + text})
    first = len(messages)
    _env, _, results = replay(
        row,
        replay_history=row.get("meta", {}).get("environment_stage", "before_history")
        != "current",
    )
    for i, (call, result) in enumerate(
        zip(row["label"]["tool_calls"], results, strict=True)
    ):
        call_id = f"call_{i}_0"
        messages.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"id": call_id, "type": "function", "function": copy.deepcopy(call)}
                ],
            }
        )
        if call["name"] == "sys.ask_missing_info":
            if i != len(results) - 1:
                raise ValueError("Calls after terminal ask")
            break
        messages.append(
            {
                "role": "tool",
                "name": call["name"],
                "tool_call_id": call_id,
                "content": json.dumps(
                    result, ensure_ascii=False, separators=(",", ":")
                ),
            }
        )
    else:
        messages.append({"role": "assistant", "content": ""})
    names = {
        n for a in row["context"]["installed_apps"].values() for n in a["tools"]
    } | {"sys.ask_missing_info"}
    tools = [
        {
            "type": "function",
            "function": {
                k: SPECS[n][k]
                for k in ("name", "description", "parameters", "returns")
                if k in SPECS[n]
            },
        }
        for n in sorted(names)
    ]
    return {
        "id": row["id"] + (":noisy" if noisy else ""),
        "parent_id": row["id"],
        "kind": "noisy" if noisy else "program",
        "messages": messages,
        "tools": tools,
        "first_current_message": first,
        "function_masked": False,
        "validation_row": copy.deepcopy(row),
        "view": "noisy" if noisy else "clean",
    }
