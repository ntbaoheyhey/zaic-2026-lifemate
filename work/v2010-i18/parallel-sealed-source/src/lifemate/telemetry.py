"""Generation metadata; never changes prompts or action decisions."""

FIELDS = ("finish_reason", "generated_tokens", "prefill_seconds", "generate_seconds")


def reset_metrics(backend):
    for key in FIELDS:
        setattr(backend, "last_" + key, None)


def generation_metrics(backend):
    return {key: getattr(backend, "last_" + key, None) for key in FIELDS}
