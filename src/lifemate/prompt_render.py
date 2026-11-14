"""The shared chat-template contract for inference and assistant-only SFT."""

from __future__ import annotations


def render_chat(
    tokenizer,
    messages,
    *,
    tools=None,
    tokenize=False,
    add_generation_prompt=True,
    **options,
):
    """Preserve native template options and backend-specific tensor containers."""
    if "enable_thinking" in options:
        raise ValueError("Thinking mode is fixed by the shared render contract")
    if tools is not None:
        options["tools"] = tools
    return tokenizer.apply_chat_template(
        messages,
        tokenize=tokenize,
        add_generation_prompt=add_generation_prompt,
        enable_thinking=False,
        **options,
    )


def render_pair(
    messages, assistant, tools, tokenizer, *, context_limit=16384, tool_cards=None
):
    """Render one full assistant target, with an exact inference-prefix mask."""
    from .tool_cards import apply_tool_cards, fit_tool_cards, load_tool_cards

    tools = fit_tool_cards(
        apply_tool_cards(tools, load_tool_cards(tool_cards)),
        tokenizer,
        [*messages, assistant],
        context_limit=context_limit,
        add_generation_prompt=False,
    )
    prompt = render_chat(tokenizer, messages, tools=tools)
    full = render_chat(
        tokenizer, [*messages, assistant], tools=tools, add_generation_prompt=False
    )
    if not full.startswith(prompt):
        raise ValueError("Training serialization is not prefixed by inference prompt")
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    full_ids = tokenizer.encode(full, add_special_tokens=False)
    if full_ids[: len(prompt_ids)] != prompt_ids:
        raise ValueError("Token boundary crosses the prompt/completion loss mask")
    if len(full_ids) > context_limit:
        raise ValueError("Rendered pair exceeds context limit; never truncate or drop")
    return {
        "prompt": prompt,
        "completion": full[len(prompt) :],
        "prompt_tokens": len(prompt_ids),
        "completion_tokens": len(full_ids) - len(prompt_ids),
        "total_tokens": len(full_ids),
    }


def assert_render_parity(expected, actual):
    """Fail on any UTF-8 byte or token-boundary drift, without printing data."""
    keys = (
        "prompt",
        "completion",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
    )
    for key in keys:
        if key not in expected or key not in actual:
            raise ValueError("Missing render parity field: " + key)
        a, b = expected[key], actual[key]
        if key in {"prompt", "completion"}:
            a, b = a.encode("utf-8"), b.encode("utf-8")
        if a != b:
            raise ValueError("Render parity mismatch: " + key)
