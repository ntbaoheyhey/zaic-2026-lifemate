"""Fail-closed CPU validation; linguistic correctness still requires intake audit."""

import argparse
import copy
import difflib
import hashlib
import json
import multiprocessing as mp
import os
import re
import time
from collections import Counter, defaultdict

from synthlib import (
    ROOT,
    SPECS,
    canonical,
    load_rows,
    make_env,
    normalize,
    render,
    strings,
    write_rows,
)


class Reject(Exception):
    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail


def require(condition, code, detail=""):
    if not condition:
        raise Reject(code, detail)


def strict_value(value, schema, path):
    kind = schema.get("type")
    types = {
        "object": dict,
        "array": list,
        "string": str,
        "integer": int,
        "boolean": bool,
    }
    if kind in types:
        require(type(value) is types[kind], "ARG_TYPE", path)
    if kind == "number":
        require(type(value) in (int, float), "ARG_TYPE", path)
    if "enum" in schema:
        require(
            any(type(value) is type(v) and value == v for v in schema["enum"]),
            "ARG_ENUM",
            path,
        )
    if kind == "object":
        props = schema.get("properties", {})
        require(set(value) <= set(props), "ARG_EXTRA", path)
        require(set(schema.get("required", [])) <= set(value), "ARG_REQUIRED", path)
        for key, child in value.items():
            strict_value(child, props[key], path + "." + key)
    if kind == "array":
        for child in value:
            strict_value(child, schema.get("items", {}), path + "[]")


def check_call(env, call, allowed):
    require(
        isinstance(call, dict) and set(call) == {"name", "arguments"}, "CALL_SCHEMA"
    )
    name, args = call["name"], call["arguments"]
    require(isinstance(name, str) and name in SPECS, "TOOL_UNKNOWN")
    require(name in allowed, "TOOL_NOT_INSTALLED", name)
    strict_value(args, SPECS[name]["parameters"], name)
    check = env.validate(name, args)
    require(check["ok"], "ARG_CONSTRAINT", str(check.get("error")))
    if name == "sys.ask_missing_info":
        target = args["tool_name"]
        require(target in allowed and target in SPECS and target != name, "ASK_TARGET")
        require(
            bool(args["params"]) and len(set(args["params"])) == len(args["params"]),
            "ASK_PARAMS",
        )
        require(
            set(args["params"])
            <= set(SPECS[target]["parameters"].get("properties", {})),
            "ASK_PARAMS",
        )
    result = env.call(name, args)
    require(
        result.get("ok") is True
        and not result.get("error")
        and result.get("done") is not False,
        "REPLAY_ERROR",
        name,
    )
    return result


def atoms(value):
    if isinstance(value, dict):
        return (
            set().union(
                *(
                    atoms(v)
                    for k, v in value.items()
                    if k not in {"ok", "done", "message"}
                )
            )
            if value
            else set()
        )
    if isinstance(value, list):
        return set().union(*(atoms(v) for v in value)) if value else set()
    if isinstance(value, str) and len(value.strip()) >= 2:
        return {("str", value)}
    if type(value) in (int, float):
        return {("num", value)}
    return set()


def read_contract(row, index, result, calls):
    uses = row.get("meta", {}).get("read_uses", [])
    for use in uses:
        if use.get("call") != index:
            continue
        purpose = use.get("purpose")
        require(purpose in {"condition", "report", "clarify"}, "READ_CONTRACT")
        if purpose == "report":
            require(bool(use.get("explanation")), "READ_CONTRACT")
            return True
        value = result
        try:
            for key in use["path"]:
                value = value[key]
        except (KeyError, TypeError, IndexError):
            raise Reject("READ_CONTRACT", "Invalid result path") from None
        op, expected = use.get("op"), use.get("value")
        if op == "length_eq":
            decision = isinstance(value, (list, dict, str)) and len(value) == expected
        elif op == "eq":
            decision = value == expected
        elif op == "gte":
            decision = (
                type(value) in (int, float)
                and type(expected) in (int, float)
                and value >= expected
            )
        else:
            raise Reject("READ_CONTRACT", "Unsupported predicate")
        require(
            type(use.get("decision")) is bool and decision == use["decision"],
            "READ_CONTRACT",
            "Predicate mismatch",
        )
        require(bool(use.get("explanation")), "READ_CONTRACT")
        if purpose == "clarify":
            require(
                any(c["name"] == "sys.ask_missing_info" for c in calls[index + 1 :]),
                "READ_CONTRACT",
            )
        return True
    return False


