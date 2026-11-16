"""Local TRAIN rollout checks; never uploaded or used as a semantic oracle."""

import copy
import json
import math

from v19_rollout_sampling import generation_seed

from lifemate.evaluate import score_calls


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def audit_attempt(
    source_id,
    attempt,
    outcome,
    progress,
    *,
    allowed_sources,
    heldout_sources,
    seed,
    initial_hash,
    reference_hash,
    reference_calls,
    catalog,
    env_factory,
    controller_options,
):
    """Replay one complete frozen attempt locally, before mandatory human review.

    References are local-only arguments. Even a full proxy score never authorizes
    training: the accepted call multiset can still reproduce incomplete gold.
    """
    allowed, heldout = set(allowed_sources), set(heldout_sources)
    if allowed & heldout or source_id not in allowed or source_id in heldout:
        raise ValueError("Only explicitly allowed TRAIN parents may be audited")
    if type(attempt) is not int or attempt not in (0, 1):
        raise ValueError("Only the two preregistered attempts are supported")
    report = {
        "id": source_id,
        "attempt": attempt,
        "eligible_for_semantic_review": False,
        "training_eligible": False,
        "semantic_review_required": True,
        "proxy_score": None,
        "reasons": [],
    }
    reasons = report["reasons"]
    try:
        canonical(outcome)
        canonical(progress)
    except (TypeError, ValueError):
        reasons.append("non_json_or_nonfinite_journal")
        return report
    try:
        prediction, trace = outcome["prediction"], outcome["trace"]
        calls, events = prediction["tool_calls"], trace["trace"]
        if (
            not isinstance(calls, list)
            or not isinstance(events, list)
            or len(calls) > 10
            or any(not isinstance(event, dict) for event in events)
        ):
            reasons.append("malformed_calls_or_events")
            return report
        if prediction["id"] != source_id or trace["id"] != source_id:
            reasons.append("source_mismatch")
        if (
            trace["training_rollout_only"] is not True
            or trace["initial_state_hash"] != initial_hash
            or trace["controller_options"] != controller_options
        ):
            reasons.append("rollout_configuration_mismatch")
        elapsed = trace["elapsed_seconds"]
        if (
            trace["stop_reason"] not in {"final_text", "ask_missing_info"}
            or trace.get("timed_out")
            or trace.get("execution_error")
            or trace.get("watchdog_fired")
            or type(elapsed) not in (int, float)
            or not math.isfinite(elapsed)
            or not 0 <= elapsed <= 30
            or trace["watchdog_kind"] != "spawn-process-sigkill"
            or not 0 < trace["watchdog_seconds"] <= 30
        ):
            reasons.append("incomplete_or_failed_attempt")
        if (
            progress["calls_journaled"] is not True
            or progress["pending_tool_call"] is not None
            or canonical(progress["tool_calls"]) != canonical(calls)
            or progress["state_hash"] != prediction["state_hash"]
            or not prediction["state_hash"]
        ):
            reasons.append("incomplete_actual_call_journal")
        ordered_steps = [event["step"] for event in events]
        if any(type(step) is not int for step in ordered_steps):
            reasons.append("invalid_generation_step")
            return report
        steps = sorted(set(ordered_steps))
        if (
            not steps
            or len(steps) > 10
            or ordered_steps != sorted(ordered_steps)
            or steps != list(range(len(steps)))
            or any(
                not isinstance(event["model_output"], str)
                or event["finish_reason"] != "stop"
                or any(
                    event.get(key)
                    for key in (
                        "validation_error",
                        "error",
                        "not_executed",
                        "repeated_call_blocked",
                    )
                )
                for event in events
            )
        ):
            reasons.append("incomplete_or_rejected_generation")
        sampling = {
            "source_id": source_id,
            "attempt": attempt,
            "seeds": [
                generation_seed(seed, source_id, attempt, step) for step in steps
            ],
        }
        if trace["sampling"] != sampling or progress["sampling"] != sampling:
            reasons.append("sampling_provenance_mismatch")
        executed = [event for event in events if "executed" in event]
        if canonical([event["executed"] for event in executed]) != canonical(calls):
            reasons.append("execution_trace_mismatch")
        asks = [
            i for i, call in enumerate(calls) if call["name"] == "sys.ask_missing_info"
        ]
        if trace["stop_reason"] == "ask_missing_info":
            if not calls or asks != [len(calls) - 1]:
                reasons.append("invalid_terminal_ask")
        elif asks or not events[-1].get("final_text"):
            reasons.append("invalid_terminal_generation")
        if reasons:
            return report
        env = env_factory(source_id)
        if env.get_tool_calls() or env.get_state_hash() != initial_hash:
            raise ValueError("Local replay environment is not fresh or pinned")
        for call, event in zip(calls, executed):
            validation = env.validate(call["name"], copy.deepcopy(call["arguments"]))
            if validation.get("ok") is not True:
                reasons.append("local_schema_rejection")
                return report
            result = env.call(call["name"], copy.deepcopy(call["arguments"]))
            if result.get("ok") is not True or result.get("done") is False:
                reasons.append("local_execution_error")
            if canonical(result) != canonical(event["result"]):
                reasons.append("replayed_observation_mismatch")
        actual_hash = env.get_state_hash()
        report["replay_hash_matches"] = actual_hash == prediction["state_hash"]
        report["reference_hash_matches"] = actual_hash == reference_hash
        if canonical(env.get_tool_calls()) != canonical(calls):
            reasons.append("replayed_call_journal_mismatch")
        if not report["replay_hash_matches"]:
            reasons.append("replayed_hash_mismatch")
        if not report["reference_hash_matches"]:
            reasons.append("reference_hash_mismatch")
        report["proxy_score"] = score_calls(
            calls, reference_calls, catalog, report["reference_hash_matches"]
        )
        if report["proxy_score"] != 1:
            reasons.append("reference_call_proxy_below_one")
        report["eligible_for_semantic_review"] = not reasons
        return report
    except (KeyError, TypeError, IndexError, AttributeError) as error:
        reasons.append("malformed_journal_" + type(error).__name__)
        return report
