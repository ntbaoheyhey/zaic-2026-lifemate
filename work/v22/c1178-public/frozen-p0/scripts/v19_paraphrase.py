"""Request-only paraphrases with exact slot preservation and frozen ancestry."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

from v19_family_holdout import families, partition_tasks

NUMBER = re.compile(r"(?<!\w)\d+(?:[.,:/-]\d+)*(?!\w)")
STYLES = (
    "Nói tự nhiên, ngắn gọn như nhắn cho trợ lý.",
    "Đổi trật tự diễn đạt nhưng giữ nguyên thứ tự hành động được yêu cầu.",
    "Nói thân mật, dùng cách diễn đạt đời thường.",
    "Nói lịch sự, rõ ràng và trực tiếp.",
    "Nói như đang trao đổi bằng giọng nói với trợ lý.",
    "Đổi cấu trúc câu và từ nối, không thêm nhu cầu mới.",
    "Dùng câu ngắn, không lược bỏ chi tiết hoặc điều kiện.",
    "Dùng cách mở đầu và động từ tự nhiên khác với câu gốc.",
)


def scalar_values(value):
    if isinstance(value, dict):
        for part in value.values():
            yield from scalar_values(part)
    elif isinstance(value, list):
        for part in value:
            yield from scalar_values(part)
    elif isinstance(value, str) and value:
        yield value


def task_request(task):
    original = task["visible_input"]["request"]
    # Internal fixture IDs and implicit parameter enums are not exposed.
    values = {
        v
        for c in task["reference_calls"]
        for v in scalar_values(c["arguments"])
        if v in original
    }
    # Clarification targets may omit the named entity from reference calls.
    # Lock only fixture strings already visible verbatim in the request.
    values.update(
        v for v in scalar_values(task.get("initial_state", {})) if v in original
    )
    values.update(NUMBER.findall(original))
    return {
        "id": task["id"],
        "request": original,
        "locked_values": sorted(values, key=lambda v: (-len(v), v)),
        "template_families": sorted(families(task)),
    }


def prepare_requests(tasks, partition):
    retained, excluded = partition_tasks(tasks, partition)
    rows = [task_request(t) for t in retained]
    if any(
        set(r["template_families"]) & set(partition["heldout_families"]) for r in rows
    ):
        raise ValueError("Heldout family entered teacher input")
    return rows, [t["id"] for t in excluded]


def messages(row):
    style = STYLES[
        int(hashlib.sha256(row["id"].encode()).hexdigest(), 16) % len(STYLES)
    ]
    return [
        {
            "role": "system",
            "content": (
                "Viết lại câu yêu cầu tiếng Việt thành đúng 2 cách nói tự nhiên, "
                "khác nhau rõ rệt. Giữ nguyên ý định, phủ định, điều kiện, thứ tự "
                "hành động, chi tiết còn thiếu và mọi giá trị trong danh sách khóa. "
                "Không tự bổ sung thời gian, số lượng, địa chỉ hoặc hành động. "
                "Không trả lời yêu cầu, chỉ diễn đạt lại. Chỉ xuất JSON array gồm "
                "đúng 2 chuỗi, không markdown."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "request": row["request"],
                    "locked_values": row["locked_values"],
                    "style": style,
                },
                ensure_ascii=False,
            ),
        },
    ]


def validate_variants(row, response):
    """Lexical guard only; accepted variants still require a semantic audit."""
    try:
        variants = json.loads(response)
    except (ValueError, TypeError):
        return [], ["invalid_json"]
    if not isinstance(variants, list) or len(variants) != 2:
        return [], ["not_two_variants"]
    accepted, rejected = [], []
    original = row["request"]
    for index, variant in enumerate(variants):
        reason = None
        if not isinstance(variant, str) or not 8 <= len(variant.strip()) <= 1600:
            reason = "invalid_string"
        elif "<|" in variant or "<tool_call" in variant:
            reason = "protocol_text"
        elif variant.strip() == original.strip() or variant.strip() in accepted:
            reason = "duplicate"
        elif any(variant.count(v) != original.count(v) for v in row["locked_values"]):
            reason = "changed_slot"
        elif Counter(NUMBER.findall(variant)) != Counter(NUMBER.findall(original)):
            reason = "changed_number"
        if reason:
            rejected.append(f"{index}:{reason}")
        else:
            accepted.append(variant.strip())
    return accepted, rejected
