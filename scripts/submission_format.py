"""Strict, content-safe checks for the submission schema in the official kit."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path


class SubmissionFormatError(ValueError):
    """Invalid serialized submission data, including schema type mismatches."""


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SubmissionFormatError("duplicate JSON object key")
        result[key] = value
    return result


def _constant(value):
    raise SubmissionFormatError("non-finite JSON number")


def plain_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise SubmissionFormatError("non-finite JSON number")
    if isinstance(value, dict):
        for item in value.values():
            plain_json(item)
    elif isinstance(value, list):
        for item in value:
            plain_json(item)


def read_rows(path):
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise SubmissionFormatError("UTF-8 BOM is forbidden")
    if b"\r" in raw:
        raise SubmissionFormatError("use LF newlines, not CR/CRLF")
    if raw and not raw.endswith(b"\n"):
        raise SubmissionFormatError("last line must end with LF")
    try:
        lines = raw.decode("utf-8").split("\n")[:-1] if raw else []
    except UnicodeDecodeError:
        raise SubmissionFormatError("invalid UTF-8") from None
    rows = []
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=_pairs, parse_constant=_constant)
            if not isinstance(row, dict):
                raise SubmissionFormatError("record must be an object")
            plain_json(row)
        except ValueError:
            # Do not echo an offending public prediction or its arguments.
            raise SubmissionFormatError(
                f"line {number}: invalid strict JSON object"
            ) from None
        rows.append(row)
    return rows


def sample_spec(path):
    rows = read_rows(path)
    if not rows:
        raise SubmissionFormatError("submission sample is empty")
    fields = set(rows[0])
    if not {"id", "tool_calls"} <= fields <= {"id", "tool_calls", "state_hash"}:
        raise SubmissionFormatError("unrecognized official submission schema")
    lengths = set()
    for row in rows:
        if set(row) != fields or not isinstance(row["id"], str):
            raise SubmissionFormatError("inconsistent official submission sample")
        if not isinstance(row["tool_calls"], list):
            raise SubmissionFormatError("sample tool_calls must be a list")
        for call in row["tool_calls"]:
            check_call(call)
        if "state_hash" in fields:
            value = row["state_hash"]
            if not isinstance(value, str) or not re.fullmatch("[0-9a-f]+", value):
                raise SubmissionFormatError(
                    "sample state_hash is not lowercase hexadecimal"
                )
            lengths.add(len(value))
    if len(lengths) > 1:
        raise SubmissionFormatError("inconsistent sample hash lengths")
    return {"fields": sorted(fields), "hash_length": next(iter(lengths), None)}


def check_call(call, catalog=None):
    if not isinstance(call, dict) or set(call) != {"name", "arguments"}:
        raise SubmissionFormatError("call must contain exactly name and arguments")
    if not isinstance(call["name"], str):
        raise SubmissionFormatError("tool name must be a string")
    if catalog is not None and call["name"] not in catalog:
        raise SubmissionFormatError("tool name is absent from the public catalog")
    if not isinstance(call["arguments"], dict):
        raise SubmissionFormatError("arguments must be an object")
    plain_json(call["arguments"])


def check_prediction(row, spec, catalog):
    if set(row) != set(spec["fields"]):
        raise SubmissionFormatError("record fields differ from the official sample")
    if not isinstance(row["id"], str):
        raise SubmissionFormatError("ID must be a string")
    if not isinstance(row["tool_calls"], list):
        raise SubmissionFormatError("tool_calls must be a list")
    for call in row["tool_calls"]:
        check_call(call, catalog)
    if spec["hash_length"] is not None:
        value = row["state_hash"]
        if not isinstance(value, str) or not re.fullmatch(
            f"[0-9a-f]{{{spec['hash_length']}}}", value
        ):
            raise SubmissionFormatError(
                "state_hash does not match the official sample shape"
            )


def validate_rows(rows, public_ids, spec, catalog):
    if len(public_ids) != len(set(public_ids)):
        raise SubmissionFormatError("public dataset has duplicate IDs")
    seen = set()
    expected = set(public_ids)
    for number, row in enumerate(rows, 1):
        try:
            check_prediction(row, spec, catalog)
            if row["id"] in seen:
                raise SubmissionFormatError("duplicate ID")
            if row["id"] not in expected:
                raise SubmissionFormatError("unknown ID")
            seen.add(row["id"])
        except ValueError as error:
            raise SubmissionFormatError(f"line {number}: {error}") from None
    if len(rows) != len(public_ids) or seen != expected:
        raise SubmissionFormatError("missing public IDs or incorrect line count")
    if [row["id"] for row in rows] != public_ids:
        raise SubmissionFormatError("IDs must follow the original public dataset order")
    return {
        "status": "PASS",
        "lines": len(rows),
        "empty_calls": sum(not r["tool_calls"] for r in rows),
    }


def public_inputs(root, sample=None):
    from lifemate.data import tools_from_catalog

    root = Path(root)
    ids = [r["id"] for r in read_rows(root / "public_test/public_test.jsonl")]
    spec = sample_spec(sample or root / "public_test/sample_submission.jsonl")
    return ids, spec, tools_from_catalog(root, "public_test")


def trace_timeouts(path, public_ids):
    if path is None:
        return None
    rows = read_rows(path)
    ids = [r.get("id") for r in rows]
    if len(ids) != len(set(ids)) or not set(ids) <= set(public_ids):
        raise SubmissionFormatError("trace contains duplicate or unknown IDs")
    if any(type(r.get("timed_out")) is not bool for r in rows):
        raise SubmissionFormatError("trace timed_out must be boolean")
    return sum(r["timed_out"] for r in rows)
