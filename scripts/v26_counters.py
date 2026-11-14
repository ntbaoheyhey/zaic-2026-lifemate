"""Label-free v26-C counters. Never load labels or public environment state.

The spurious-write metric is a lexical proxy, not a correctness judgement.
Only executed calls count. Text matching uses request/history ASR plus assistant
history prose, never current tool results, installed apps or model proposals.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ASK = "sys.ask_missing_info"
# Each phrase must occur in the corresponding catalog description. App IDs are
# also accepted. This fixed list was selected from the tool catalog only.
DESCRIPTION_KEYWORDS = {
    "smart_home": ["đèn", "quạt", "điều hoà", "rèm", "ổ cắm"],
    "alarm": ["báo thức"],
    "reminders": ["nhắc"],
    "calendar": ["sự kiện", "cuộc hẹn", "lịch họp"],
    "notes": ["ghi chú"],
    "tasks": ["công việc"],
    "contacts": ["người", "số điện thoại", "quan hệ"],
    "phone": ["gọi", "thoại", "liên hệ"],
    "sms": ["nhắn tin", "sms"],
    "chat_ott": ["nhắn tin", "gửi ảnh", "vị trí", "gọi nhóm", "chat"],
    "email": ["email"],
    "banking": ["số dư", "giao dịch", "chuyển khoản", "tiết kiệm"],
    "ewallet": ["ví điện tử", "nạp", "chuyển", "thanh toán qr"],
    "bill_payment": ["điện", "nước", "internet", "truyền hình", "học phí"],
    "stocks": ["cổ phiếu", "danh mục", "đặt lệnh"],
    "weather": ["dự báo", "hiện tại"],
    "gold_price": ["vàng", "sjc", "nhẫn"],
    "fuel_price": ["xăng", "dầu"],
    "translator": ["dịch", "ngôn ngữ"],
    "maps": ["địa điểm", "chỉ đường", "di chuyển"],
    "food_delivery": ["quán", "món", "giao tận nơi"],
    "grocery": ["thực phẩm", "siêu thị"],
    "recipes": ["công thức", "nguyên liệu"],
    "ride_hailing": ["xe máy", "ô tô"],
    "public_transit": ["tuyến", "giờ chạy", "nạp thẻ"],
    "parking": ["chỗ đỗ"],
    "flights": ["vé máy bay"],
    "train_bus_tickets": ["tàu hoả", "xe khách"],
    "ecommerce": ["thương mại điện tử"],
    "shopping_list": ["danh sách", "đồ cần mua"],
    "music": ["nhạc", "playlist"],
    "tv": ["kênh", "phát sóng", "ghi hình"],
    "event_tickets": ["ca nhạc", "kịch", "phim", "thể thao", "triển lãm"],
    "habit_tracker": ["thói quen", "chuỗi ngày"],
    "pantry": ["bếp", "đồ còn", "đã dùng"],
}


def normalized(value):
    value = unicodedata.normalize("NFKD", value.casefold().replace("đ", "d"))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", value))


def contains(text, phrase):
    return f" {phrase} " in f" {text} "


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_rows(paths):
    result = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            key = row.get("id")
            if not isinstance(key, str) or not key or key in result:
                raise ValueError("Missing or duplicate row ID")
            result[key] = row
    if not result:
        raise ValueError("Empty JSONL input")
    return result


def catalog_tools(catalog):
    result = {}
    for app in catalog["apps"]:
        for tool in app["tools"]:
            if tool["name"] in result:
                raise ValueError("Duplicate tool name in catalog")
            result[tool["name"]] = {**tool, "app": app["id"]}
    return result


def app_keywords(catalog):
    result = {}
    for app in catalog["apps"]:
        app_id, description = app["id"], normalized(app.get("description", ""))
        selected = DESCRIPTION_KEYWORDS.get(app_id)
        if selected is None:
            # Unseen catalog apps use whole description clauses, never words
            # harvested from public requests or successful predictions.
            selected = re.split(r"[,;:/()]", app.get("description", ""))
        phrases = {normalized(s) for s in selected if normalized(s)}
        if any(not contains(description, phrase) for phrase in phrases):
            raise ValueError("Keyword is not supported by catalog description")
        phrases.add(normalized(app_id))
        result[app_id] = sorted(phrases)
    return result


def executed(trace):
    events = trace.get("trace")
    if not isinstance(events, list):
        raise TypeError("Trace has no event list")
    return [event for event in events if isinstance(event.get("executed"), dict)]


def aligned_events(trace, calls):
    events = executed(trace)
    actual = [event["executed"] for event in events]
    if actual == calls:
        return events, 0
    if not (
        (trace.get("watchdog_fired") or trace.get("timed_out"))
        and actual == calls[: len(actual)]
    ):
        raise ValueError("Executed trace calls differ from prediction calls")
    # A hard watchdog may retain the call journal but lose result events.
    # Published calls are counted; their read outcomes remain unknown.
    missing = calls[len(actual) :]
    return events + [
        {"executed": call, "result_missing": True} for call in missing
    ], len(missing)


def lists_in(result):
    if isinstance(result, list):
        return [result]
    if isinstance(result, dict):
        return [items for value in result.values() for items in lists_in(value)]
    return []


def empty_read(event, tools):
    call, result = event["executed"], event.get("result")
    arrays = lists_in(result)
    return (
        tools[call["name"]]["kind"] == "read"
        and isinstance(result, dict)
        and result.get("ok") is True
        and bool(arrays)
        and not any(arrays)
    )


def request_history_text(sample, trace):
    """Return text and missing user-clip count; never inspect context or labels."""
    segments = trace.get("asr_segments", [])
    transcript = {}
    for segment in segments:
        if not isinstance(segment.get("audio"), str) or not isinstance(
            segment.get("text"), str
        ):
            raise TypeError("Invalid ASR segment")
        key = segment["audio"]
        if key in transcript and transcript[key] != segment["text"]:
            raise ValueError("Conflicting ASR transcripts for a clip")
        transcript[key] = segment["text"]
    text, missing = [], 0
    for turn in [
        *sample.get("history", []),
        {"role": "user", "audio": sample["audio"]},
    ]:
        if turn.get("role") == "user":
            if turn.get("audio") in transcript:
                text.append(transcript[turn["audio"]])
            else:
                missing += 1
        elif turn.get("role") == "assistant" and isinstance(turn.get("text"), str):
            text.append(turn["text"])
    return normalized(" ".join(text)), missing


def recovery_counts(trace):
    fired = nonempty = unknown = 0
    for event in trace["trace"]:
        if "controller_recovery" not in event:
            continue
        value = event["controller_recovery"]
        records = value if isinstance(value, list) else [value]
        for record in records:
            if not isinstance(record, dict) or not isinstance(
                record.get("fired"), bool
            ):
                raise TypeError(
                    "controller_recovery requires an explicit fired boolean"
                )
            if not record["fired"]:
                continue
            fired += 1
            # D may record a result or an explicit boolean. Missing evidence is
            # unknown, never a successful recovery or a silent zero.
            success = record.get("produced_nonempty_list")
            if success is not None and not isinstance(success, bool):
                raise ValueError("Invalid recovery produced_nonempty_list")
            if success is None and isinstance(record.get("result"), dict):
                success = record["result"].get("ok") is True and any(
                    bool(items) for items in lists_in(record["result"])
                )
            if success is None:
                unknown += 1
            else:
                nonempty += int(success)
    return fired, nonempty, unknown


def summarize(
    predictions, traces, samples, catalog, seen_apps, reference=None, hardware="unknown"
):
    ids = set(predictions)
    if ids != set(traces) or not ids <= set(samples):
        raise ValueError("Prediction, trace and input coverage differ")
    if reference is not None and ids != set(reference):
        raise ValueError("Reference coverage differs")
    tools, keywords = catalog_tools(catalog), app_keywords(catalog)
    count = Counter()
    groups = {"overall": [], "new_apps": [], "seen_apps": []}
    for key, prediction in predictions.items():
        trace, sample = traces[key], samples[key]
        calls = prediction.get("tool_calls")
        if not isinstance(calls, list):
            raise TypeError("Prediction has no actual call list")
        events, missing_events = aligned_events(trace, calls)
        count["trace_event_gap_samples"] += bool(missing_events)
        count["missing_result_events"] += missing_events
        if any(call.get("name") not in tools for call in calls):
            raise ValueError("Executed tool is absent from catalog")
        if "executed_call_count" in trace and trace["executed_call_count"] != len(
            calls
        ):
            raise ValueError("Executed call count differs from actual calls")
        groups["overall"].append(key)
        group = (
            "new_apps"
            if set(sample["context"]["installed_apps"]) - seen_apps
            else "seen_apps"
        )
        groups[group].append(key)
        count["samples"] += 1
        count["empty_predictions"] += not calls
        final_ask = bool(calls) and calls[-1]["name"] == ASK
        count["final_asks"] += final_ask
        count["read_only_stops"] += bool(calls) and all(
            tools[call["name"]]["kind"] == "read" for call in calls
        )
        text, missing = request_history_text(sample, trace)
        count["samples_missing_asr"] += bool(missing)
        count["missing_asr_clips"] += missing
        had_empty = asked_after_empty = sample_proxy = unknown_read = False
        for event in events:
            call = event["executed"]
            spec = tools[call["name"]]
            if spec["kind"] == "write":
                count["write_calls"] += 1
                mentioned = any(
                    contains(text, phrase) for phrase in keywords[spec["app"]]
                )
                unknown = bool(missing) and not mentioned
                unmentioned = not mentioned and not unknown
                count["write_app_mention_unknown"] += unknown
                count["write_app_unmentioned"] += unmentioned
                count["write_after_empty_read"] += had_empty
                count["write_after_empty_unknown"] += unknown_read and not had_empty
                proxy = unmentioned or had_empty
                count["spurious_write_proxy"] += proxy
                count["spurious_write_proxy_unknown"] += not proxy and (
                    unknown or unknown_read
                )
                sample_proxy |= proxy
            if call["name"] == ASK and had_empty:
                asked_after_empty = True
            is_empty = empty_read(event, tools)
            if spec["kind"] == "read" and event.get("result_missing"):
                unknown_read = True
                count["read_result_unknown"] += 1
            count["empty_read_calls"] += is_empty
            had_empty |= is_empty
            if spec["app"] == "translator":
                count["translator_calls"] += 1
                result = event.get("result", {})
                original = call.get("arguments", {}).get("text")
                translation = (
                    result.get("translation") if isinstance(result, dict) else None
                )
                if not isinstance(original, str) or not isinstance(translation, str):
                    count["translator_comparison_unknown"] += 1
                else:
                    clean = lambda value: " ".join(
                        unicodedata.normalize("NFC", value).split()
                    )
                    count["translator_unchanged"] += clean(original) == clean(
                        translation
                    )
        count["empty_read_samples"] += had_empty
        count["empty_then_ask"] += asked_after_empty
        count["spurious_write_proxy_samples"] += sample_proxy
        fired, recovered, unknown = recovery_counts(trace)
        count["recovery_fired"] += fired
        count["recovery_nonempty"] += recovered
        count["recovery_result_unknown"] += unknown
        count["recovery_unobserved_samples"] += bool(missing_events)
        elapsed = trace.get("elapsed_seconds")
        if (
            not isinstance(elapsed, (int, float))
            or isinstance(elapsed, bool)
            or not math.isfinite(elapsed)
            or elapsed < 0
        ):
            raise ValueError("Missing or invalid end-to-end timing")
        count["samples_over_27_5s"] += elapsed > 27.5
        watchdog = trace.get("watchdog_seconds")
        if watchdog != 50:
            count["samples_without_50s_watchdog"] += 1
        elif (
            trace.get("timed_out")
            or trace.get("watchdog_fired")
            or trace.get("stop_reason") in {"timeout", "hard_timeout"}
        ):
            count["timeouts_at_50s_observed"] += 1
    fields = [
        "samples",
        "empty_read_samples",
        "empty_read_calls",
        "empty_then_ask",
        "read_only_stops",
        "final_asks",
        "empty_predictions",
        "recovery_fired",
        "recovery_nonempty",
        "recovery_result_unknown",
        "write_calls",
        "write_app_unmentioned",
        "write_app_mention_unknown",
        "write_after_empty_read",
        "spurious_write_proxy",
        "spurious_write_proxy_samples",
        "translator_calls",
        "translator_unchanged",
        "translator_comparison_unknown",
        "samples_over_27_5s",
        "samples_without_50s_watchdog",
        "timeouts_at_50s_observed",
        "samples_missing_asr",
        "missing_asr_clips",
        "trace_event_gap_samples",
        "missing_result_events",
        "read_result_unknown",
        "write_after_empty_unknown",
        "spurious_write_proxy_unknown",
        "recovery_unobserved_samples",
    ]
    result = {field: count[field] for field in fields}
    result["timeouts_at_50s"] = (
        None
        if count["samples_without_50s_watchdog"]
        else count["timeouts_at_50s_observed"]
    )
    result["samples_over_27_5s_on_t4"] = (
        count["samples_over_27_5s"] if hardware == "t4" else None
    )
    result["identity"] = {}
    for group, group_ids in groups.items():
        identical = (
            sum(
                predictions[key]["tool_calls"] == reference[key]["tool_calls"]
                for key in group_ids
            )
            if reference is not None
            else None
        )
        result["identity"][group] = {
            "samples": len(group_ids),
            "identical": identical,
            "pct": round(100 * identical / len(group_ids), 4)
            if identical is not None and group_ids
            else None,
        }
    return result, keywords


def reference_predictions(paths):
    """Prefer sibling predictions, checked against reference execution events."""
    traces = read_rows(paths)
    predictions = {}
    for path in paths:
        path = Path(path)
        sibling = path.with_name(path.name.replace(".traces.jsonl", ".jsonl"))
        if sibling == path or not sibling.is_file():
            raise ValueError("Reference traces require their sibling prediction JSONL")
        for key, row in read_rows([sibling]).items():
            if key in predictions:
                raise ValueError("Duplicate reference prediction ID")
            predictions[key] = row
    if set(predictions) != set(traces):
        raise ValueError("Reference trace/prediction coverage differs")
    for key, row in predictions.items():
        aligned_events(traces[key], row["tool_calls"])
    return predictions


MD_FIELDS = [
    ("Samples", "samples"),
    ("Empty read", "empty_read_samples"),
    ("Empty→ask", "empty_then_ask"),
    ("Read only", "read_only_stops"),
    ("Final ask", "final_asks"),
    ("Empty pred", "empty_predictions"),
    ("Recovery fired", "recovery_fired"),
    ("Recovery nonempty", "recovery_nonempty"),
    ("Write app absent", "write_app_unmentioned"),
    ("Write after empty", "write_after_empty_read"),
    ("Spurious union", "spurious_write_proxy"),
    ("Translator unchanged", "translator_unchanged"),
    ("T4 >27.5s", "samples_over_27_5s_on_t4"),
    ("Timeouts@50", "timeouts_at_50s"),
    ("Trace gaps", "trace_event_gap_samples"),
    ("Proxy unknown", "spurious_write_proxy_unknown"),
]


def markdown_header():
    labels = [
        "File",
        *[label for label, _ in MD_FIELDS],
        "Identity %",
        "New %",
        "Seen %",
        "Report",
    ]
    return (
        "| "
        + " | ".join(labels)
        + " |\n| "
        + " | ".join(["---"] * len(labels))
        + " |\n"
    )


def markdown_row(report):
    metrics = report["counters"]
    values = [report["file"], *[metrics[key] for _, key in MD_FIELDS]]
    values += [
        metrics["identity"][group]["pct"]
        for group in ["overall", "new_apps", "seen_apps"]
    ]
    values.append(report.get("report", "stdout"))
    return (
        "| "
        + " | ".join(
            "NA" if value is None else str(value).replace("|", "\\|")
            for value in values
        )
        + " |"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("traces", type=Path, nargs="+")
    parser.add_argument("--ref", type=Path, nargs="+")
    parser.add_argument(
        "--data-root", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT")
    )
    parser.add_argument("--hardware", choices=["t4", "unknown"], default="unknown")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--markdown-out", type=Path)
    args = parser.parse_args()
    if args.data_root is None:
        parser.error("Set LIFEMATE_DATA_ROOT or pass --data-root")
    root = args.data_root
    catalog_path = root / "public_test/public_test_tools_catalog.json"
    seen_path = root / "train/train_tools_catalog.json"
    sample_path = root / "public_test/public_test.jsonl"
    catalog = json.loads(catalog_path.read_text())
    seen_apps = {app["id"] for app in json.loads(seen_path.read_text())["apps"]}
    predictions, traces = read_rows([args.public]), read_rows(args.traces)
    samples = read_rows([sample_path])
    if set(predictions) != set(samples):
        parser.error("Public file must cover the complete public input")
    reference = reference_predictions(args.ref) if args.ref else None
    counters, keywords = summarize(
        predictions, traces, samples, catalog, seen_apps, reference, args.hardware
    )
    report = {
        "version": "v26-C0.2",
        "time": datetime.now(timezone.utc).isoformat(),
        "scope": "Label-free aggregate diagnostics only; not a training artifact or correctness score",
        "file": str(args.public),
        "sha256": digest(args.public),
        "traces": [{"path": str(path), "sha256": digest(path)} for path in args.traces],
        "reference_traces": [
            {"path": str(path), "sha256": digest(path)} for path in args.ref or []
        ],
        "catalog_sha256": digest(catalog_path),
        "seen_catalog_sha256": digest(seen_path),
        "public_input_sha256": digest(sample_path),
        "script_sha256": digest(__file__),
        "hardware": args.hardware,
        "hardware_basis": "caller-declared; no local GPU benchmark",
        "counters": counters,
        "app_keywords": keywords,
        "definitions": {
            "empty_read": "Successful read whose returned arrays are all empty; errors/scalars do not qualify",
            "empty_then_ask": "Sample with an executed ask after a successful empty read in the same trace",
            "read_only_stops": "Nonempty actual call list consisting entirely of catalog read tools",
            "spurious_write_proxy": "Union of app-unmentioned writes and writes after any earlier successful empty read in the sample",
            "mention": "Token-boundary, case/accent-insensitive catalog phrases in current/history ASR or assistant history prose",
            "missing_asr": "Absent transcript clips make unmentioned status unknown; known mentions and after-empty observations remain measured",
            "trace_gaps": "Watchdog-retained prediction calls without result events are explicit gaps. Outcome-dependent counters are observed lower bounds; missing results and proxy unknown calls are reported separately",
            "identity": "Exact ordered tool-call list, JSON object key order ignored; no state hashes or labels",
            "new_apps": "Input installed_apps contains at least one app absent from the train catalog",
            "translator_unchanged": "NFC and whitespace-normalized input text equals returned translation; case preserved",
            "recovery": "One explicit fired controller_recovery record per recovery attempt; absent baseline events count zero",
            "timing": "Trace elapsed_seconds including dispatch/cleanup; timeouts@50 needs recorded 50-second watchdog",
        },
    }
    if args.json_out:
        report["report"] = str(args.json_out)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
    row = markdown_row(report)
    if args.markdown_out:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        exists = args.markdown_out.exists()
        with args.markdown_out.open("a") as stream:
            if not exists:
                stream.write(markdown_header())
            stream.write(row + "\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    print(row)


if __name__ == "__main__":
    main()
