"""Stub only model construction/forward passes; keep the shipped agent and I/O."""

from __future__ import annotations

import inspect
import json
import os
import resource
import sys
import time
from pathlib import Path
from types import SimpleNamespace


def source_path():
    root = Path(os.environ["C_REHEARSAL_CONTEXT"]).resolve()
    source = (
        Path(os.environ["C_REHEARSAL_SOURCE"]).resolve()
        if os.environ.get("C_REHEARSAL_SOURCE")
        else root / "package"
        if (root / "package/scripts").is_dir()
        else root
    )
    sys.path[:0] = [str(source / "scripts"), str(source / "src")]
    sys.dont_write_bytecode = True
    return root


source_path()
from v22_release_asr import BatchedASR
from v22_release_model import MergedBackend, ReleaseSample

from lifemate.data import tools_from_catalog


def wire(name, arguments):
    return (
        "<tool_call>"
        + json.dumps({"name": name, "arguments": arguments})
        + "</tool_call>"
    )


def expected_calls(case, index=0):
    if index > 0:
        return [{"name": "notes.create", "arguments": {"content": "Rehearsal note."}}]
    if case == "catalog-new":
        return [
            {
                "name": "c_probe_new.apply",
                "arguments": {
                    "payload": {"enabled": True, "counts": [1, 2]},
                    "mode": "keep",
                },
            }
        ]
    if case == "loop-tool-raises":
        return [{"name": "c_probe_new.explode", "arguments": {}}]
    if case == "loop-ask":
        return [
            {
                "name": "sys.ask_missing_info",
                "arguments": {"tool_name": "notes.create", "params": ["content"]},
            }
        ]
    if case in {
        "loop-empty",
        "loop-malformed",
        "loop-unknown",
        "loop-wrong-type",
        "asr-raises",
        "llm-raises",
        "time-asr",
        "audio-missing",
        "audio-zero",
        "audio-disguised",
    }:
        return []
    return [{"name": "notes.create", "arguments": {"content": "Rehearsal note."}}]


class StubASR(BatchedASR):
    def __init__(self, case, *, release_audio=False):
        import torch

        self.case, self.row = case, None
        self.kind, self.device = "whisper", "cpu"
        self.release_audio = release_audio
        self.features = []
        self.generate_calls = 0
        self.processor = SimpleNamespace(
            feature_extractor=self.feature_extractor,
            batch_decode=lambda tokens, **_: ["Tạo ghi chú kiểm thử." for _ in tokens],
        )
        self.model = SimpleNamespace(dtype=torch.float32, generate=self.generate)
        self.begin_sample([])

    def feature_extractor(self, audios, sampling_rate, **_):
        # Keep the actual release decode and waveform-loading functions. Only the
        # acoustic feature/model work is replaced, so source fixes remain visible.
        self.features.extend(
            {"samples": len(audio), "dimensions": audio.ndim, "rate": sampling_rate}
            for audio in audios
        )

        class Inputs(dict):
            def to(self, *_):
                return self

        return Inputs(rehearsal_batch_size=len(audios))

    def generate(self, rehearsal_batch_size, **_):
        self.generate_calls += 1
        first = self.row["id"].endswith("0000")
        if first and self.case == "time-asr":
            time.sleep(40)
        if first and self.case == "asr-raises":
            raise RuntimeError("scripted ASR failure")
        return list(range(rehearsal_batch_size))


class ControlledTokenizer:
    """Deterministic size-sensitive tokenizer, never a model tokenizer claim."""

    chat_template = '<tool_call>{"name":"x","arguments":{}}</tool_call>'
    eos_token_id = 0

    def __init__(self):
        self.reply = ""
        self.observed = []

    def apply_chat_template(self, messages, *, tokenize=True, tools=None, **options):
        import torch

        text = json.dumps({"messages": messages, "tools": tools}, ensure_ascii=False)
        size = max(1, len(self.encode(text)))
        self.observed.append(
            {"messages": len(messages), "characters": len(text), "tokens": size}
        )
        if not tokenize:
            return text
        tokens = [1] * size
        return (
            torch.tensor([tokens]) if options.get("return_tensors") == "pt" else tokens
        )

    def encode(self, text, **_):
        return [text[i : i + 4] for i in range(0, len(text), 4)]

    def decode(self, tokens, **_):
        if isinstance(tokens, list) and all(isinstance(t, str) for t in tokens):
            return "".join(tokens)
        return self.reply


class LocalTokenizer:
    """Observe an existing tokenizer without replacing its rendering or decoding."""

    def __init__(self, path):
        from tokenizer_files import validate_local_tokenizer

        validate_local_tokenizer(path)
        from transformers import AutoTokenizer

        self.native = AutoTokenizer.from_pretrained(
            path, local_files_only=True, trust_remote_code=False
        )
        self.reply, self.observed = "", []

    def __getattr__(self, name):
        return getattr(self.native, name)

    def apply_chat_template(self, messages, **options):
        before = time.monotonic()
        rendered = self.native.apply_chat_template(messages, **options)
        self.observed.append(
            {
                "messages": len(messages),
                "tools": len(options.get("tools") or []),
                "tokens": (
                    rendered.shape[-1]
                    if hasattr(rendered, "shape")
                    else len(rendered)
                    if options.get("tokenize", True)
                    else None
                ),
                "seconds": time.monotonic() - before,
            }
        )
        return rendered


