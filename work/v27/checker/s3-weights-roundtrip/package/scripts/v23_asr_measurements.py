"""Record v23.2-B ASR gates and sample-aligned latency estimates."""

import json
import math
import re

B7_CER_MAX = 0.0602
B7_EMPTY_MAX = 0
B7_RECIPE = (
    "Original pretrained W-PM;C1b pinned train-only waveform+SpecAugment;"
    "LR2e-5;effbatch16;raw held-out dev"
)


def finite_seconds(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("Require measured numeric seconds")
    if not math.isfinite(value) or value < 0:
        raise ValueError("Require finite nonnegative seconds")
    return value


def augmentation_epoch_row(metric, job, stamp):
    if (type(metric.get("epoch")) is not int or not 1 <= metric["epoch"] <= 4
            or metric.get("clips") != 534
            or type(metric.get("empty")) is not int
            or not 0 <= metric["empty"] <= 534):
        raise ValueError("Require a complete held-out augmentation epoch")
    cer = finite_seconds(metric["cer"])
    return {
        "session": "B", "time": stamp, "model": "W-PM",
        "checkpoint": f"W-PM-augmentation-epoch{metric['epoch']}",
        "epoch": metric["epoch"], "recipe": B7_RECIPE,
        "metric": "ASR_DEV_CER", "value": cer, "empty": metric["empty"],
        "clips": 534, "job": job, "step": metric["step"],
        "skipped": metric["skipped"],
    }


def augmentation_gate(cer, empty):
    cer = finite_seconds(cer)
    if type(empty) is not int or empty < 0:
        raise ValueError("Require the measured empty count")
    return cer <= B7_CER_MAX and empty <= B7_EMPTY_MAX


def live_augmentation_epochs(log):
    """Read only published full-dev metrics; never infer an unexposed epoch."""
    found = {}
    pattern = r"W-PM (?:best[.]json|epoch-metric[.]json) "
    for match in re.finditer(pattern, log):
        try:
            metric, _ = json.JSONDecoder().raw_decode(log[match.end():])
        except ValueError:
            continue  # A stream snapshot may end halfway through a JSON object.
        row = augmentation_epoch_row(metric, "live", "live")
        epoch = row["epoch"]
        if epoch in found:
            if row != augmentation_epoch_row(found[epoch], "live", "live"):
                raise ValueError("Conflicting published metrics for one epoch")
        else:
            found[epoch] = metric
    return [found[epoch] for epoch in sorted(found)]


def latency_summary(rows, expected=634):
    """Pair each sample's ASR and LLM; estimates are not an A30 measurement."""
    if len(rows) != expected or not rows:
        raise ValueError("Require the complete public trace panel")
    elapsed = [finite_seconds(row["elapsed_seconds"]) for row in rows]
    asr = [finite_seconds(row["asr_seconds"]) for row in rows
           if row.get("asr_seconds") is not None]
    slowest = max(rows, key=lambda row: row["elapsed_seconds"])
    paired = []
    for row in rows:
        if row.get("asr_seconds") is None or row.get("agent_elapsed_seconds") is None:
            continue
        speech = finite_seconds(row["asr_seconds"])
        agent = finite_seconds(row["agent_elapsed_seconds"])
        total = row["elapsed_seconds"]
        if speech + agent > total + 0.01:
            raise ValueError("ASR and agent timings exceed sample elapsed time")
        overhead = max(0, total - speech - agent)
        paired.append({
            "asr_t4": speech, "agent_t4": agent, "overhead_t4": overhead,
            "asr_scaled_plus_agent_t4": speech / 2.5 + agent,
            "asr_scaled_plus_agent_and_overhead_t4": speech / 2.5 + agent + overhead,
        })
    worst = max(paired, key=lambda row: row["asr_scaled_plus_agent_and_overhead_t4"]) if paired else None
    complete = len(paired) == expected
    clean = not any(row.get("timed_out") or row.get("error") or row.get("execution_error") for row in rows)
    return {
        "samples": expected,
        "t4_sample_seconds_mean": sum(elapsed) / expected,
        "t4_sample_seconds_p95": sorted(elapsed)[math.ceil(0.95 * expected) - 1],
        "t4_sample_seconds_max": max(elapsed),
        "t4_asr_seconds_max": max(asr) if asr else None,
        "public_t4_asr_seconds_per_sample": sum(asr) / len(asr) if asr else None,
        "asr_timing_missing_samples": expected - len(asr),
        "paired_timing_missing_samples": expected - len(paired),
        "slowest_sample_asr_seconds": slowest.get("asr_seconds"),
        "slowest_sample_agent_seconds": slowest.get("agent_elapsed_seconds"),
        "a30_slowest_seconds_estimate_2_5x": max(elapsed) / 2.5,
        "a30_limit_30s_estimated_fit_2_5x": complete and clean and max(elapsed) / 2.5 <= 30,
        "a30_asr_scaled_plus_llm_t4_max": max((row["asr_scaled_plus_agent_t4"] for row in paired), default=None),
        "a30_asr_scaled_plus_llm_and_overhead_t4_max": worst["asr_scaled_plus_agent_and_overhead_t4"] if worst else None,
        "a30_limit_30s_fit_with_unscaled_llm": (clean and worst["asr_scaled_plus_agent_and_overhead_t4"] <= 30) if complete else None,
        "a30_worst_sample_components": worst,
        "a30_measured": False,
        "a30_estimate_note": (
            "Report both T4 total/2.5 and ASR T4/2.5 + same-sample agent T4. "
            "The latter retains measured LLM/tool time without assuming LLM speedup; "
            "an additional field includes unscaled overhead. Neither is measured A30 compliance."
        ),
        "baseline_empty_wpm_e4": 65, "baseline_empty_wpm_e6": 60,
    }
