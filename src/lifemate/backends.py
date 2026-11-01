from __future__ import annotations

import copy
import time


class MLXBackend:
    def __init__(self, model, context_limit=16384):
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        self.model, self.tokenizer = load(model)
        import mlx.core as mx

        mx.random.seed(2026)
        self.sampler = make_sampler(temp=0)
        self.context_limit = context_limit
        self.start_sample()

    def start_sample(self):
        self.prompt_cache = None
        self.cached_tokens = []

    def memory_stats(self):
        import mlx.core as mx

        return {
            "mlx_peak_gib": round(mx.get_peak_memory() / 2**30, 3),
            "mlx_active_gib": round(mx.get_active_memory() / 2**30, 3),
        }

    @staticmethod
    def reusable_prefix(prompt, cached_tokens):
        n = len(cached_tokens)
        return n if n and len(prompt) > n and prompt[:n] == cached_tokens else 0

    def complete(self, messages, max_tokens, deadline):
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import make_prompt_cache

        prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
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
        stable = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=False, enable_thinking=False
        )
        stable_length = len(stable) if prompt[: len(stable)] == stable else 0

        def progress(processed, total):
            if time.monotonic() >= deadline:
                raise TimeoutError("Local prefill deadline exceeded")

        # Cache the conversation BEFORE the generation header. Some templates add
        # empty thinking tags to that header but omit them when rendering history.
        # Prefill the stable boundary explicitly; recurrent caches cannot be trimmed.
        snapshot = None
        if stable_length > prefix:
            for start in range(prefix, stable_length, 512):
                progress(0, 0)
                self.model(
                    mx.array(prompt[start : min(start + 512, stable_length)])[None],
                    cache=self.prompt_cache,
                )
                mx.eval([c.state for c in self.prompt_cache])
            snapshot = copy.deepcopy(self.prompt_cache)
        elif stable_length == prefix and prefix:
            snapshot = copy.deepcopy(self.prompt_cache)
        generation_prefix = stable_length if snapshot is not None else prefix

        try:
            for result in stream_generate(
                self.model,
                self.tokenizer,
                prompt=prompt[generation_prefix:],
                prompt_cache=self.prompt_cache,
                sampler=self.sampler,
                max_tokens=max_tokens,
                prompt_progress_callback=progress,
                prefill_step_size=512,
            ):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Local generation deadline exceeded")
                pieces.append(result.text)
                self.last_finish_reason = result.finish_reason
        finally:
            if snapshot is not None:
                self.prompt_cache = snapshot
                self.cached_tokens = list(prompt[:stable_length])
            else:
                self.start_sample()
        return "".join(pieces)


class TransformersBackend:
    def __init__(self, model, context_limit=16384):
        import torch
        from transformers import (
            AutoConfig,
            AutoModelForCausalLM,
            AutoModelForMultimodalLM,
            AutoTokenizer,
        )

        if not torch.cuda.is_available():
            raise RuntimeError(
                "Transformers backend expects CUDA; use --backend mlx on Apple Silicon."
            )
        torch.manual_seed(2026)
        self.tokenizer = AutoTokenizer.from_pretrained(
            model, trust_remote_code=False, local_files_only=True
        )
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        config = AutoConfig.from_pretrained(
            model, local_files_only=True, trust_remote_code=False
        )
        model_class = (
            AutoModelForMultimodalLM
            if config.model_type == "qwen3_5"
            else AutoModelForCausalLM
        )
        self.model = model_class.from_pretrained(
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
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
            enable_thinking=False,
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