class ControlledBudgetBackend(MergedBackend):
    """Exercise the release's real context policy with cheap controlled tokens."""

    def __init__(self):
        import torch

        local = os.environ.get("C_REHEARSAL_TOKENIZER")
        self.tokenizer = LocalTokenizer(local) if local else ControlledTokenizer()
        self.context_limit, self.prefix_cache = 16384, None

        def generate(tokens, **_):
            reply = (
                self.tokenizer.encode(self.tokenizer.reply, add_special_tokens=False)
                + [self.tokenizer.eos_token_id]
                if local
                else [1, 0]
            )
            return torch.cat(
                [tokens, torch.tensor([reply], dtype=tokens.dtype)], dim=-1
            )

        self.model = SimpleNamespace(
            device="cpu",
            dtype=torch.float32,
            generation_config=SimpleNamespace(eos_token_id=self.tokenizer.eos_token_id),
            generate=generate,
        )
        self.start_sample()


class StubBackend:
    tokenizer = SimpleNamespace(
        chat_template='<tool_call>{"name":"x","arguments":{}}</tool_call>'
    )
    context_limit = 16384

    def __init__(self, case):
        self.case, self.row, self.index = case, None, 0
        self.last_prompt_tokens = 0
        self.budget_backend = (
            ControlledBudgetBackend()
            if case in {"context-overflow", "catalog-large"}
            or (
                os.environ.get("C_REHEARSAL_TOKENIZER")
                and case in {"history-none", "catalog-new"}
            )
            else None
        )

    def start_sample(self):
        self.index = 0
        if self.budget_backend is not None:
            self.budget_backend.start_sample()

    def complete(self, messages, max_tokens, deadline, tools=None):
        first = self.row["id"].endswith("0000")
        index, self.index = self.index, self.index + 1
        if self.budget_backend is not None and (
            first or os.environ.get("C_REHEARSAL_TOKENIZER")
        ):
            self.budget_backend.tokenizer.reply = (
                "".join(
                    wire(call["name"], call["arguments"])
                    for call in expected_calls(self.case, 0 if first else 1)
                )
                if index == 0
                else ""
            )
            return self.budget_backend.complete(messages, max_tokens, deadline, tools)
        if first and self.case == "llm-raises":
            raise RuntimeError("scripted LLM failure")
        if first and self.case == "time-llm" and index > 0:
            time.sleep(40)
        if not first and self.case == "flush-kill":
            time.sleep(40)
        if first and self.case == "loop-fifty":
            return (
                wire("notes.create", {"content": f"Rehearsal note {index}."})
                if index < 50
                else ""
            )
        if index:
            return ""
        if first and self.case == "loop-malformed":
            return '<tool_call>{"name":'
        if first and self.case == "loop-unknown":
            return wire("unregistered.missing", {})
        if first and self.case == "loop-wrong-type":
            return wire("notes.create", {"content": [7]})
        if first and self.case == "loop-empty":
            return ""
        calls = expected_calls(self.case, 0 if first else 1)
        return "".join(wire(c["name"], c["arguments"]) for c in calls)


class RehearsalSample(ReleaseSample):
    def __init__(self, settings):
        from observe import install as observe

        self.observations = observe(os.environ["C_REHEARSAL_DIRECTORY"])
        import torch
        from v21_offline_guard import install

        install()
        torch.set_num_threads(1)
        self.scripted_backend = StubBackend(os.environ["C_REHEARSAL_CASE"])
        parameters = inspect.signature(ReleaseSample.__init__).parameters
        if "asr" in parameters and "llm" in parameters:
            # Use B's real opt-in constructor; audio tests still need the normal
            # decode path because the path-to-text callback bypasses waveform I/O.
            super().__init__(
                settings,
                asr=lambda paths: ["Rehearsal transcript." for _ in paths],
                llm=self.scripted_backend.complete,
            )
            self.asr = StubASR(
                os.environ["C_REHEARSAL_CASE"],
                release_audio=getattr(self.asr, "release_audio", False),
            )
            self.constructor_mode = "release_callable_hook_with_real_audio_decode"
            return
        self.root, self.split = Path(settings["root"]), settings["split"]
        self.config, self.cpu = settings["config"], True
        self.catalog = tools_from_catalog(self.root, self.split)
        self.backend = self.scripted_backend
        self.asr = StubASR(os.environ["C_REHEARSAL_CASE"])
        self.llm_count = self.asr_count = 0
        self.constructor_mode = "legacy_constructor_wrapper_with_real_audio_decode"

    def __call__(self, row, publish):
        self.scripted_backend.start_sample()
        self.asr.row = self.scripted_backend.row = row
        self.asr.features, self.asr.generate_calls = [], 0
        if self.scripted_backend.budget_backend is not None:
            self.scripted_backend.budget_backend.tokenizer.observed = []
        result = super().__call__(row, publish)
        result["trace"]["c_observations"] = self.observations
        result["trace"]["c_constructor_mode"] = self.constructor_mode
        result["trace"]["c_audio_features"] = self.asr.features
        if self.scripted_backend.budget_backend is not None:
            budget = self.scripted_backend.budget_backend
            result["trace"]["c_context_tokenizations"] = budget.tokenizer.observed
            result["trace"]["c_context_truncations"] = getattr(
                budget, "context_truncations", []
            )
        result["trace"]["c_worker_peak_rss_bytes"] = resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        return result
