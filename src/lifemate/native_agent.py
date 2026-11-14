"""Native tool protocols verified from the pinned checkpoint chat template."""

from __future__ import annotations

import copy
import json
import math
import re
import time

from .appliance_delay import appliance_delay
from .argument_normalization import normalize_arguments as normalize_tool_arguments
from .argument_normalization import object_coercion_schema, scalar_coercion_schema
from .baseline_agent import SYSTEM as CONTROL_SYSTEM
from .baseline_agent import (
    SYSTEM_ASK_CONTINUES,
    SYSTEM_RECHECK_EMPTY_DONE,
    evidence_strings,
    validate_references,
)
from .calendar_reference import calendar_reference
from .conditional_branch import conditional_branch
from .grounding_controller import (
    empty_read_result,
    list_lengths,
    recovery_candidates,
    recovery_messages,
    render_date_table,
    untranslated_note,
)
from .partial_capability import partial_capability
from .referent_grounding import referent_grounding
from .request_revision import request_revision
from .requested_optional import requested_optional
from .telemetry import generation_metrics

SYSTEM = (
    CONTROL_SYSTEM.split("Mỗi lượt chỉ xuất MỘT JSON", 1)[0]
    + "Khi trả lời, không Markdown và không giải thích.\n"
    + "Không tự thêm optional argument không cần thiết.\nTrước khi kết thúc,"
    + CONTROL_SYSTEM.split("Trước khi kết thúc,", 1)[1]
)

# E9: original train has 151/151 asks last (p1-diagnosis.md). This is a
# prompt-only experiment; execution, validation and call accounting stay intact.
SYSTEM_ASK_POLICY_FIX = """Quy tắc hỏi thông tin thiếu cho yêu cầu cuối:
Đối chiếu schema của tool đích: chỉ hỏi khi còn thiếu argument thuộc required.
Trước khi hỏi, tìm giá trị trong input/yêu cầu, context, history và kết quả read.
Nếu tool đọc phù hợp có thể cung cấp giá trị, gọi và đọc kết quả trước khi quyết định hỏi; không đọc thừa.
Chỉ dùng sys.ask_missing_info khi argument required vẫn không suy ra được từ các nguồn đó.
Không hỏi cho argument optional hoặc giá trị đã có hay suy ra chắc chắn được. Không đoán hoặc bịa giá trị còn thiếu.
Hoàn tất mọi phần độc lập đã đủ thông tin trước; đặt sys.ask_missing_info ở cuối chuỗi tool call của yêu cầu.
tool_name là tool đích; params chỉ gồm tên các argument required còn thiếu, theo đúng schema.
"""


SYSTEM_ASR_AWARE = (
    "Lời người dùng đến từ nhận dạng giọng nói nên có thể nghe nhầm tên hoặc số. "
    "Khi một tên hay giá trị không khớp, hãy dùng công cụ tìm kiếm hoặc liệt kê "
    "có sẵn để tìm mục gần nhất trước khi hành động. Chỉ dùng dữ liệu quan sát "
    "được; không tự bịa mục, mã định danh hoặc giá trị còn thiếu.\n"
)


SYSTEM_CURRENT_READ = (
    "Với câu hỏi về dữ liệu hiện tại trong ứng dụng, dùng tool đọc phù hợp để "
    "lấy dữ liệu trước khi trả lời; không coi lời trả lời cũ trong history là "
    "kết quả tra cứu cho yêu cầu mới. Nếu thao tác cần chọn đối tượng hoặc phụ "
    "thuộc trạng thái hiện tại, đọc và đối chiếu kết quả với điều kiện của yêu "
    "cầu cuối trước khi ghi. Chỉ đọc khi cần cho yêu cầu; nếu đã có kết quả "
    "phù hợp trong lượt hiện tại thì dùng lại, không đọc lặp hay thêm hành động.\n"
)


SYSTEM_RECORD_GROUNDING = (
    "Khi lấy argument từ kết quả tra cứu, chọn đúng bản ghi theo tên, loại và "
    "điều kiện của yêu cầu trước, rồi sao chép chính xác trường của bản ghi đó. "
    "Không lấy số tiền hay ID của mục khác đứng cạnh trong danh sách. "
    "Phân biệt internet (mạng/Wi-Fi), phone (điện thoại), tv (truyền hình). "
    "Nếu chuyển cho nhiều người các khoản khác nhau, gắn từng người với đúng "
    "khoản trong mệnh đề tương ứng, không hoán đổi số tiền. "
    "Chỉ dùng yêu cầu, context và kết quả tool đã thấy; không dùng giá trị ví dụ. "
    "Không gọi lại tool để xác nhận dữ liệu đã có. Nếu chưa xác định duy nhất "
    "thì tra cứu phù hợp hoặc hỏi tham số còn thiếu, không đoán.\n"
)