def check_row(row, *, reference=False):
    require(isinstance(row, dict), "SCHEMA")
    required = {
        "id",
        "audio_text",
        "context",
        "history",
        "environment",
        "label",
        "meta",
    }
    require(required <= set(row), "FIELD_MISSING", str(sorted(required - set(row))))
    require(
        set(row)
        <= required
        | {"audio", "audio_text_asr", "state_hash_final", "history_environment"},
        "FIELD_EXTRA",
    )
    require(isinstance(row["id"], str) and bool(row["id"]), "ID")
    require(
        isinstance(row["audio_text"], str) and bool(row["audio_text"].strip()), "TEXT"
    )
    require(
        isinstance(row["meta"], dict) and isinstance(row["history"], list), "SCHEMA"
    )
    for value in strings(row):
        # The official app namespace is permitted; dataset identifiers are not.
        require(
            not re.search(
                r"(?:public_|private_)",
                value.replace("public_transit", "transit"),
                re.IGNORECASE,
            ),
            "LEAK_STRING",
        )
    if "audio_text_asr" in row:
        require(
            isinstance(row["audio_text_asr"], str)
            and bool(row["audio_text_asr"].strip()),
            "NOISY_TEXT",
        )
    context = row["context"]
    require(
        isinstance(context, dict) and isinstance(context.get("installed_apps"), dict),
        "CONTEXT",
    )
    require(
        isinstance(context.get("current_time"), str)
        and isinstance(context.get("timezone"), str),
        "CONTEXT",
    )
    allowed = {"sys.ask_missing_info"}
    for app, entry in context["installed_apps"].items():
        require(
            isinstance(entry, dict) and isinstance(entry.get("tools"), list),
            "INSTALLED_SCHEMA",
        )
        for name in entry["tools"]:
            require(name in SPECS and name.split(".")[0] == app, "INSTALLED_TOOL")
            allowed.add(name)
    environment = row["environment"]
    require(
        isinstance(environment, dict) and isinstance(environment.get("_meta"), dict),
        "ENVIRONMENT",
    )
    require(
        set(environment["_meta"].get("tools", [])) | {"sys.ask_missing_info"}
        == allowed,
        "ENV_TOOLS",
    )
    require(
        environment["_meta"].get("current_time") == context["current_time"], "ENV_TIME"
    )
    require(
        set(environment) - {"_meta", "sys"} <= set(context["installed_apps"]),
        "ENV_APPS",
    )
    stage = row["meta"].get("environment_stage", "before_history")
    require(stage in {"before_history", "current"}, "ENV_STAGE")
    env = make_env(row)
    if stage == "current" and row["history"] and not reference:
        require(
            isinstance(row.get("history_environment"), dict), "HISTORY_BASE_REQUIRED"
        )
        base = copy.deepcopy(row)
        base["environment"] = row["history_environment"]
        env = make_env(base)
    for turn in row["history"]:
        require(
            isinstance(turn, dict) and turn.get("role") in {"user", "assistant"},
            "HISTORY_SCHEMA",
        )
        if turn["role"] == "user":
            require(
                isinstance(turn.get("audio_text"), str)
                and bool(turn["audio_text"].strip()),
                "HISTORY_TEXT",
            )
            if "audio_text_asr" in turn:
                require(
                    isinstance(turn["audio_text_asr"], str)
                    and bool(turn["audio_text_asr"].strip()),
                    "NOISY_TEXT",
                )
            continue
        calls, stored = turn.get("tool_calls", []), turn.get("tool_results", [])
        require(
            isinstance(calls, list)
            and isinstance(stored, list)
            and len(calls) == len(stored),
            "HISTORY_RESULTS",
        )
        if stage == "current" and reference:
            continue  # Verified original train snapshot is already post-history.
        for call, expected in zip(calls, stored, strict=True):
            result = check_call(env, call, allowed)
            require(canonical(result) == canonical(expected), "HISTORY_RESULT_MISMATCH")
    if stage == "current" and row["history"] and not reference:
        require(
            canonical(env.get_state()) == canonical(make_env(row).get_state()),
            "HISTORY_STATE_MISMATCH",
        )
        env = make_env(row)
    before = env.get_state()
    label = row["label"]
    require(
        isinstance(label, dict) and isinstance(label.get("tool_calls"), list),
        "LABEL_SCHEMA",
    )
    calls = label["tool_calls"]
    require(len(calls) <= 100 and len(row["history"]) <= 100, "SIZE_LIMIT")
    keys = [canonical(call) for call in calls]
    if not reference:
        require(len(keys) == len(set(keys)), "DUPLICATE_CALL")
    results, writes = [], []
    for index, call in enumerate(calls):
        result = check_call(env, call, allowed)
        results.append(result)
        if call["name"] == "sys.ask_missing_info":
            require(index == len(calls) - 1, "ASK_NOT_TERMINAL")
        elif SPECS[call["name"]].get("kind") == "write":
            writes.append(index)
    if "tool_results" in label:
        require(
            canonical(label["tool_results"]) == canonical(results),
            "LABEL_RESULT_MISMATCH",
        )
    expected_hash = row.get("state_hash_final", label.get("state_hash_final"))
    require(
        isinstance(expected_hash, str) and re.fullmatch(r"[a-f0-9]{64}", expected_hash),
        "HASH_REQUIRED",
    )
    require(env.get_state_hash() == expected_hash, "STATE_HASH")
    if "final_state" in label:
        require(isinstance(label["final_state"], dict), "FINAL_STATE")
        for app, state in label["final_state"].items():
            require(
                canonical(env.get_state().get(app)) == canonical(state), "FINAL_STATE"
            )
    final = canonical(env.get_state())
    if not reference:
        require(
            (final != canonical(before)) if writes else (final == canonical(before)),
            "STATE_CHANGE",
        )
        for index in writes:
            # Raw state comparison retains free text that the official hash drops.
            altered = copy.deepcopy(row)
            altered["environment"] = {"_meta": environment["_meta"], **before}
            trial = make_env(altered)
            for i, call in enumerate(calls):
                if i != index:
                    trial.call(call["name"], call["arguments"])
            require(
                canonical(trial.get_state()) != final, "REDUNDANT_WRITE", str(index)
            )
        for i, (call, result) in enumerate(zip(calls, results, strict=True)):
            if SPECS[call["name"]].get("kind") != "read":
                continue
            future = [c["arguments"] for c in calls[i + 1 :]]
            used = bool(atoms(result) & atoms(future))
            require(used or read_contract(row, i, result, calls), "UNUSED_READ", str(i))
    apps = sorted({c["name"].split(".")[0] for c in calls} - {"sys"}) or sorted(
        context["installed_apps"]
    )
    family = (
        "empty"
        if not calls
        else "write"
        if writes
        else "ask"
        if calls[-1]["name"] == "sys.ask_missing_info"
        else "read"
    )
    return {"apps": apps, "family": family}


