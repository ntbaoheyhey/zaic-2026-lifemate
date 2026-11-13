"""Lane C collection helpers; never infer, synthesize or edit tool calls."""

from __future__ import annotations

from pathlib import Path

from submission_format import read_rows


def changed_samples(reference_traces, candidate_transcripts):
    """Find changes in current or historical speech, requiring complete coverage."""
    reference, owners, order = {}, {}, []
    for sample in reference_traces:
        sid = sample["id"]
        if sid in order:
            raise ValueError("Duplicate reference sample")
        order.append(sid)
        segments = sample.get("asr_segments")
        if not segments:
            raise ValueError("Missing reference speech segments")
        for segment in segments:
            clip = segment.get("clip", segment.get("audio"))
            if not isinstance(clip, str) or not isinstance(segment.get("text"), str):
                raise TypeError("Invalid reference speech segment")
            if clip in reference:
                raise ValueError("Duplicate reference clip")
            reference[clip], owners[clip] = segment["text"], sid
    if not reference or set(candidate_transcripts) != set(reference):
        raise ValueError("Candidate speech coverage must exactly match reference")
    if any(not isinstance(t, str) for t in candidate_transcripts.values()):
        raise TypeError("Candidate transcripts must be strings")
    changed = {
        owners[clip]
        for clip, text in reference.items()
        if candidate_transcripts[clip] != text
    }
    return [sid for sid in order if sid in changed]


def splice_bytes(baseline, replacement, changed_ids):
    """Return original row bytes except exact, complete replacement membership.

    Paths are validated as strict JSONL. The caller must separately verify the
    passed dev gate, unchanged LLM/runtime, actual-call journals and kit schema.
    This helper writes no output and never reconstructs any prediction row.
    """
    baseline, replacement = Path(baseline), Path(replacement)
    base_rows, new_rows = read_rows(baseline), read_rows(replacement)
    base_ids = [r["id"] for r in base_rows]
    new_ids = [r["id"] for r in new_rows]
    if not base_ids or len(base_ids) != len(set(base_ids)):
        raise ValueError("Baseline IDs must be unique and nonempty")
    if len(changed_ids) != len(set(changed_ids)) or not set(changed_ids) <= set(
        base_ids
    ):
        raise ValueError("Changed sample list contains duplicates or unknown IDs")
    if len(new_ids) != len(set(new_ids)) or set(new_ids) != set(changed_ids):
        raise ValueError("Replacement must cover exactly the changed samples")
    base_lines = baseline.read_bytes().splitlines(keepends=True)
    new_lines = replacement.read_bytes().splitlines(keepends=True)
    replacements = dict(zip(new_ids, new_lines, strict=True))
    result = b"".join(
        replacements.get(sid, line)
        for sid, line in zip(base_ids, base_lines, strict=True)
    )
    return result, {
        "samples": len(base_rows),
        "changed_samples": len(changed_ids),
        "unchanged_rows_byte_identical": len(base_rows) - len(changed_ids),
        "baseline_empty_calls": sum(not r["tool_calls"] for r in base_rows),
        "spliced_empty_calls": sum(
            not r["tool_calls"] for r in base_rows if r["id"] not in replacements
        )
        + sum(not r["tool_calls"] for r in new_rows),
        "official_kit_validated": False,
        "actual_calls_verified": False,
        "same_llm_runtime_verified": False,
    }
