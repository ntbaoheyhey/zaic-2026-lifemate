"""Paired MLX generation smoke for LMFE; no ToolEnv or LifeMate score claim."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path


def action_schema():
    return {
        "anyOf": [
            {
                "type": "object",
                "properties": {
                    "action": {"enum": ["finish"]},
                },
                "required": ["action"],
                "additionalProperties": False,
            },
            {
                "type": "object",
                "properties": {
                    "action": {"enum": ["call"]},
                    "name": {"enum": ["alarm.create"]},
                    "arguments": {
                        "type": "object",
                        "properties": {"time": {"type": "string"}},
                        "required": ["time"],
                        "additionalProperties": False,
                    },
                },
                "required": ["action", "name", "arguments"],
                "additionalProperties": False,
            },
        ]
    }


def tokenizer_data_without_torch(tokenizer):
    """Use LMFE's token data API without importing its PyTorch adapter.

    This is the same tokenizer construction exercised by contract-02. The
    decoder below uses MLX, so Transformers generation/torch is unnecessary.
    """
    from lmformatenforcer import TokenEnforcerTokenizerData

    zero = tokenizer.encode("0", add_special_tokens=False)[-1]
    special = set(tokenizer.all_special_ids)
    regular = []
    for token_id in range(len(tokenizer)):
        if token_id in special:
            continue
        after = tokenizer.decode([zero, token_id])[1:]
        single = tokenizer.decode([token_id])
        regular.append((token_id, after, len(after) > len(single)))
    return TokenEnforcerTokenizerData(
        regular,
        lambda ids: tokenizer.decode(ids).rstrip("�"),
        tokenizer.eos_token_id,
        False,
        len(tokenizer),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="models/qwen3.5-4b-4bit")
    parser.add_argument("--output", required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if owner.get("session") != "L" or owner.get("job") != args.job:
        raise ValueError("Caller must own shared Mac lock")
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Use a new output ID")
    import jsonschema
    import mlx.core as mx
    from lmformatenforcer import JsonSchemaParser, TokenEnforcer
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    from transformers import AutoTokenizer

    model, tokenizer = load(args.model)
    hf_tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    setup_at = time.perf_counter()
    tokenizer_data = tokenizer_data_without_torch(hf_tokenizer)
    setup = time.perf_counter() - setup_at
    schema = action_schema()
    requests = [
        ("call", "Đặt báo thức lúc 07:00.", "07:00"),
        ("finish", "Cảm ơn nhé, không cần làm gì thêm.", None),
        ("call", "Đặt báo thức lúc 18:30.", "18:30"),
    ]
    records = []
    mask_times = []
    for index, (expected, request, expected_time) in enumerate(requests):
        # Alternate order to reduce systematic warm-up/order bias.
        for constrained in [False, True] if index % 2 == 0 else [True, False]:
            mx.random.seed(2026)
            prompt = tokenizer.apply_chat_template(
                [
                    {
                        "role": "system",
                        "content": "Chỉ xuất JSON theo schema. alarm.create tạo báo "
                        "thức, time dùng HH:MM; finish nếu không cần hành động. "
                        + json.dumps(schema, ensure_ascii=False),
                    },
                    {"role": "user", "content": request},
                ],
                tokenize=True,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            enforcer = TokenEnforcer(tokenizer_data, JsonSchemaParser(schema))
            local_times = []
            prefix_length = len(prompt)

            def mask(
                tokens,
                logits,
                prefix_length=prefix_length,
                enforcer=enforcer,
                local_times=local_times,
            ):
                started = time.perf_counter()
                generated = tokens.tolist()[prefix_length:]
                allowed = enforcer.get_allowed_tokens(generated).allowed_tokens
                additive = mx.full(logits.shape, -float("inf"))
                additive[:, mx.array(allowed)] = 0
                value = logits + additive
                mx.eval(value)
                local_times.append(time.perf_counter() - started)
                return value

            started = time.perf_counter()
            pieces = []
            tokens = 0
            for chunk in stream_generate(
                model,
                tokenizer,
                prompt,
                max_tokens=96,
                sampler=make_sampler(temp=0),
                logits_processors=[mask] if constrained else None,
            ):
                pieces.append(chunk.text)
                tokens = chunk.generation_tokens
                if time.perf_counter() - started > 30:
                    raise TimeoutError("Grammar smoke exceeded30s")
            elapsed = time.perf_counter() - started
            response = "".join(pieces)
            valid = False
            semantic = False
            error = None
            try:
                parsed = json.loads(response)
                jsonschema.validate(parsed, schema)
                valid = True
                semantic = parsed["action"] == expected and (
                    expected == "finish"
                    or parsed.get("arguments", {}).get("time") == expected_time
                )
            except (ValueError, jsonschema.ValidationError) as exc:
                error = str(exc).splitlines()[0][:200]
            records.append(
                {
                    "case": index,
                    "constrained": constrained,
                    "response": response,
                    "schema_valid": valid,
                    "expected_action_and_time": semantic,
                    "elapsed_seconds": elapsed,
                    "generation_tokens": tokens,
                    "mask_calls": len(local_times),
                    "mask_total_seconds": sum(local_times),
                    "error": error,
                }
            )
            mask_times.extend(local_times)
            print(records[-1], flush=True)
    result = {
        "job": args.job,
        "kind": "MLX/Qwen tokenizer+model paired grammar smoke; no T4/A30 inference",
        "package": "lm-format-enforcer==0.11.3",
        "setup_seconds": setup,
        "records": records,
        "schema": schema,
        "mask_median_ms": statistics.median(mask_times) * 1000,
        "caveats": [
            "Synthetic tiny action schema, not native XML controller integration",
            "No ToolEnv/actual calls; no LifeMate score",
            "Six decodes not a latency benchmark; output lengths may differ",
            "Grammar does not guarantee semantic correctness",
        ],
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