def worker(item):
    row, fmt = item
    try:
        source = row if fmt == "teammate" else row.get("validation_row")
        require(isinstance(source, dict), "TRAINER_REPLAY_SIDECAR")
        info = check_row(source)
        if fmt == "trainer":
            expected = render(source, noisy=row.get("view") == "noisy")
            require(
                all(
                    row.get(k) == expected[k]
                    for k in (
                        "messages",
                        "tools",
                        "first_current_message",
                        "id",
                        "parent_id",
                        "kind",
                    )
                ),
                "TRAINER_RENDER_MISMATCH",
            )
        return {"pass": True, **info}
    except Reject as exc:
        return {"pass": False, "reason": exc.code, "detail": exc.detail}
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OverflowError,
    ) as exc:
        return {
            "pass": False,
            "reason": "MALFORMED_OR_EXCEPTION",
            "detail": type(exc).__name__ + ": " + str(exc),
        }


def sentences(text):
    return [normalize(s) for s in re.split(r"[.!?\n]+", text) if normalize(s)]


def batch(rows, fmt="teammate", jobs=4):
    started = time.perf_counter()
    if jobs == 1:
        results = list(map(worker, ((r, fmt) for r in rows)))
    else:
        with mp.get_context("spawn").Pool(jobs) as pool:
            results = pool.map(worker, ((r, fmt) for r in rows), chunksize=32)
    train_hashes = set(
        json.loads((ROOT / "tools/train-sentence-hashes.json").read_text())
    )
    seen, ids, buckets = {}, set(), defaultdict(list)
    for row, result in zip(rows, results, strict=True):
        if not result["pass"]:
            continue
        source = row if fmt == "teammate" else row["validation_row"]
        text = normalize(source["audio_text"])
        reason = None
        if row["id"] in ids:
            reason = "DUPLICATE_ID"
        elif text in seen:
            prior_source, prior_views = seen[text]
            if not (
                fmt == "trainer"
                and canonical(source) == prior_source
                and row.get("view") in {"clean", "noisy"}
                and row["view"] not in prior_views
            ):
                reason = "DUPLICATE_TEXT"
        elif any(
            hashlib.sha256(s.encode()).hexdigest() in train_hashes
            for s in sentences(source["audio_text"])
        ):
            reason = "TRAIN_SENTENCE"
        else:
            tokens = set(text.split())
            candidates = {old for token in tokens for old in buckets[token]}
            for old in candidates:
                old_tokens = set(old.split())
                if (
                    len(tokens & old_tokens) / max(1, len(tokens | old_tokens)) >= 0.8
                    and difflib.SequenceMatcher(None, text, old).ratio() >= 0.90
                ):
                    reason = "NEAR_DUPLICATE_TEXT"
                    break
        if reason:
            result.update({"pass": False, "reason": reason})
        else:
            ids.add(row["id"])
            if text not in seen:
                seen[text] = (canonical(source), set())
                for token in set(text.split()):
                    buckets[token].append(text)
            seen[text][1].add(row.get("view", "clean"))
    counts = Counter(r["reason"] for r in results if not r["pass"])
    if not rows:
        counts["EMPTY_BATCH"] = 1
    per = Counter((app, r["family"]) for r in results if r["pass"] for app in r["apps"])
    elapsed = time.perf_counter() - started
    return results, {
        "status": "PASS" if not counts else "FAIL",
        "rows": len(rows),
        "accepted": sum(r["pass"] for r in results),
        "reason_counts": dict(counts),
        "per_app_family": [
            {"app": a, "family": f, "rows": n} for (a, f), n in sorted(per.items())
        ],
        "seconds": elapsed,
        "samples_per_second": len(rows) / max(elapsed, 1e-9),
        "workers": jobs,
        "semantic_audit_required": True,
    }