def compact_schema(schema):
    """Remove schema annotations only; retain property names and all constraints."""
    if not isinstance(schema, dict):
        return copy.deepcopy(schema)
    result = {
        k: copy.deepcopy(v)
        for k, v in schema.items()
        if k not in {"description", "title", "examples", "$comment"}
    }
    for key in ("properties", "patternProperties", "$defs", "definitions"):
        if key in result:
            result[key] = {k: compact_schema(v) for k, v in result[key].items()}
    for key in (
        "items",
        "additionalProperties",
        "not",
        "if",
        "then",
        "else",
        "contains",
    ):
        if key in result:
            result[key] = compact_schema(result[key])
    for key in ("allOf", "anyOf", "oneOf", "prefixItems"):
        if key in result:
            result[key] = [compact_schema(v) for v in result[key]]
    return result


def build_messages(
    item,
    *,
    ask_policy_fix=False,
    asr_aware_prompt=False,
    current_read_prompt=False,
    record_grounding_prompt=False,
    calendar_reference_prompt=False,
    conditional_branch_prompt=False,
    request_revision_prompt=False,
    appliance_delay_prompt=False,
    partial_capability_prompt=False,
    requested_optional_prompt=False,
    referent_grounding_prompt=False,
    date_table=False,
):
    system = partial_capability(SYSTEM) if partial_capability_prompt else SYSTEM
    if requested_optional_prompt:
        system = requested_optional(system)
    if referent_grounding_prompt:
        system = referent_grounding(system)
    context = {k: v for k, v in item["context"].items() if k != "installed_apps"}
    context["installed_apps"] = list(item["context"]["installed_apps"])
    messages = [
        {
            "role": "system",
            "content": system
            + ("\n" + SYSTEM_ASK_POLICY_FIX if ask_policy_fix else "")
            + ("\n" + SYSTEM_ASR_AWARE if asr_aware_prompt else "")
            + ("\n" + SYSTEM_CURRENT_READ if current_read_prompt else "")
            + ("\n" + SYSTEM_RECORD_GROUNDING if record_grounding_prompt else "")
            + (calendar_reference(item) if calendar_reference_prompt else "")
            + (render_date_table(item) if date_table else "")
            + (conditional_branch(item) if conditional_branch_prompt else "")
            + (request_revision(item) if request_revision_prompt else "")
            + (appliance_delay(item) if appliance_delay_prompt else "")
            + "\nCURRENT CONTEXT:\n"
            + json.dumps(context, ensure_ascii=False, separators=(",", ":")),
        }
    ]
    for turn_index, turn in enumerate(item["history"]):
        if turn["role"] == "user":
            messages.append({"role": "user", "content": turn["text"]})
            continue
        if turn["role"] != "assistant":
            continue
        calls, results = turn.get("tool_calls") or [], turn.get("tool_results") or []
        if len(calls) != len(results):
            raise ValueError(
                "Historical calls/results must be paired; do not fabricate observations"
            )
        if any(
            not isinstance(c, dict)
            or not isinstance(c.get("name"), str)
            or not isinstance(c.get("arguments", {}), dict)
            for c in calls
        ):
            raise ValueError("Malformed historical tool call")
        content = turn.get("text") or ""
        if calls:
            content += "\n[Historical actions already applied; do not replay]"
        assistant = {"role": "assistant", "content": content}
        if calls:
            assistant["tool_calls"] = [
                {
                    "id": f"history_{turn_index}_{i}",
                    "type": "function",
                    "function": {
                        "name": c["name"],
                        "arguments": c.get("arguments", {}),
                    },
                }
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
    messages.append(
        {"role": "user", "content": "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n" + item["request"]}
    )
    return messages


def _nonfinite(value):
    raise ValueError(f"Non-finite JSON number: {value}")


def _parameter(text, schema, *, normalize_arguments=False):
    value = text.strip()
    types = schema.get("type")
    types = types if isinstance(types, list) else [types]
    if "null" in types and value in {"null", "None"}:
        return None
    if "string" in types:
        return value
    if normalize_arguments and scalar_coercion_schema(schema):
        # Keep decimal text exact until normalization; quoted scalar strings are OK.
        if value.startswith('"'):
            try:
                return json.loads(value, parse_constant=_nonfinite)
            except json.JSONDecodeError:
                return value
        return value
    if "boolean" in types and value.lower() in {"true", "false"}:
        return value.lower() == "true"
    try:
        return json.loads(value, parse_constant=_nonfinite)
    except json.JSONDecodeError:
        if types == [None]:
            return value
        raise ValueError(
            "Parameter is not valid JSON for its declared non-string type"
        ) from None


def native_protocol(template):
    if isinstance(template, str):
        if "<function=" in template and "<parameter=" in template:
            return "xml"
        if all(
            marker in template for marker in ("<tool_call>", '"name"', '"arguments"')
        ):
            return "json"
    raise ValueError(
        "Native controller requires a verified function=/parameter= or JSON tool_call template"
    )


def strict_json_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON tool-call key")
        value[key] = item
    return value


def reject_json_constant(value):
    raise ValueError(f"Nonfinite JSON tool-call constant: {value}")


def parse_native_plan(text, catalog, *, normalize_arguments=False, protocol="xml"):
    """Consume complete terminal call blocks; native template permits a preamble."""
    text = text.strip()
    if protocol not in {"xml", "json"}:
        raise ValueError("Unsupported native tool protocol")
    first = text.find("<tool_call>")
    if first < 0:
        return [], text
    preamble = text[:first].strip()
    if "```" in preamble or "~~~" in preamble:
        raise ValueError(
            "Quoted/code-fenced tool examples are not executable call blocks"
        )
    if any(
        tag in preamble
        for tag in (
            "<function=",
            "<parameter=",
            "</tool_call>",
            "<tool_response>",
            "<tools>",
        )
    ):
        raise ValueError(
            "Native preamble cannot contain nested protocol/history blocks"
        )
    position, actions = first, []

    def whitespace(pos):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        return pos

    def expect(token, pos):
        pos = whitespace(pos)
        if not text.startswith(token, pos):
            raise ValueError("Incomplete or unexpected native tool-call structure")
        return pos + len(token)

    while position < len(text):
        position = expect("<tool_call>", position)
        position = whitespace(position)
        if protocol == "json":
            decoder = json.JSONDecoder(
                object_pairs_hook=strict_json_pairs, parse_constant=reject_json_constant
            )
            action, position = decoder.raw_decode(text, position)
            if (
                not isinstance(action, dict)
                or set(action) != {"name", "arguments"}
                or not isinstance(action["name"], str)
                or not action["name"]
                or not isinstance(action["arguments"], dict)
            ):
                raise ValueError(
                    "JSON tool calls require only name and arguments object"
                )
            position = whitespace(expect("</tool_call>", position))
            actions.append(action)
            if len(actions) > 16:
                raise ValueError("Too many native proposals in one turn")
            if position < len(text) and not text.startswith("<tool_call>", position):
                raise ValueError(
                    "Native tool-call response must not have a trailing suffix"
                )
            continue
        function = re.compile(r"<function=([^>\s]+)>").match(text, position)
        if function is None:
            raise ValueError("Expected native function= block")
        name = function[1]
        position = function.end()
        arguments = {}
        parameters = catalog.get(name, {}).get("parameters", {})
        properties = parameters.get("properties", {})
        # Defer scalar decoding only when normalization will visit the property.
        normalize_parameters = normalize_arguments and object_coercion_schema(
            parameters
        )
        while True:
            position = whitespace(position)
            if text.startswith("</function>", position):
                break
            parameter = re.compile(r"<parameter=([^>\s]+)>").match(text, position)
            if parameter is None:
                raise ValueError("Expected native parameter= block")
            key = parameter[1]
            if key in arguments:
                raise ValueError("Duplicate native parameter")
            start = parameter.end()
            end = text.find("</parameter>", start)
            if end < 0:
                raise ValueError("Unclosed native parameter")
            arguments[key] = _parameter(
                text[start:end],
                properties.get(key, {}),
                normalize_arguments=normalize_parameters,
            )
            position = end + len("</parameter>")
        position = expect("</function>", position)
        position = expect("</tool_call>", position)
        actions.append({"name": name, "arguments": arguments})
        if len(actions) > 16:
            raise ValueError("Too many native proposals in one turn")
        position = whitespace(position)
        if position < len(text) and not text.startswith("<tool_call>", position):
            raise ValueError(
                "Native tool-call response must not have a trailing suffix"
            )
    return actions, preamble


def grounded_read(action, catalog, allowed, evidence):
    """A batch may use only read arguments grounded before this model turn."""
    name, args = action["name"], action["arguments"]
    spec = catalog.get(name, {})
    schema = spec.get("parameters", {})
    if (
        name not in allowed
        or spec.get("kind") != "read"
        or set(schema.get("required", [])) - args.keys()
        or args.keys() - schema.get("properties", {}).keys()
    ):
        return False
    try:
        validate_references(name, args, catalog, evidence)
    except (ValueError, TypeError):
        return False
    return True


def run_agent(
    item,
    catalog,
    env,
    backend,
    max_steps=10,
    timeout=30.0,
    max_tokens=256,
    max_calls=10,
    *,
    ask_continues=False,
    recheck_empty_done=False,
    compact_tool_spec=False,
    normalize_arguments=False,
    rationale=False,
    ask_policy_fix=False,
    block_repeated_calls=False,
    soft_stop_seconds=0.0,
    min_generation_seconds=0.0,
    soft_deadline=None,
    asr_aware_prompt=False,
    current_read_prompt=False,
    batch_grounded_reads=False,
    argument_repair_rules=None,
    visible_grounding=False,
    contact_ambiguity_guard=False,
    appliance_ambiguity_guard=False,
    light_exception_guard=False,
    completion_recheck=False,
    failed_action_recheck=False,
    price_comparison_feedback=False,
    empty_read_review=False,
    record_grounding_prompt=False,
    calendar_reference_prompt=False,
    conditional_branch_prompt=False,
    request_revision_prompt=False,
    appliance_delay_prompt=False,
    tool_filter_names=None,
    partial_capability_prompt=False,
    requested_optional_prompt=False,
    referent_grounding_prompt=False,
    phone_digit_grounding=False,
    payment_source_grounding=False,
    recover_empty_search=False,
    date_table=False,
    untranslated_fallback=False,
    max_recovery_calls=3,
):
    if (
        not isinstance(soft_stop_seconds, (int, float))
        or not math.isfinite(soft_stop_seconds)
        or soft_stop_seconds < 0
    ):
        raise ValueError("soft-stop-seconds must be a finite nonnegative number")
    if (
        not isinstance(min_generation_seconds, (int, float))
        or not math.isfinite(min_generation_seconds)
        or min_generation_seconds < 0
    ):
        raise ValueError("min-generation-seconds must be finite and nonnegative")
    if type(max_recovery_calls) is not int or not 1 <= max_recovery_calls <= 3:
        raise ValueError("max_recovery_calls must be an integer from one to three")
    started = time.monotonic()
    if soft_deadline is not None and (
        not isinstance(soft_deadline, (int, float)) or not math.isfinite(soft_deadline)
    ):
        raise ValueError("soft deadline must be a finite monotonic timestamp")
    deadline = (
        min(started + timeout, soft_deadline)
        if soft_deadline is not None
        else started + timeout
    )
    # The soft boundary admits generation; its reserve finishes an already
    # generated plan. Leave another 0.5 s before watchdog30 for result I/O when
    # soft_deadline is 27.5 s. Never extend the hard sample budget.
    completion_deadline = (
        min(started + timeout, deadline + 2.0)
        if soft_deadline is not None
        else deadline
    )
    initial_environment = None
    grounding_sources = None
    if visible_grounding:
        from .visible_grounding import input_sources, repair_visible_call

        if argument_repair_rules is not None:
            raise ValueError("Choose visible grounding or legacy environment repair")
        grounding_sources = input_sources(item)
    if argument_repair_rules is not None:
        from .argument_repair import repair_call

        initial_environment = copy.deepcopy(env.get_state())
    protocol = "xml"
    if hasattr(backend, "tokenizer"):
        protocol = native_protocol(getattr(backend.tokenizer, "chat_template", None))
    if hasattr(backend, "start_sample"):
        backend.start_sample()
    allowed = {
        name
        for app in item["context"]["installed_apps"].values()
        for name in app["tools"]
    }
    allowed.add("sys.ask_missing_info")
    tools = [
        {
            "type": "function",
            "function": {
                k: catalog[name][k]
                for k in ("name", "description", "parameters", "returns")
                if k in catalog[name]
            },
        }
        for name in sorted(allowed)
        if name in catalog
        and (
            tool_filter_names is None
            or name in tool_filter_names
            or name == "sys.ask_missing_info"
        )
    ]
    if compact_tool_spec:
        tools = [
            {
                "type": "function",
                "function": {
                    **tool["function"],
                    "parameters": compact_schema(tool["function"]["parameters"]),
                },
            }
            for tool in tools
        ]
    messages = build_messages(
        item,
        ask_policy_fix=ask_policy_fix,
        asr_aware_prompt=asr_aware_prompt,
        current_read_prompt=current_read_prompt,
        record_grounding_prompt=record_grounding_prompt,
        calendar_reference_prompt=calendar_reference_prompt,
        conditional_branch_prompt=conditional_branch_prompt,
        request_revision_prompt=request_revision_prompt,
        appliance_delay_prompt=appliance_delay_prompt,
        partial_capability_prompt=partial_capability_prompt,
        requested_optional_prompt=requested_optional_prompt,
        referent_grounding_prompt=referent_grounding_prompt,
        date_table=date_table,
    )
    evidence = set(
        evidence_strings({k: item[k] for k in ("request", "context", "history")})
    )
    trace, reason = [], "max_steps"
    asked_targets = set()
    executed_signatures = set()
    soft_stop_requested = False
    previous_step_started = None
    contact_observations = []
    appliance_observations = []
    light_observations = []
    payment_observations = []
    empty_read_reviewed = False
    completion_rechecked = False
    recovery_count = 0
    for step in range(max_steps):
        turn_grounding = (
            tuple(grounding_sources) if grounding_sources is not None else ()
        )
        if time.monotonic() - started >= timeout:
            reason = "timeout"
            break
        if soft_deadline is not None and time.monotonic() >= deadline:
            reason = "soft_deadline"
            break
        if min_generation_seconds:
            # Preserve the control's existing guard against the HARD timeout;
            # subtracting the soft reserve here would stop an extra 3 s early.
            remaining = started + timeout - time.monotonic()
            if remaining < min_generation_seconds:
                reason = "generation_budget_stop"
                trace.append(
                    {
                        "step": step,
                        "not_executed": "insufficient generation time",
                        "remaining_seconds": remaining,
                        "min_generation_seconds": min_generation_seconds,
                        "executed_call_count": len(env.get_tool_calls()),
                    }
                )
                break
        if soft_deadline is not None and previous_step_started is not None:
            current = time.monotonic()
            estimate = max(0.0, current - previous_step_started)
            prefill = getattr(backend, "last_prefill_seconds", None)
            if (
                getattr(backend, "prefix_cache", None) is not None
                and not getattr(backend, "last_cached_tokens", 0)
                and isinstance(prefill, (int, float))
                and math.isfinite(prefill)
                and prefill >= 0
            ):
                # Cold prefill is cached for the next step. Do not predict that
                # entire first-turn cost again and discard a feasible action.
                estimate = max(0.0, estimate - prefill)
            remaining = deadline - current
            if estimate > remaining:
                reason = "soft_deadline"
                trace.append(
                    {
                        "step": step,
                        "not_executed": "predicted next step exceeds soft budget",
                        "remaining_seconds": remaining,
                        "estimated_step_seconds": estimate,
                        "executed_call_count": len(env.get_tool_calls()),
                    }
                )
                break
        if (
            soft_stop_seconds
            and not soft_stop_requested
            and started + timeout - time.monotonic() < soft_stop_seconds
        ):
            messages.append(
                {
                    "role": "user",
                    "content": "Thời gian xử lý sắp hết. Kết thúc ngay bằng câu trả lời ngắn dựa trên kết quả đã có. Không gọi thêm công cụ.",
                }
            )
            soft_stop_requested = True
        try:
            if soft_deadline is not None:
                previous_step_started = time.monotonic()
                if previous_step_started >= deadline:
                    reason = "soft_deadline"
                    break
            # An admitted step keeps the control token budget. A fixed T4 token
            # rate would truncate valid responses on faster GPUs such as A30.
            reply = backend.complete(
                messages, tools=tools, max_tokens=max_tokens, deadline=deadline
            )
        except TimeoutError:
            reason = (
                "soft_deadline"
                if soft_deadline is not None and time.monotonic() < started + timeout
                else "timeout"
            )
            break
        except Exception as error:  # noqa: BLE001 - keep actual calls on backend failure
            reason = "backend_error"
            trace.append(
                {
                    "step": step,
                    "error": f"{type(error).__name__}: {error}",
                    **generation_metrics(backend),
                    "executed_call_count": len(env.get_tool_calls()),
                }
            )
            break
        if time.monotonic() - started >= timeout:
            reason = "timeout"
            break
        if soft_deadline is not None and time.monotonic() >= completion_deadline:
            reason = "soft_deadline"
            break
        base_event = {
            "step": step,
            "model_output": reply,
            "prompt_tokens": getattr(backend, "last_prompt_tokens", None),
            "cached_prompt_tokens": getattr(backend, "last_cached_tokens", None),
            **generation_metrics(backend),
            "executed_call_count": len(env.get_tool_calls()),
        }
        if soft_stop_requested:
            base_event["soft_stop_requested"] = True
        try:
            parsed_reply, reasoning = reply, ""
            if rationale:
                from .rationale import separate_rationale

                parsed_reply, reasoning = separate_rationale(reply)
            plan, preamble = parse_native_plan(
                parsed_reply,
                catalog,
                normalize_arguments=normalize_arguments,
                protocol=protocol,
            )
            if not plan and getattr(backend, "last_finish_reason", None) == "length":
                raise ValueError("Truncated assistant text is not a completion signal")
            if reasoning:
                # Retain prior generated reasons in context, as in rationale SFT.
                # Only the text after the closing tag reaches the tool parser.
                preamble = reasoning + ("\n" + preamble if preamble else "")
        except (ValueError, TypeError) as error:
            trace.append({**base_event, "validation_error": str(error)})
            messages.append(
                {
                    "role": "assistant",
                    "content": "[Rejected proposal; no calls executed]\n" + reply,
                }
            )
            messages.append(
                {
                    "role": "user",
                    "content": "Chưa thực thi. Sửa định dạng tool call theo template: "
                    + str(error),
                }
            )
            continue
        if plan and soft_stop_requested:
            reason = "soft_stop"
            trace.append(
                {
                    **base_event,
                    "not_executed": "soft stop",
                    "proposals_blocked": len(plan),
                }
            )
            break
        if not plan:
            if (
                failed_action_recheck
                and not completion_rechecked
                and step + 1 < max_steps
                and len(env.get_tool_calls()) < max_calls
                and deadline - time.monotonic() >= max(6.0, min_generation_seconds)
            ):
                from .failed_action_recheck import failed_action_feedback

                feedback = failed_action_feedback(
                    trace, catalog, {t["function"]["name"] for t in tools}
                )
                if feedback is not None:
                    completion_rechecked = True
                    trace.append(
                        {
                            **base_event,
                            "failed_action_recheck": feedback["candidate_tools"],
                        }
                    )
                    messages.append({"role": "assistant", "content": reply})
                    messages.append({"role": "user", "content": feedback["content"]})
                    continue
            if (
                completion_recheck
                and not completion_rechecked
                and step + 1 < max_steps
                and len(env.get_tool_calls()) < max_calls
                and deadline - time.monotonic() >= max(6.0, min_generation_seconds)
            ):
                from .completion_recheck import completion_feedback

                feedback = completion_feedback(
                    item,
                    env.get_tool_calls(),
                    catalog,
                    {t["function"]["name"] for t in tools},
                )
                if feedback is not None:
                    completion_rechecked = True
                    trace.append(
                        {
                            **base_event,
                            "completion_recheck": feedback["candidate_tools"],
                        }
                    )
                    messages.append({"role": "assistant", "content": reply})
                    messages.append({"role": "user", "content": feedback["content"]})
                    continue
            if recheck_empty_done and step == 0 and not env.get_tool_calls():
                trace.append({**base_event, "empty_done_rechecked": True})
                messages.append({"role": "assistant", "content": reply})
                messages.append({"role": "user", "content": SYSTEM_RECHECK_EMPTY_DONE})
                continue
            reason = "final_text"
            trace.append({**base_event, "final_text": True})
            break
        proposals, observations = [], []
        recovery_origin = None
        arithmetic_facts = []
        empty_read_facts = []
        finish = False
        ask_sent = False
        turn_evidence = set(evidence)
        for index, action in enumerate(plan):
            event = {
                **base_event,
                "proposal_index": index,
                "executed_call_count": len(env.get_tool_calls()),
            }
            if time.monotonic() - started >= timeout:
                reason, finish = "timeout", True
                trace.append({**event, "not_executed": "deadline"})
                break
            if soft_deadline is not None and time.monotonic() >= completion_deadline:
                reason, finish = "soft_deadline", True
                trace.append({**event, "not_executed": "soft_deadline"})
                break
            if len(env.get_tool_calls()) >= max_calls:
                reason, finish = "max_calls", True
                trace.append({**event, "not_executed": "call budget"})
                break
            name, args = action["name"], action["arguments"]
            if payment_source_grounding:
                from .payment_source import repair_payment_source

                action, source_repair = repair_payment_source(
                    action, item, payment_observations
                )
                if source_repair is not None:
                    event["payment_source_grounding"] = source_repair
                    name, args = action["name"], action["arguments"]
            if phone_digit_grounding:
                from .phone_digits import repair_phone_digits

                action, digit_repair = repair_phone_digits(action, item)
                if digit_repair is not None:
                    event["phone_digit_grounding"] = digit_repair
                    name, args = action["name"], action["arguments"]
            if contact_ambiguity_guard:
                from .contact_ambiguity import clarify_ambiguous_contact

                action, clarification = clarify_ambiguous_contact(
                    action, item, contact_observations
                )
                if clarification is not None:
                    event["contact_ambiguity"] = clarification
                    name, args = action["name"], action["arguments"]
            if appliance_ambiguity_guard:
                from .appliance_ambiguity import clarify_appliance

                action, clarification = clarify_appliance(
                    action, item, appliance_observations
                )
                if clarification is not None:
                    event["appliance_ambiguity"] = clarification
                    name, args = action["name"], action["arguments"]
            call_id = f"call_{step}_{index}"
            proposals.append({"id": call_id, "type": "function", "function": action})
            try:
                if name not in allowed or name not in catalog:
                    raise ValueError("Tool is not available for this sample")
                if light_exception_guard:
                    from .light_exception import blocked_light

                    blocked = blocked_light(action, item, light_observations)
                    if blocked is not None:
                        event["light_exception"] = blocked
                        raise ValueError(
                            "Not executed: this light is in a room the user explicitly "
                            "excluded because its fan/climate device is active in the "
                            "latest status result. Preserve this light and continue "
                            "only with other requested actions."
                        )
                if visible_grounding:
                    repaired, repairs = repair_visible_call(
                        action, catalog, turn_grounding
                    )
                    event["visible_grounding_repairs"] = repairs
                    action, args = repaired, repaired["arguments"]
                    proposals[-1]["function"] = action
                if argument_repair_rules is not None:
                    repaired = repair_call(
                        action,
                        catalog,
                        initial_environment,
                        argument_repair_rules,
                        enabled=True,
                    )
                    event["argument_repair_applied"] = repaired != action
                    action, args = repaired, repaired["arguments"]
                    proposals[-1]["function"] = action
                if normalize_arguments:
                    args = normalize_tool_arguments(args, catalog[name]["parameters"])
                    action = {"name": name, "arguments": args}
                    proposals[-1]["function"] = action
                extra = set(args) - set(
                    catalog[name]["parameters"].get("properties", {})
                )
                if extra:
                    raise ValueError(f"Unknown arguments: {sorted(extra)}")
                validation = env.validate(name, args)
                if not validation["ok"]:
                    raise ValueError(validation["error"])
                if ask_continues and name == "sys.ask_missing_info":
                    target = args.get("tool_name")
                    if not isinstance(target, str) or not target:
                        raise ValueError(
                            "Missing-info tool_name must be a nonempty string."
                        )
                    if target in asked_targets:
                        raise ValueError(
                            "Already asked for this tool_name; do not repeat the question. "
                            "Complete other feasible work or finish."
                        )
                # A later proposal may not guess an ID that only becomes known
                # after a write in the same response. Replan with that observation.
                validate_references(name, args, catalog, turn_evidence)
            except (ValueError, TypeError) as error:
                result = {"ok": False, "not_executed": True, "error": str(error)}
                observations.append(
                    {
                        "role": "tool",
                        "name": name,
                        "tool_call_id": call_id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
                trace.append(
                    {
                        **event,
                        "validation_error": str(error),
                        "deferred_proposals": len(plan) - index,
                    }
                )
                break
            signature = (
                (
                    name,
                    json.dumps(
                        args,
                        sort_keys=True,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        allow_nan=False,
                    ),
                )
                if block_repeated_calls
                else None
            )
            if block_repeated_calls and signature in executed_signatures:
                result = {
                    "ok": False,
                    "not_executed": True,
                    "error": "This identical call was already executed in this sample. Use its result or finish.",
                }
                observations.append(
                    {
                        "role": "tool",
                        "name": name,
                        "tool_call_id": call_id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
                trace.append(
                    {
                        **event,
                        "repeated_call_blocked": True,
                        "deferred_proposals": len(plan) - index - 1,
                    }
                )
                break
            before_calls = len(env.get_tool_calls()) if block_repeated_calls else 0
            try:
                result = env.call(name, args)
            except Exception as error:  # noqa: BLE001 - retain runtime's actual call log
                reason, finish = "tool_error", True
                trace.append(
                    {
                        **event,
                        "error": f"{type(error).__name__}: {error}",
                        "executed_call_count": len(env.get_tool_calls()),
                    }
                )
                break
            if block_repeated_calls and len(env.get_tool_calls()) > before_calls:
                executed_signatures.add(signature)
            evidence.update(evidence_strings(result))
            if empty_read_review and not empty_read_reviewed:
                from .empty_read_feedback import empty_read_feedback

                feedback = empty_read_feedback(action, result, catalog)
                if feedback is not None:
                    empty_read_reviewed = True
                    empty_read_facts.append(feedback["content"])
                    event["empty_read_feedback"] = feedback
            if price_comparison_feedback:
                from .price_comparison import price_comparison

                fact = price_comparison(item, action, result)
                if fact is not None:
                    arithmetic_facts.append(fact["content"])
                    event["price_comparison"] = fact
            if payment_source_grounding:
                payment_observations.append((action, result))
            if contact_ambiguity_guard:
                contact_observations.append((action, result))
            if appliance_ambiguity_guard:
                appliance_observations.append((action, result))
            if light_exception_guard:
                light_observations.append((action, result))
            if grounding_sources is not None:
                grounding_sources.append(
                    (catalog[name].get("app", name.split(".")[0]), result)
                )
            observations.append(
                {
                    "role": "tool",
                    "name": name,
                    "tool_call_id": call_id,
                    "content": json.dumps(
                        result, ensure_ascii=False, separators=(",", ":")
                    ),
                }
            )
            if untranslated_fallback:
                note = untranslated_note(action, result)
                if note:
                    observations[-1]["content"] += "\n" + note
                    event["controller_recovery"] = {
                        "kind": "untranslated_fallback",
                        "fired": False,
                        "note_appended": True,
                        "note": note,
                    }
            if recover_empty_search:
                recovery_origin = (
                    (copy.deepcopy(action), result)
                    if catalog[name].get("kind") == "read"
                    else None
                )
            event.update(
                {
                    "executed": action,
                    "result": result,
                    "executed_call_count": len(env.get_tool_calls()),
                }
            )
            if name == "sys.ask_missing_info":
                if not ask_continues:
                    reason, finish = "ask_missing_info", True
                else:
                    asked_targets.add(args["tool_name"])
                    ask_sent = True
                    event.update(
                        {
                            "ask_continued": True,
                            "observation_barrier": True,
                            "deferred_proposals": len(plan) - index - 1,
                        }
                    )
                trace.append(event)
                break
            if (
                batch_grounded_reads
                and catalog[name].get("kind") == "read"
                and result.get("ok") is True
                and result.get("done") is not False
                and index + 1 < len(plan)
                and grounded_read(plan[index + 1], catalog, allowed, turn_evidence)
            ):
                trace.append({**event, "read_batch_continued": True})
                continue
            if (
                catalog[name].get("kind", "read") == "read"
                or result.get("ok") is False
                or result.get("done") is False
            ):
                trace.append(
                    {
                        **event,
                        "observation_barrier": True,
                        "deferred_proposals": len(plan) - index - 1,
                    }
                )
                break
            trace.append(event)
        if finish:
            break
        if proposals:
            messages.append(
                {"role": "assistant", "content": preamble, "tool_calls": proposals}
            )
            messages.extend(observations)
            if recovery_origin is not None:
                original, recovery_result = recovery_origin
                candidates = recovery_candidates(
                    original, recovery_result, catalog, allowed
                )
                for recovery_index, candidate in enumerate(candidates):
                    if not empty_read_result(recovery_result):
                        break
                    action = candidate["action"]
                    name, args = action["name"], action["arguments"]
                    recovery_event = {
                        "step": step,
                        "controller_recovery": {
                            "kind": "recover_empty_search",
                            "fired": False,
                            "stage": candidate["stage"],
                            "original_call": original,
                            "attempt": recovery_index + 1,
                        },
                        "executed_call_count": len(env.get_tool_calls()),
                    }
                    remaining = min(deadline, completion_deadline) - time.monotonic()
                    if recovery_count >= max_recovery_calls or len(
                        env.get_tool_calls()
                    ) >= min(max_calls, 10):
                        trace.append(
                            {
                                **recovery_event,
                                "not_executed": "recovery or call budget",
                            }
                        )
                        break
                    if remaining <= max(min_generation_seconds, 0.0):
                        trace.append(
                            {**recovery_event, "not_executed": "recovery deadline"}
                        )
                        break
                    signature = (
                        name,
                        json.dumps(
                            args,
                            sort_keys=True,
                            ensure_ascii=False,
                            separators=(",", ":"),
                            allow_nan=False,
                        ),
                    )
                    if block_repeated_calls and signature in executed_signatures:
                        trace.append(
                            {**recovery_event, "not_executed": "repeated recovery call"}
                        )
                        continue
                    validation = env.validate(name, args)
                    if validation.get("ok") is not True:
                        trace.append(
                            {
                                **recovery_event,
                                "not_executed": "schema",
                                "validation_error": validation.get("error"),
                            }
                        )
                        break
                    before = len(env.get_tool_calls())
                    try:
                        recovery_result = env.call(name, args)
                    except Exception as error:  # noqa: BLE001 - preserve real call journal
                        recovery_event["controller_recovery"]["fired"] = (
                            len(env.get_tool_calls()) > before
                        )
                        trace.append(
                            {
                                **recovery_event,
                                "error": f"{type(error).__name__}: {error}",
                                "executed_call_count": len(env.get_tool_calls()),
                            }
                        )
                        reason, finish = "tool_error", True
                        break
                    recovery_count += 1
                    recovery_event["controller_recovery"].update(
                        fired=True,
                        produced_nonempty_list=any(list_lengths(recovery_result)),
                    )
                    if block_repeated_calls and len(env.get_tool_calls()) > before:
                        executed_signatures.add(signature)
                    messages.extend(
                        recovery_messages(
                            action, recovery_result, f"recovery_{step}_{recovery_index}"
                        )
                    )
                    evidence.update(evidence_strings(recovery_result))
                    if contact_ambiguity_guard:
                        contact_observations.append((action, recovery_result))
                    if appliance_ambiguity_guard:
                        appliance_observations.append((action, recovery_result))
                    if light_exception_guard:
                        light_observations.append((action, recovery_result))
                    if payment_source_grounding:
                        payment_observations.append((action, recovery_result))
                    if grounding_sources is not None:
                        grounding_sources.append(
                            (
                                catalog[name].get("app", name.split(".")[0]),
                                recovery_result,
                            )
                        )
                    trace.append(
                        {
                            **recovery_event,
                            "executed": action,
                            "result": recovery_result,
                            "executed_call_count": len(env.get_tool_calls()),
                        }
                    )
            for fact in arithmetic_facts:
                messages.append({"role": "user", "content": fact})
            for fact in empty_read_facts:
                messages.append({"role": "user", "content": fact})
            if ask_sent:
                messages.append({"role": "user", "content": SYSTEM_ASK_CONTINUES})
        if finish:
            break
    elapsed = time.monotonic() - started
    return {"tool_calls": env.get_tool_calls(), "state_hash": env.get_state_hash()}, {
        "elapsed_seconds": round(elapsed, 4),
        "stop_reason": reason,
        "timed_out": reason == "timeout" or elapsed >= timeout,
        "executed_call_count": len(env.get_tool_calls()),
        "terminal_generation": generation_metrics(backend),
        "generation_turn_budget": max_steps,
        "call_budget": max_calls,
        "trace": trace,
    }
