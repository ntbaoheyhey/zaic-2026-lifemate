from __future__ import annotations

import copy
import time

from .numerics import FiniteLogits, cuda_dtype
from .prompt_render import render_chat
from .telemetry import reset_metrics
from .tool_cards import fit_tool_cards


class MLXBackend:
    def __init__(self, model, context_limit=16384, use_prefix_cache=True):
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        self.model, self.tokenizer = load(model)
        import mlx.core as mx

        mx.random.seed(2026)
        self.sampler = make_sampler(temp=0)
        self.context_limit = context_limit
        self.use_prefix_cache = use_prefix_cache
        self.start_sample()

    def begin_completion(self):
        reset_metrics(self)
        if not self.use_prefix_cache:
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

    @staticmethod
    def stable_cache_boundary(prompt, stable, chunk_size=512):
        if prompt[: len(stable)] != stable:
            return 0
        # Hybrid/recurrent prefill can have rounding differences when a cached
        # partial chunk changes the chunk grid of the next turn. Reuse only full
        # chunks; both cached and fresh execution then process the same chunks.
        return len(stable) // chunk_size * chunk_size

    def complete(self, messages, max_tokens, deadline, tools=None):
        self.begin_completion()
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import make_prompt_cache

        tools = fit_tool_cards(
            tools,
            self.tokenizer,
            messages,
            context_limit=self.context_limit,
            reserve_tokens=max_tokens,
        )
        template_options = {} if tools is None else {"tools": tools}
        prompt = render_chat(
            self.tokenizer,
            messages,
            tokenize=True,
            add_generation_prompt=True,
            **template_options,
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
        stable = render_chat(
            self.tokenizer,
            messages,
            tokenize=True,
            add_generation_prompt=False,
            **template_options,
        )
        stable_length = self.stable_cache_boundary(prompt, stable)

        def progress(processed, total):
            if time.monotonic() >= deadline:
                raise TimeoutError("Local prefill deadline exceeded")

        # Cache the conversation BEFORE the generation header. Some templates add
        # empty thinking tags to that header but omit them when rendering history.
        # Prefill the stable boundary explicitly; recurrent caches cannot be trimmed.
        snapshot = None
        explicit_prefill_started = time.monotonic()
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
        explicit_prefill_seconds = time.monotonic() - explicit_prefill_started
        self.last_prefill_seconds = explicit_prefill_seconds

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
                self.last_generated_tokens = result.generation_tokens
                self.last_finish_reason = result.finish_reason
                if result.prompt_tps > 0:
                    self.last_prefill_seconds = (
                        explicit_prefill_seconds
                        + result.prompt_tokens / result.prompt_tps
                    )
                if result.generation_tps > 0:
                    self.last_generate_seconds = (
                        result.generation_tokens / result.generation_tps
                    )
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
    def __init__(
        self, model, context_limit=16384, cuda_attention="auto", precision="auto"
    ):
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
        dtype = cuda_dtype(torch, precision=precision)
        config = AutoConfig.from_pretrained(
            model, local_files_only=True, trust_remote_code=False
        )
        model_class = (
            AutoModelForMultimodalLM
            if config.model_type == "qwen3_5"
            else AutoModelForCausalLM
        )
        from .cuda_attention import configure_attention

        attention_options = configure_attention(cuda_attention)
        self.model = model_class.from_pretrained(
            model,
            torch_dtype=dtype,
            **attention_options,
            device_map="auto",
            trust_remote_code=False,
            local_files_only=True,
        ).eval()
        self.context_limit = context_limit
        self.prefix_cache = None

    def start_sample(self):
        if getattr(self, "prefix_cache", None) is not None:
            self.prefix_cache.clear()

    def complete(self, messages, max_tokens, deadline, tools=None):
        reset_metrics(self)
        import torch
        from transformers import (
            LogitsProcessorList,
            StoppingCriteria,
            StoppingCriteriaList,
        )

        first_token_at = []

        class Deadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                if not first_token_at:
                    first_token_at.append(time.monotonic())
                return time.monotonic() >= deadline

        tools = fit_tool_cards(
            tools,
            self.tokenizer,
            messages,
            context_limit=self.context_limit,
            reserve_tokens=max_tokens,
        )
        template_options = {} if tools is None else {"tools": tools}
        tokens = render_chat(
            self.tokenizer,
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=False,
            **template_options,
        ).to(self.model.device)
        size = tokens.shape[-1]
        self.last_prompt_tokens, self.last_cached_tokens = size, 0
        if size + max_tokens > self.context_limit:
            raise ValueError(
                f"Context budget exceeded: {size} + {max_tokens} > {self.context_limit}"
            )
        generated_at = time.monotonic()
        eos = self.completion_eos_ids()
        with torch.inference_mode():
            cache_options = {}
            if getattr(self, "prefix_cache", None) is not None:
                stable = render_chat(
                    self.tokenizer,
                    messages,
                    tokenize=True,
                    add_generation_prompt=False,
                    return_dict=False,
                    **template_options,
                )
                cache, reused = self.prefix_cache.prepare(
                    self.model, tokens, stable, deadline
                )
                self.last_cached_tokens = reused
                if cache is not None:
                    cache_options["past_key_values"] = cache
            output = self.model.generate(
                tokens,
                max_new_tokens=max_tokens,
                do_sample=False,
                eos_token_id=eos or None,
                stopping_criteria=StoppingCriteriaList([Deadline()]),
                logits_processor=LogitsProcessorList(
                    [FiniteLogits(), *getattr(self, "logits_processors", ())]
                ),
                **cache_options,
            )
        ended_at = time.monotonic()
        self.last_generated_tokens = output.shape[-1] - size
        ended = bool(self.last_generated_tokens and int(output[0, -1]) in eos)
        self.last_finish_reason = (
            "stop"
            if ended
            else "length"
            if self.last_generated_tokens >= max_tokens
            else "stop"
        )
        self.last_prefill_seconds = (
            first_token_at[0] if first_token_at else ended_at
        ) - generated_at
        self.last_generate_seconds = ended_at - (
            first_token_at[0] if first_token_at else ended_at
        )
        if time.monotonic() >= deadline and not ended:
            raise TimeoutError("Local generation deadline exceeded")
        return self.decode_completion(
            output[0, size:].tolist(), native=tools is not None
        )

    def completion_eos_ids(self):
        # Some pinned checkpoints declare only end-of-text in the model config,
        # while their chat tokenizer uses a different end-of-turn token. Stop at
        # either boundary so generation cannot invent subsequent dialogue turns.
        eos = self.model.generation_config.eos_token_id
        values = list(eos) if isinstance(eos, (list, tuple)) else [eos]
        values.append(getattr(self.tokenizer, "eos_token_id", None))
        return list(dict.fromkeys(v for v in values if v is not None))

    def decode_completion(self, tokens, native=False):
        if not native:
            return self.tokenizer.decode(tokens, skip_special_tokens=True)
        tokens = list(tokens)
        eos = self.completion_eos_ids()
        while tokens and tokens[-1] in eos:
            tokens.pop()
        return self.tokenizer.decode(tokens, skip_special_tokens=False)


def load_backend(name, model, context_limit, use_prefix_cache=True):
    if not 1 <= context_limit <= 16384:
        raise ValueError("Context limit must be between 1 and 16384.")
    if name == "mlx":
        return MLXBackend(model, context_limit, use_prefix_cache=use_prefix_cache)
    if not use_prefix_cache:
        raise ValueError("--no-prefix-cache is only supported by the MLX backend")
    return TransformersBackend(model, context_limit)
