"""CPU-only AS.1 intake of C's converted, audited synthetic batches."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from autopilot_state import locked
from v20_train_core import render_trajectory
from v21_noise import CURRENT_PREFIX
from v22_data import PUBLIC_APPS, validate_sources

from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.prompt_render import render_chat
from lifemate.run_io import atomic_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_key(row):
    text = next(
        (m.get("content") for m in reversed(row["messages"]) if m["role"] == "user"),
        None,
    )
    if not isinstance(text, str):
        raise TypeError("Missing user request text")
    text = text.removeprefix(CURRENT_PREFIX)
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def audit_pass(value):
    match = re.fullmatch(r"(\d+)/20", str(value).strip())
    return bool(match and 18 <= int(match[1]) <= 20)


def view_name(row):
    value = row.get("view", row.get("meta", {}).get("view"))
    if value is not None:
        return value
    return (
        "noisy"
        if (
            row.get("asr_source")
            or row["id"].endswith(":noisy")
            or row["kind"] == "noisy"
        )
        else "clean"
    )


def user_texts_key(row):
    return tuple(
        text_key({"messages": [message]})
        for message in row["messages"]
        if message["role"] == "user"
    )


def check_text_duplicates(rows, reference_keys):
    """Only same-parent clean/noisy views may share a current request."""
    seen = {}
    for row in rows:
        key = text_key(row)
        if not key or key in reference_keys:
            raise ValueError("Empty or duplicate normalized request/id")
        prior = seen.setdefault(key, [])
        for other in prior:
            if (
                row["parent_id"] != other["parent_id"]
                or {view_name(row), view_name(other)} != {"clean", "noisy"}
                or user_texts_key(row) == user_texts_key(other)
            ):
                raise ValueError("Duplicate normalized request outside a noisy pair")
        prior.append(row)


def call_only_render(row, tokenizer, max_tokens):
    """Preserve exact history; historical prose is context, never a target."""
    rendered = render_trajectory(
        row["messages"], row["tools"], tokenizer, context_limit=max_tokens
    )
    last_user = max(i for i, m in enumerate(row["messages"]) if m["role"] == "user")
    kept, masked = [], []
    for span in rendered["spans"]:
        index = span["message_index"]
        if index < last_user and row["messages"][index].get("content"):
            rendered["labels"][span["start"] : span["end"]] = [-100] * (
                span["end"] - span["start"]
            )
            masked.append(index)
        else:
            kept.append(span)
    if not kept or not any(x != -100 for x in rendered["labels"]):
        raise ValueError("Synthetic row has no call/EOS targets")
    rendered["spans"] = kept
    rendered["masked_history_message_indices"] = masked
    return rendered


def check_entry(entry, repo):
    if entry.get("leak_check") != "pass" or not audit_pass(entry.get("audit")):
        raise ValueError("C leak check must pass and audit must be at least 18/20")
    path = repo / entry["path"]
    if sha(path) != entry.get("sha256"):
        raise ValueError("Accepted-file SHA256 differs from C2A")
    rows = read_jsonl(path)
    if len(rows) != entry.get("rows") or not rows:
        raise ValueError("Accepted-file row count differs from C2A or is empty")
    hold_path = repo / entry["hold_path"]
    hold = read_jsonl(hold_path)
    if len(hold) != 100:
        raise ValueError("SYNTH_HOLD must contain 100 rows")
    if entry.get("hold_sha256") and sha(hold_path) != entry["hold_sha256"]:
        raise ValueError("SYNTH_HOLD differs from C's pin")
    return rows, hold, sha(hold_path)


def row_contract(row, catalog):
    validate_sources([row], [], final_all_data=True)
    if row.get("function_masked"):
        raise ValueError("Synthetic rows must retain the original catalog names")
    messages = row["messages"]
    systems = [m["content"] for m in messages if m["role"] == "system"]
    if len(systems) != 1 or "CURRENT CONTEXT:\n" not in systems[0]:
        raise ValueError("Require the existing REPLAY system/context format")
    context = json.loads(systems[0].split("CURRENT CONTEXT:\n", 1)[1])
    installed = set(context["installed_apps"])
    tools = {t["function"]["name"]: t["function"] for t in row["tools"]}
    if len(tools) != len(row["tools"]):
        raise ValueError("Duplicate tool specifications")
    for name, spec in tools.items():
        expected = {
            k: v
            for k, v in catalog.get(name, {}).items()
            if k in {"name", "description", "parameters", "returns"}
        }
        if name not in catalog or spec != expected:
            raise ValueError("Tool specification differs from the renderer catalog")
        if name.split(".")[0] not in installed | {"sys"}:
            raise ValueError("Tool specification belongs to an uninstalled app")
    required = {n for n in catalog if n.split(".")[0] in installed & PUBLIC_APPS}
    if not required <= set(tools):
        raise ValueError("Installed new-app specifications are missing")
    calls = []
    last_user = max(i for i, m in enumerate(messages) if m["role"] == "user")
    for index, message in enumerate(messages):
        if message["role"] == "tool" and message.get("name") not in tools:
            raise ValueError("Tool observation is absent from the installed catalog")
        if message["role"] != "assistant":
            continue
        if index > last_user and message.get("content") not in (None, ""):
            raise ValueError(
                "Assistant targets must contain calls or terminal EOS only"
            )
        for call in message.get("tool_calls", []):
            action = call["function"]
            if action["name"] not in tools:
                raise ValueError(
                    "Assistant calls a tool absent from the installed catalog"
                )
            args = action.get("arguments")
            if isinstance(args, str):
                args = json.loads(args)
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be an object")
            calls.append(action["name"])
    return installed & PUBLIC_APPS, calls, required


def validate_batch(rows, hold, reference_keys, catalog, tokenizer, max_tokens=16384):
    """Use the exact all-turn renderer; drop only overlength training rows."""
    deadline = time.monotonic() + 1800
    seen_ids = set()
    retained, tokens, previews, dropped = [], [], [], []
    counts = {key: Counter() for key in ("app", "family", "view", "n_calls")}
    hold_ids = {r["id"] for r in hold}
    hold_parents = {r.get("parent_id", r["id"]) for r in hold}
    if len(hold_ids) != len(hold):
        raise ValueError("Duplicate SYNTH_HOLD ids")
    hold_keys = {text_key(r) for r in hold}
    check_text_duplicates(rows, reference_keys)
    check_text_duplicates(hold, reference_keys)
    for is_hold, group in ((False, rows), (True, hold)):
        for row in group:
            if time.monotonic() > deadline:
                raise ValueError("AS.1 CPU time limit reached")
            key = text_key(row)
            if row["id"] in seen_ids:
                raise ValueError("Empty or duplicate normalized request/id")
            if not is_hold and (
                row["id"] in hold_ids
                or row.get("parent_id", row["id"]) in hold_parents
                or key in hold_keys
            ):
                raise ValueError("Training and SYNTH_HOLD overlap")
            seen_ids.add(row["id"])
            apps, calls, required = row_contract(row, catalog)
            text = render_chat(
                tokenizer,
                row["messages"],
                tools=row["tools"],
                add_generation_prompt=False,
            )
            length = len(tokenizer.encode(text, add_special_tokens=False))
            if length > max_tokens:
                if is_hold:
                    raise ValueError("SYNTH_HOLD exceeds the arm context limit")
                dropped.append({"id": row["id"], "tokens": length})
                continue
            rendered = call_only_render(row, tokenizer, max_tokens)
            system = rendered["text"].split("<|im_end|>", 1)[0]
            if any(name not in system for name in required):
                raise ValueError("Rendered system block omits new-app specifications")
            for span in rendered["spans"]:
                target = tokenizer.decode(
                    rendered["input_ids"][span["start"] : span["end"]]
                )
                remainder = re.sub(
                    r"<tool_call>.*?</tool_call>", "", target, flags=re.DOTALL
                )
                if remainder.replace("<|im_end|>", "").strip():
                    raise ValueError("Rendered assistant target contains non-call text")
            if is_hold:
                continue
            retained.append(row)
            tokens.append(
                {k: row[k] for k in ("id", "parent_id", "kind", "function_masked")}
            )
            tokens[-1].update(
                {
                    k: rendered[k]
                    for k in (
                        "input_ids",
                        "labels",
                        "spans",
                        "masked_history_message_indices",
                    )
                }
            )
            counts["app"].update(apps)
            meta = row.get("meta", row.get("validation_row", {}).get("meta", {}))
            counts["family"][row.get("family", meta.get("family", "unspecified"))] += 1
            counts["view"][view_name(row)] += 1
            counts["n_calls"][len(calls)] += 1
            if len(previews) < 5:
                previews.append(
                    {
                        "id": row["id"],
                        "tokens": length,
                        "rendered": rendered["text"],
                        "spans": rendered["spans"],
                        "masked_history_message_indices": rendered[
                            "masked_history_message_indices"
                        ],
                    }
                )
    if not retained:
        raise ValueError("No rows remain after the token limit")
    underrepresented = sorted(
        app for app in PUBLIC_APPS if counts["app"][app] / len(retained) < 0.05
    )
    if underrepresented:
        raise ValueError("Apps below 5%: " + ", ".join(underrepresented))
    return (
        retained,
        tokens,
        previews,
        {
            "rows": len(retained),
            "overlength_dropped": dropped,
            "distribution": {k: dict(v) for k, v in counts.items()},
            "rendered_examples": len(previews),
            "hold_rows": len(hold),
            "max_tokens": max_tokens,
            "history_context_only_rows": sum(
                bool(row["masked_history_message_indices"]) for row in tokens
            ),
        },
    )


def intake(repo, root, tokenizer_path, max_tokens):
    bus = repo / "outputs/handoff/v22"
    c2a = json.loads((bus / "C2A.json").read_text())
    entries = c2a.get("synth_batches", [])
    if not entries:
        return {"status": "NO_BATCH", "checked": 0, "gpu_jobs_launched": 0}
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    data = json.loads((bus / "datasets.json").read_text())
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != data["template_sha256"]
    ):
        raise ValueError("Synthetic tokenizer template differs from F4 training")
    reference = set()
    for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"):
        info = data["pools"][name]
        path = repo / info["messages"]
        if sha(path) != info["messages_sha256"]:
            raise ValueError("Reference pool differs from its pin")
        reference.update(text_key(row) for row in read_jsonl(path))
    catalog = tools_from_catalog(root, "train")
    # The public catalog is a tool specification, never a sample or transcript.
    for name, spec in tools_from_catalog(root, "public_test").items():
        if name in catalog and catalog[name] != spec:
            raise ValueError("Conflicting train/public tool specifications")
        catalog[name] = spec
    results = []
    for index, entry in enumerate(entries, 1):
        default_batch = f"b{index:02d}"
        declared = (
            entry.get("batch", default_batch) if isinstance(entry, dict) else None
        )
        valid_name = isinstance(declared, str) and re.fullmatch(r"[bc]\d+", declared)
        batch = declared if valid_name else default_batch
        entry_pin = hashlib.sha256(
            json.dumps(entry, sort_keys=True).encode()
        ).hexdigest()
        destination = bus / "synth/A-intake" / (batch + "-" + entry_pin[:12])
        report_path = destination / "report.json"
        if report_path.exists():
            report = json.loads(report_path.read_text())
            results.append(report)
            if report["status"] == "LOCAL_PASS_PENDING_PRIVATE_UPLOAD":
                reference.update(
                    text_key(row) for row in read_jsonl(destination / "messages.jsonl")
                )
            continue
        destination.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).isoformat()
        report = {
            "batch": batch,
            "dataset_batch": default_batch,
            "input_sha256": entry.get("sha256") if isinstance(entry, dict) else None,
            "time": stamp,
        }
        try:
            if not isinstance(entry, dict) or not valid_name:
                raise ValueError("Require a batch object and an optional bNN/cNN name")
            rows, hold, hold_pin = check_entry(entry, repo)
            clean, tokens, previews, detail = validate_batch(
                rows, hold, reference, catalog, tokenizer, max_tokens
            )
            for name, values in (
                ("messages.jsonl", clean),
                ("training.jsonl", tokens),
                ("rendered-5.jsonl", previews),
                ("synth-hold.jsonl", hold),
            ):
                (destination / name).write_text(
                    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in values)
                )
            report.update(
                detail,
                status="LOCAL_PASS_PENDING_PRIVATE_UPLOAD",
                hold_input_sha256=hold_pin,
                files_sha256={p.name: sha(p) for p in destination.glob("*.jsonl")},
            )
            reference.update(text_key(row) for row in clean)
        except (
            ValueError,
            KeyError,
            TypeError,
            OSError,
            AttributeError,
            IndexError,
        ) as error:
            report.update(status="REJECTED", reason=str(error))
            with locked(bus / "A2C.json"):
                reply = json.loads((bus / "A2C.json").read_text())
                feedback = reply.setdefault("synth_feedback", [])
                feedback.append(
                    {**report, "action": "Skip this batch; other A work continues"}
                )
                atomic_json(bus / "A2C.json", reply)
        atomic_json(report_path, report)
        results.append(report)
    return {"batches": results, "gpu_jobs_launched": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=16384)
    args = parser.parse_args()
    if not 0 < args.max_tokens <= 16384:
        parser.error("max-tokens must be in 1..16384")
    print(json.dumps(intake(args.repo, args.root, args.tokenizer, args.max_tokens)))


if __name__ == "__main__":
    main()
