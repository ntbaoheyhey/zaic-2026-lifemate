from __future__ import annotations

import json
import math
import time
from pathlib import Path

from .agent import run_agent
from .asr import transcribe_row
from .baseline_agent import run_agent as run_baseline_agent
from .data import make_input


def run_sample(
    row,
    split,
    root,
    catalog,
    env,
    backend,
    *,
    timeout=30.0,
    max_steps=10,
    max_tokens=256,
    asr=None,
    asr_context_from_env=False,
    asr_context_visible=False,
    asr_current_beam_search=False,
    asr_current_auto_language=False,
    transcripts=None,
    controller="baseline",
    ask_continues=False,
    recheck_empty_done=False,
    compact_tool_spec=False,
    normalize_arguments=False,
    rationale=False,
    argument_repair_rules=None,
    visible_grounding=False,
    contact_ambiguity_guard=False,
    appliance_ambiguity_guard=False,
    light_exception_guard=False,
    completion_recheck=False,
    failed_action_recheck=False,
    price_comparison_feedback=False,
    empty_read_review=False,
    recover_empty_search=False,
    date_table=False,
    untranslated_fallback=False,
    max_recovery_calls=3,
    record_grounding_prompt=False,
    calendar_reference_prompt=False,
    conditional_branch_prompt=False,
    request_revision_prompt=False,
    appliance_delay_prompt=False,
    partial_capability_prompt=False,
    requested_optional_prompt=False,
    referent_grounding_prompt=False,
    phone_digit_grounding=False,
    payment_source_grounding=False,
    ask_policy_fix=False,
    block_repeated_calls=False,
    soft_stop_seconds=0.0,
    min_generation_seconds=0.0,
    soft_deadline_seconds=0.0,
    asr_aware_prompt=False,
    current_read_prompt=False,
    batch_grounded_reads=False,
    fewshot_bank=None,
    fewshot_token_budget=2048,
    tool_filter=None,
    tool_filter_mode=None,
):
    """One existing environment; includes all history ASR in sample timing."""
    if controller not in {"baseline", "batch-reference", "batch-turns", "native"}:
        raise ValueError("Unknown controller")
    if asr_context_from_env and asr is None:
        raise ValueError("ASR environment context requires live ASR")
    if type(asr_current_auto_language) is not bool:
        raise ValueError("Current-request automatic language flag must be boolean")
    if asr_current_auto_language and (
        asr is None or getattr(asr, "supports_auto_language", False) is not True
    ):
        raise ValueError(
            "Automatic language identification requires supported live ASR"
        )
    if asr_current_beam_search and (
        asr is None or getattr(asr, "supports_beam_search", False) is not True
    ):
        raise ValueError("Current-request beam search requires supported live ASR")
    if asr_context_visible and (asr is None or asr_context_from_env):
        raise ValueError(
            "Visible ASR context requires live ASR and excludes environment context"
        )
    if (
        recover_empty_search or date_table or untranslated_fallback
    ) and controller != "native":
        raise ValueError("Grounding controller flags support native only")
    if type(max_recovery_calls) is not int or not 1 <= max_recovery_calls <= 3:
        raise ValueError("max_recovery_calls must be an integer from one to three")
    if visible_grounding and controller != "native":
        raise ValueError("Visible grounding supports native only")
    if contact_ambiguity_guard and controller != "native":
        raise ValueError("Contact ambiguity guard supports native only")
    if light_exception_guard and controller != "native":
        raise ValueError("Light exception guard supports native only")
    if appliance_ambiguity_guard and controller != "native":
        raise ValueError("Appliance ambiguity guard supports native only")
    if completion_recheck and controller != "native":
        raise ValueError("Completion recheck supports native only")
    if failed_action_recheck and controller != "native":
        raise ValueError("Failed action recheck supports native only")
    if price_comparison_feedback and controller != "native":
        raise ValueError("Price comparison feedback supports native only")
    if empty_read_review and controller != "native":
        raise ValueError("Empty read review supports native only")
    if record_grounding_prompt and controller != "native":
        raise ValueError("Record grounding prompt supports native only")
    if calendar_reference_prompt and controller != "native":
        raise ValueError("Calendar reference prompt supports native only")
    if appliance_delay_prompt and controller != "native":
        raise ValueError("Appliance delay prompt supports native only")
    if partial_capability_prompt and controller != "native":
        raise ValueError("Partial capability prompt supports native only")
    if requested_optional_prompt and controller != "native":
        raise ValueError("Requested optional prompt supports native only")
    if referent_grounding_prompt and controller != "native":
        raise ValueError("Referent grounding prompt supports native only")
    if request_revision_prompt and controller != "native":
        raise ValueError("Request revision prompt supports native only")
    if conditional_branch_prompt and controller != "native":
        raise ValueError("Conditional branch prompt supports native only")
    if phone_digit_grounding and controller != "native":
        raise ValueError("Phone digit grounding supports native only")
    if payment_source_grounding and controller != "native":
        raise ValueError("Payment source grounding supports native only")
    if fewshot_bank is not None and controller != "native":
        raise ValueError("Few-shot demonstrations support native only")
    if tool_filter is not None and controller != "native":
        raise ValueError("Tool schema filtering supports native only")
    if (tool_filter is None) != (tool_filter_mode is None):
        raise ValueError("Tool filtering needs both a predictor and a mode")
    if ask_policy_fix and controller != "native":
        raise ValueError("ask-policy-fix supports native only")
    if asr_aware_prompt and controller != "native":
        raise ValueError("asr-aware-prompt supports native only")
    if current_read_prompt and controller != "native":
        raise ValueError("current-read-prompt supports native only")
    if batch_grounded_reads and controller != "native":
        raise ValueError("batch-grounded-reads supports native only")
    if (
        block_repeated_calls
        or soft_stop_seconds
        or min_generation_seconds
        or soft_deadline_seconds
    ) and controller != "native":
        raise ValueError("latency controls support native only")
    if normalize_arguments and controller != "native":
        raise ValueError("normalize-arguments supports native only")
    if rationale and controller != "native":
        raise ValueError("Rationale targets require the native controller")
    if argument_repair_rules is not None and controller != "native":
        raise ValueError("argument repair supports native only")
    if compact_tool_spec and controller != "native":
        raise ValueError("compact-tool-spec supports native only")
    if ask_continues and controller not in {"baseline", "native"}:
        raise ValueError("ask-continues supports baseline and native controllers only")
    if recheck_empty_done and controller not in {"baseline", "native"}:
        raise ValueError(
            "recheck-empty-done supports baseline and native controllers only"
        )
    if (
        not isinstance(soft_deadline_seconds, (int, float))
        or not math.isfinite(soft_deadline_seconds)
        or not 0 <= soft_deadline_seconds < timeout
    ):
        raise ValueError("soft-deadline-seconds must be zero or below the hard timeout")
    started = time.monotonic()
    soft_deadline = started + soft_deadline_seconds if soft_deadline_seconds else None
    deadline = soft_deadline if soft_deadline is not None else started + timeout
    asr_start = started
    mapping, segments = None, []
    asr_context_tokens = 0
    fewshot_backend = None
    filter_names = None
    filter_seconds = 0.0
    try:
        if asr is not None:
            context = ""
            if asr_context_visible:
                from .visible_grounding import asr_visible_context

                context = asr_visible_context(row, catalog, asr.tokenizer)
                asr_context_tokens = len(
                    asr.tokenizer.encode(context, add_special_tokens=False)
                )
            if asr_context_from_env:
                from .environment_context import asr_environment_context

                context = asr_environment_context(
                    env.get_state(), row["context"]["installed_apps"], asr.tokenizer
                )
                asr_context_tokens = len(
                    asr.tokenizer.encode(context, add_special_tokens=False)
                )
            mapping, segments = transcribe_row(
                row,
                root,
                split,
                asr,
                deadline=deadline,
                **({"current_beam_search": True} if asr_current_beam_search else {}),
                **(
                    {"current_auto_language": True} if asr_current_auto_language else {}
                ),
                **(
                    {"context": context}
                    if asr_context_from_env or asr_context_visible
                    else {}
                ),
            )
        asr_seconds = time.monotonic() - asr_start if asr is not None else 0.0
        item = make_input(
            row,
            split,
            mapping if asr is not None else transcripts,
            allow_empty_transcripts=bool(getattr(asr, "release_audio", False)),
        )
        if tool_filter is not None:
            filter_started = time.monotonic()
            initial_path = (
                Path(root) / split / f"{split}_environment" / row["id"] / "state.json"
            )
            initial = json.loads(initial_path.read_text())
            filter_names = tool_filter.predict_names(
                item, initial, tool_filter_mode, row["id"]
            )
            filter_seconds = time.monotonic() - filter_started
        if soft_deadline is not None and time.monotonic() >= soft_deadline:
            raise TimeoutError("Soft sample budget exhausted before agent")
        if fewshot_bank is not None:
            from .fewshot import FewShotBackend

            fewshot_backend = FewShotBackend(
                backend,
                fewshot_bank,
                item,
                source_id=row["id"],
                token_budget=fewshot_token_budget,
            )
            backend = fewshot_backend
        remaining = timeout - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("Sample budget exhausted before agent")
        agent = run_baseline_agent if controller == "baseline" else run_agent
        if controller == "native":
            from .native_agent import run_agent as run_native_agent

            agent = run_native_agent
        options = (
            {}
            if controller in {"baseline", "native"}
            else {"history_format": controller.removeprefix("batch-")}
        )
        if ask_continues:
            options["ask_continues"] = True
        if recheck_empty_done:
            options["recheck_empty_done"] = True
        if normalize_arguments:
            options["normalize_arguments"] = True
        if rationale:
            options["rationale"] = True
        if argument_repair_rules is not None:
            options["argument_repair_rules"] = argument_repair_rules
        if visible_grounding:
            options["visible_grounding"] = True
        if contact_ambiguity_guard:
            options["contact_ambiguity_guard"] = True
        if appliance_ambiguity_guard:
            options["appliance_ambiguity_guard"] = True
        if light_exception_guard:
            options["light_exception_guard"] = True
        if completion_recheck:
            options["completion_recheck"] = True
        if failed_action_recheck:
            options["failed_action_recheck"] = True
        if price_comparison_feedback:
            options["price_comparison_feedback"] = True
        if recover_empty_search:
            options["recover_empty_search"] = True
            options["max_recovery_calls"] = max_recovery_calls
        if date_table:
            options["date_table"] = True
        if untranslated_fallback:
            options["untranslated_fallback"] = True
        if empty_read_review:
            options["empty_read_review"] = True
        if record_grounding_prompt:
            options["record_grounding_prompt"] = True
        if calendar_reference_prompt:
            options["calendar_reference_prompt"] = True
        if appliance_delay_prompt:
            options["appliance_delay_prompt"] = True
        if partial_capability_prompt:
            options["partial_capability_prompt"] = True
        if requested_optional_prompt:
            options["requested_optional_prompt"] = True
        if referent_grounding_prompt:
            options["referent_grounding_prompt"] = True
        if request_revision_prompt:
            options["request_revision_prompt"] = True
        if conditional_branch_prompt:
            options["conditional_branch_prompt"] = True
        if phone_digit_grounding:
            options["phone_digit_grounding"] = True
        if payment_source_grounding:
            options["payment_source_grounding"] = True
        if compact_tool_spec:
            options["compact_tool_spec"] = True
        if ask_policy_fix:
            options["ask_policy_fix"] = True
        if block_repeated_calls:
            options["block_repeated_calls"] = True
        if soft_stop_seconds:
            options["soft_stop_seconds"] = soft_stop_seconds
        if min_generation_seconds:
            options["min_generation_seconds"] = min_generation_seconds
        if soft_deadline is not None:
            options["soft_deadline"] = soft_deadline
        if asr_aware_prompt:
            options["asr_aware_prompt"] = True
        if current_read_prompt:
            options["current_read_prompt"] = True
        if batch_grounded_reads:
            options["batch_grounded_reads"] = True
        if filter_names is not None:
            options["tool_filter_names"] = filter_names
        prediction, trace = agent(
            item, catalog, env, backend, max_steps, remaining, max_tokens, **options
        )
    except (TimeoutError, ValueError, OSError, RuntimeError) as error:
        elapsed = time.monotonic() - started
        prediction = {
            "tool_calls": env.get_tool_calls(),
            "state_hash": env.get_state_hash(),
        }
        trace = {
            "elapsed_seconds": elapsed,
            "stop_reason": "timeout"
            if isinstance(error, TimeoutError)
            else "input_error",
            "timed_out": isinstance(error, TimeoutError),
            "trace": [],
            "error": f"{type(error).__name__}: {error}",
        }
        asr_seconds = elapsed if asr is not None else 0.0
        if (
            isinstance(error, TimeoutError)
            and soft_deadline is not None
            and time.monotonic() >= soft_deadline
            and elapsed < timeout
        ):
            trace.update(stop_reason="soft_deadline", timed_out=False)
    total = time.monotonic() - started
    trace["agent_elapsed_seconds"] = (
        trace["elapsed_seconds"] if not trace.get("error") else 0.0
    )
    trace["asr_seconds"] = round(asr_seconds, 4)
    trace["asr_segments"] = segments
    if asr_context_from_env:
        trace["asr_environment_context"] = {
            "enabled": True,
            "token_budget": 200,
            "tokens": asr_context_tokens,
        }
    if asr_context_visible:
        trace["asr_visible_context"] = {
            "enabled": True,
            "token_budget": 200,
            "tokens": asr_context_tokens,
        }
    trace["elapsed_seconds"] = round(total, 4)
    trace["timed_out"] = trace["timed_out"] or total >= timeout
    if soft_deadline is not None:
        trace["soft_deadline_seconds"] = soft_deadline_seconds
        trace["soft_deadline_reached"] = trace["stop_reason"] == "soft_deadline"
    trace["controller"] = controller
    trace["execution_error"] = trace["stop_reason"] in {
        "input_error",
        "backend_error",
        "tool_error",
    }
    trace["timing_scope"] = (
        "audio-history-plus-agent" if asr is not None else "agent-only"
    )
    if fewshot_backend is not None:
        trace["fewshot"] = fewshot_backend.statistics()
    if filter_names is not None:
        trace["tool_filter"] = {
            "mode": tool_filter_mode,
            "selected_tools": sorted(filter_names),
            "seconds": filter_seconds,
        }
    if hasattr(backend, "memory_stats"):
        trace["memory"] = backend.memory_stats()
    return prediction, trace, mapping
