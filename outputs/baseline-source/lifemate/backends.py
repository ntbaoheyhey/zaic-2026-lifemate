from __future__ import annotations

import time


class MLXBackend:
    def __init__(self, model, context_limit=16384):
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        self.model, self.tokenizer = load(model)
        self.sampler = make_sampler(temp=0)
        self.context_limit = context_limit
        self.start_sample()

    def start_sample(self):
        self.prompt_cache = None
        self.cached_tokens = []

    @staticmethod
    def reusable_prefix(prompt, cached_tokens):
        n = len(cached_tokens)
        return n if n and len(prompt) > n and prompt[:n] == cached_tokens else 0

    def complete(self, messages, max_tokens, deadline):
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import (
            can_trim_prompt_cache,
            make_prompt_cache,
            trim_prompt_cache,
        )

        prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True
        )
        if len(prompt) + max_tokens > self.context_limit:
            raise ValueError(
                f"Context budget exceeded: {len(prompt)} + {max_tokens} > {self.context_limit}"
            )
        pieces = []
        prefix = self.reusable_prefix(prompt, self.cached_tokens)
        if not prefix:
            self.prompt_cache = make_prompt_cache(self.model)
        self.last_prompt_tokens, self.last_cached_tokens = len(prompt), prefix
        try:
            for result in stream_generate(
                self.model,
                self.tokenizer,
                prompt=prompt[prefix:],
                prompt_cache=self.prompt_cache,
                sampler=self.sampler,
                max_tokens=max_tokens,
            ):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Local generation deadline exceeded")
                pieces.append(result.text)
        finally:
            # Cache only input tokens whose identity is known, never guess tokenization
            # of generated text. Hybrid/non-trimmable caches fall back to fresh prefill.
            offset = getattr(self.prompt_cache[0], "offset", 0)
            if (
                can_trim_prompt_cache(self.prompt_cache)
                and isinstance(offset, int)
                and offset >= len(prompt)
            ):
                trim_prompt_cache(self.prompt_cache, offset - len(prompt))
                self.cached_tokens = list(prompt)
            else:
                self.start_sample()
        return "".join(pieces)


class TransformersBackend:
    def __init__(self, model, context_limit=16384):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if not torch.cuda.is_available():
            raise RuntimeError(
                "Transformers backend expects CUDA; use --backend mlx on Apple Silicon."
            )
        torch.manual_seed(2026)
        self.tokenizer = AutoTokenizer.from_pretrained(
            model, trust_remote_code=False, local_files_only=True
        )
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        self.model = AutoModelForCausalLM.from_pretrained(
            model,
            torch_dtype=dtype,
            device_map="auto",
            trust_remote_code=False,
            local_files_only=True,
        ).eval()
        self.context_limit = context_limit

    def complete(self, messages, max_tokens, deadline):
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        class Deadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return time.monotonic() >= deadline

        tokens = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_tensors="pt"
        ).to(self.model.device)
        size = tokens.shape[-1]
        if size + max_tokens > self.context_limit:
            raise ValueError(
                f"Context budget exceeded: {size} + {max_tokens} > {self.context_limit}"
            )
        with torch.inference_mode():
            output = self.model.generate(
                tokens,
                max_new_tokens=max_tokens,
                do_sample=False,
                stopping_criteria=StoppingCriteriaList([Deadline()]),
            )
        if time.monotonic() >= deadline:
            raise TimeoutError("Local generation deadline exceeded")
        return self.tokenizer.decode(output[0, size:], skip_special_tokens=True)


def load_backend(name, model, context_limit):
    if not 1 <= context_limit <= 16384:
        raise ValueError("Context limit must be between 1 and 16384.")
    return (MLXBackend if name == "mlx" else TransformersBackend)(model, context_limit)
