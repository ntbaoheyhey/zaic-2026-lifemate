"""Load the merged Qwen3-2507 I10 agent and one pluggable ASR outside the sample clock."""

from pathlib import Path

from v22_release_asr import BatchedASR, sample_audio_paths

from lifemate.backends import TransformersBackend
from lifemate.data import tools_from_catalog


def seed_everything(seed=2026):
    import os
    import random

    import numpy as np
    import torch

    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


class MergedBackend(TransformersBackend):
    def start_sample(self):
        super().start_sample()
        self.context_truncations = []

    def complete(self, messages, max_tokens, deadline, tools=None):
        try:
            return super().complete(messages, max_tokens, deadline, tools)
        except ValueError as error:
            if not str(error).startswith("Context budget exceeded:"):
                raise
        from v24_release_context import fit_context

        messages, tools, receipt = fit_context(
            self.tokenizer, messages, tools, max_tokens, self.context_limit, deadline
        )
        self.context_truncations.append(receipt)
        if messages is None:
            return ""
        return super().complete(messages, max_tokens, deadline, tools)

    def __init__(self, model, *, cpu=False):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        from lifemate.cuda_attention import configure_attention
        from lifemate.cuda_cache import CudaPrefixCache

        torch.manual_seed(2026)
        self.tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
        options = (
            {"attn_implementation": "sdpa"}
            if cpu
            else configure_attention("memory-efficient")
        )
        self.model = (
            AutoModelForCausalLM.from_pretrained(
                model,
                dtype=torch.float32 if cpu else torch.float16,
                local_files_only=True,
                trust_remote_code=False,
                **options,
            )
            .to("cpu" if cpu else "cuda")
            .eval()
        )
        if (
            self.model.config.model_type != "qwen3"
            or self.model.config.tie_word_embeddings
        ):
            raise ValueError(
                "Require the explicitly untied, merged Qwen3-2507 checkpoint"
            )
        self.model.config.use_cache = True
        self.model.gradient_checkpointing_disable()
        self.context_limit = 16384
        self.prefix_cache = CudaPrefixCache(exact_boundary=True)


class ReleaseSample:
    def __init__(self, settings, *, asr=None, llm=None):
        rehearsal = asr is not None or llm is not None
        if rehearsal and (not callable(asr) or not callable(llm)):
            raise ValueError("Rehearsal requires both ASR and LLM callables")
        if rehearsal:
            from v24_release_rehearsal import CallableASR, CallableBackend

            self.root = Path(settings["root"])
            self.split, self.config = settings["split"], settings["config"]
            self.cpu = True
            self.catalog = tools_from_catalog(self.root, self.split)
            self.backend, self.asr = CallableBackend(llm), CallableASR(asr)
            self.llm_count = self.asr_count = 0
            return
        import torch

        seed_everything()
        self.root = Path(settings["root"])
        self.split = settings["split"]
        self.config = settings["config"]
        self.cpu = settings.get("cpu_smoke", False)
        if not self.cpu and (
            not torch.cuda.is_available() or torch.cuda.device_count() != 1
        ):
            raise ValueError("Expose exactly one CUDA GPU")
        torch.set_num_threads(4 if self.cpu else 2)
        self.catalog = tools_from_catalog(self.root, self.split)
        self.backend = MergedBackend(settings["model"], cpu=self.cpu)
        self.asr = BatchedASR(
            settings["asr_model"],
            settings["asr_kind"],
            cpu=self.cpu,
            release_audio=True,
        )
        self.llm_count = sum(p.numel() for p in self.backend.model.parameters())
        self.asr_count = sum(p.numel() for p in self.asr.model.parameters())
        if (
            self.llm_count >= 5_000_000_000
            or self.llm_count + self.asr_count >= 6_000_000_000
        ):
            raise ValueError("Loaded model parameters exceed the competition limit")

    def sample_environment(self, *_):
        raise RuntimeError("The parent watchdog must supply the sole ToolEnv")

    def __call__(self, row, publish):
        from lifemate.pipeline import run_sample

        self.backend.start_sample()
        if not self.cpu:
            import torch

            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
        self.asr.begin_sample(
            sample_audio_paths(row, self.root, self.split, allow_missing=True)
        )
        env = self.sample_environment(row["id"], publish)
        config = {k: v for k, v in self.config.items() if k != "context_limit"}
        prediction, trace, _ = run_sample(
            row,
            self.split,
            self.root,
            self.catalog,
            env,
            self.backend,
            asr=self.asr,
            **config,
        )
        if not self.cpu:
            torch.cuda.synchronize()
            trace["memory"] = {
                "cuda_peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3
            }
        trace.update(
            actual_llm_parameters=self.llm_count, actual_asr_parameters=self.asr_count
        )
        if getattr(self.backend, "context_truncations", None):
            trace["context_truncations"] = self.backend.context_truncations
        return {"prediction": prediction, "trace": trace}