def selftest():
    train = load_rows(ROOT / "examples/train-30.jsonl")
    for row in train:
        check_row(row, reference=True)
    rows = load_rows(ROOT / "examples/synth-format-5.jsonl")
    for row in rows:
        result = worker((row, "trainer"))
        require(result["pass"], "SELFTEST", str(result))
    original = rows[0]["validation_row"]
    bad = copy.deepcopy(original)
    bad["state_hash_final"] = "0" * 64
    require(worker((bad, "teammate")).get("reason") == "STATE_HASH", "SELFTEST_HASH")
    bad = copy.deepcopy(original)
    bad["label"]["tool_calls"][0]["arguments"]["unexpected"] = "x"
    require(worker((bad, "teammate")).get("reason") == "ARG_EXTRA", "SELFTEST_EXTRA")
    print(
        json.dumps(
            {
                "status": "PASS",
                "train_reference_rows": len(train),
                "trainer_rows": len(rows),
                "negative_checks": 2,
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?")
    parser.add_argument("--format", choices=("teammate", "trainer"), default="teammate")
    parser.add_argument("--output", default="accepted.jsonl")
    parser.add_argument("--report", default="validation-report.json")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    if not args.input or args.jobs < 1:
        parser.error("input and positive --jobs required")
    try:
        rows = load_rows(args.input)
    except (ValueError, UnicodeError) as exc:
        write_rows(args.output, [])
        report = {
            "status": "FAIL",
            "accepted": 0,
            "reason_counts": {"JSON_PARSE": 1},
            "detail": str(exc),
        }
    else:
        results, report = batch(rows, args.format, args.jobs)
        write_rows(
            args.output,
            [r for r, result in zip(rows, results, strict=True) if result["pass"]],
        )
        report["rejected"] = [
            {
                "line": i + 1,
                "id": row.get("id") if isinstance(row, dict) else None,
                **result,
            }
            for i, (row, result) in enumerate(zip(rows, results, strict=True))
            if not result["pass"]
        ]
    from pathlib import Path

    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        json.dumps(
            {k: v for k, v in report.items() if k != "rejected"}, ensure_ascii=False
        )
    )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
