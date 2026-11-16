"""Generate short train-only rationales from gold calls and retained observations."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import time
from pathlib import Path

POOLS = ("GOLD_DEV", "NOISY_DEV", "GOLD_ALL", "NOISY_ALL")
INSTRUCTION = (
    "Viết đúng một câu tiếng Việt, tối đa 30 từ, giải thích quyết định ở bước hiện tại. "
    "Dựa vào hội thoại trước bước này và hành động chuẩn: nêu giá trị cần so sánh, "
    "điều kiện, mã đối tượng hoặc tài khoản đã chọn, và vì sao cần công cụ này. "
    "Kết quả của chính lời gọi hiện tại chỉ dùng để hiểu ví dụ; tuyệt đối không "
    "nhắc hoặc dựa vào kết quả đó như thể đã biết trước khi gọi. "
    "Nếu hành động chuẩn là dừng, giải thích vì sao không cần làm thêm dựa trên "
    "những quan sát trước đó; áp dụng cả khi không có lời gọi nào. "
    "Chỉ trả về câu giải thích, không tiêu đề, JSON, mã hay thẻ tool_call/think."
)


def key(row_id, message_index):
    return f"{row_id}:{message_index}"


def requests_for(row):
    messages = row["messages"]
    first = row["first_current_message"]
    for index, message in enumerate(messages[first:], start=first):
        if message["role"] != "assistant":
            continue
        observations = []
        for following in messages[index + 1 :]:
            if following["role"] != "tool":
                break
            observations.append(following)
        yield {
            "id": key(row["id"], index),
            "source_id": row["id"],
            "parent_id": row["parent_id"],
            "message_index": index,
            "conversation": messages[:index],
            "tools": row["tools"],
            "gold_action": message,
            "current_call_result": observations,
        }


def teacher_messages(request):
    value = {
        k: request[k]
        for k in ("conversation", "tools", "gold_action", "current_call_result")
    }
    return [
        {"role": "system", "content": INSTRUCTION},
        {"role": "user", "content": json.dumps(value, ensure_ascii=False)},
    ]


def result_values(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from result_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from result_values(child)
    elif isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (ValueError, TypeError):
            yield value
        else:
            if isinstance(parsed, (list, dict)):
                yield from result_values(parsed)
            else:
                yield value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield str(value)


def accepted_reason(text, request, tokenizer):
    """Automatic length/protocol checks and a novel-result-value leakage filter."""
    text = text.strip()
    if not text or len(tokenizer.encode(text, add_special_tokens=False)) > 60:
        return False, "empty_or_over_60_tokens"
    if any(marker in text for marker in ("{", "}", "<", ">", "```", "\n")):
        return False, "protocol_or_multiline"
    context = json.dumps(
        [request["conversation"], request["gold_action"]], ensure_ascii=False
    ).casefold()
    folded = text.casefold()
    for observation in request["current_call_result"]:
        for value in result_values(observation.get("content", "")):
            value = value.strip().casefold()
            if (
                value
                and value not in context
                and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", folded)
            ):
                return False, "current_result_value"
    if request["current_call_result"] and any(
        phrase in folded
        for phrase in (
            "kết quả lời gọi",
            "vừa trả về",
            "sau khi gọi",
            "đã tạo thành công",
        )
    ):
        return False, "current_result_reference"
    return True, None


def annotate(row, accepted):
    result = copy.deepcopy(row)
    for request in requests_for(row):
        text = accepted.get(request["id"])
        if text is None:
            return None
        message = result["messages"][request["message_index"]]
        content = message.get("content") or ""
        message["content"] = f"<think>{text}</think>" + (
            "\n" + content if content else ""
        )
    result["kind"] = "rationale-" + row["kind"]
    return result


def load_sources(repo, datasets):
    from v22_data import validate_sources

    rows, pools = {}, {}
    for name in POOLS:
        info = datasets["pools"][name]
        payload = (Path(repo) / info["messages"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != info["messages_sha256"]:
            raise ValueError("Frozen rationale source changed")
        values = [json.loads(line) for line in payload.splitlines()]
        validate_sources(
            values, datasets["excluded_ancestry"], final_all_data=name.endswith("_ALL")
        )
        pools[name] = [row["id"] for row in values]
        for row in values:
            if row["id"] in rows and rows[row["id"]] != row:
                raise ValueError("One rationale source has different conversations")
            rows[row["id"]] = row
    return rows, pools


def run_teacher(requests, model, config, output, seconds):
    from vllm import LLM, SamplingParams

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    deadline = time.monotonic() + seconds
    backend = LLM(
        model=str(model),
        dtype="float16",
        quantization=config["quantization"],
        tensor_parallel_size=2,
        max_model_len=config["max_model_len"],
        max_num_seqs=config["max_num_seqs"],
        gpu_memory_utilization=config["gpu_memory_utilization"],
        enforce_eager=True,
        trust_remote_code=False,
        disable_log_stats=True,
    )
    tokenizer = backend.get_tokenizer()
    params = SamplingParams(temperature=0, max_tokens=96, seed=20261113)
    attempted, accepted = 0, 0
    with (output / "reasons.jsonl").open("x") as handle:
        for start in range(0, len(requests), config["max_num_seqs"]):
            if time.monotonic() >= deadline:
                break
            batch, prompts = [], []
            for request in requests[start : start + config["max_num_seqs"]]:
                prompt = tokenizer.apply_chat_template(
                    teacher_messages(request),
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                if len(tokenizer.encode(prompt)) + 96 > config["max_model_len"]:
                    record = {
                        "id": request["id"],
                        "accepted": False,
                        "reason": "context_limit",
                        "text": "",
                    }
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    attempted += 1
                else:
                    batch.append(request)
                    prompts.append(prompt)
            if prompts:
                outcomes = backend.generate(prompts, params, use_tqdm=False)
                for request, outcome in zip(batch, outcomes, strict=True):
                    reply = outcome.outputs[0]
                    good, reason = accepted_reason(reply.text, request, tokenizer)
                    if reply.finish_reason != "stop":
                        good, reason = False, "truncated"
                    handle.write(
                        json.dumps(
                            {
                                "id": request["id"],
                                "source_id": request["source_id"],
                                "accepted": good,
                                "reason": reason,
                                "text": reply.text.strip(),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    attempted += 1
                    accepted += int(good)
            handle.flush()
            (output / "progress.json").write_text(
                json.dumps(
                    {
                        "attempted": attempted,
                        "accepted": accepted,
                        "total": len(requests),
                    }
                )
                + "\n"
            )
    summary = {
        "attempted": attempted,
        "accepted": accepted,
        "total": len(requests),
        "complete": attempted == len(requests),
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args()
    sources = [json.loads(line) for line in args.sources.read_text().splitlines()]
    requests = [request for row in sources for request in requests_for(row)]
    print(
        json.dumps(
            run_teacher(
                requests,
                args.model,
                json.loads(args.config.read_text()),
                args.output,
                args.seconds,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
