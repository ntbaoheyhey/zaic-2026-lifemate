"""Local speech recognition and train-only transcript diagnostics."""

from __future__ import annotations

import json
import re
import time
import unicodedata
import wave
from pathlib import Path

from .numerics import cuda_dtype


def audio_references(row):
    refs = [t["audio"] for t in row.get("history", []) if t.get("role") == "user"]
    return list(dict.fromkeys([*refs, row["audio"]]))


def audio_path(root, split, relative, *, require_file=True):
    directory = (Path(root) / split / "audio").resolve()
    path = (Path(root) / split / relative).resolve()
    if not path.is_relative_to(directory) or path.suffix.lower() != ".wav":
        raise ValueError(
            "Audio input must be a WAV inside the split's audio directory."
        )
    if require_file and not path.is_file():
        raise FileNotFoundError(path)
    return path


class MLXASR:
    def __init__(self, model_path, language="Vietnamese", max_tokens=256):
        from mlx_audio.stt.utils import load_model

        self.model = load_model(Path(model_path), strict=True)
        self.language = language
        self.max_tokens = max_tokens

    @property
    def tokenizer(self):
        return self.model._tokenizer

    def transcribe(self, path, deadline=None, context=""):
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        extra = {"system_prompt": context} if context else {}
        result = self.model.generate(
            str(path),
            language=self.language,
            max_tokens=self.max_tokens,
            temperature=0.0,
            verbose=False,
            **extra,
        )
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        text = result.text.strip()
        if not text:
            raise ValueError(
                "ASR produced an empty transcript; no gold fallback allowed."
            )
        return text


def visible_asr_context(row, catalog, prior_transcripts, budget_chars=2048):
    """Only installed tool metadata and already recognized earlier user turns.

    Explicit field selection prevents labels, gold text, tool results and hidden
    app metadata from becoming ASR hints. Budgets are fixed before evaluation.
    """

    if type(budget_chars) is not int or budget_chars < 8:
        raise ValueError("ASR context budget must be at least eight characters")

    def enums(schema):
        values = list(schema.get("enum", []))
        for child in schema.get("properties", {}).values():
            values.extend(enums(child))
        if isinstance(schema.get("items"), dict):
            values.extend(enums(schema["items"]))
        return values

    apps = row.get("context", {}).get("installed_apps", {})
    tools = []
    for app in apps.values():
        for name in app.get("tools", []):
            if name not in catalog:
                raise ValueError("Unknown visible tool in ASR context")
            spec = catalog[name]
            tools.append(
                {
                    "name": name,
                    "description": spec.get("description", ""),
                    "enum": enums(spec.get("parameters", {})),
                }
            )
    metadata = json.dumps({"apps": list(apps), "tools": tools}, ensure_ascii=False)
    history = "\n".join(prior_transcripts)
    metadata_budget = budget_chars * 5 // 8
    history_budget = budget_chars - metadata_budget
    return (
        "Context:\n"
        + metadata[:metadata_budget]
        + "\nPrevious speech:\n"
        + history[-history_budget:]
    )


class TransformersASR:
    """Native Qwen3-ASR HF checkpoint; CUDA path awaits target-hardware testing."""

    supports_beam_search = True
    supports_auto_language = True

    def __init__(
        self, model_path, language="Vietnamese", max_tokens=256, precision="auto"
    ):
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        if not torch.cuda.is_available():
            raise RuntimeError("Transformers ASR needs CUDA; use MLX on Apple Silicon.")
        torch.manual_seed(2026)
        self.processor = AutoProcessor.from_pretrained(
            model_path, local_files_only=True, trust_remote_code=False
        )
        dtype = cuda_dtype(torch, precision=precision)
        self.model = AutoModelForMultimodalLM.from_pretrained(
            model_path,
            device_map="auto",
            dtype=dtype,
            local_files_only=True,
            trust_remote_code=False,
        ).eval()
        self.language, self.max_tokens = language, max_tokens

    @property
    def tokenizer(self):
        return self.processor.tokenizer

    def transcribe(
        self, path, deadline=None, context="", *, num_beams=1, automatic_language=False
    ):
        import numpy as np
        import torch
        from transformers import (
            LogitsProcessorList,
            StoppingCriteria,
            StoppingCriteriaList,
        )

        from .numerics import FiniteLogits

        if type(num_beams) is not int or num_beams not in (1, 2):
            raise ValueError("ASR supports greedy or fixed two-beam decoding only")
        if type(automatic_language) is not bool:
            raise ValueError("Automatic ASR language flag must be boolean")
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        with wave.open(str(path), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
                16000,
                1,
                2,
            ):
                raise ValueError("CUDA ASR expects 16kHz mono PCM16 WAV.")
            audio = (
                np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(
                    np.float32
                )
                / 32768
            )
        # Match the original Qwen-ASR frontend. The convenience transcription
        # helper changed its prompt semantics between Transformers 5.13 releases.
        messages = [
            {"role": "system", "content": context},
            {"role": "user", "content": [{"type": "audio", "audio": ""}]},
        ]
        prompt = self.processor.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=False
        )
        if self.language and not automatic_language:
            prompt += f"language {self.language}<asr_text>"
        inputs = self.processor(
            text=[prompt],
            audio=[audio],
            return_tensors="pt",
            padding=True,
            audio_kwargs={"sampling_rate": 16000},
        ).to(self.model.device, self.model.dtype)

        class Deadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return deadline is not None and time.monotonic() >= deadline

        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=self.max_tokens,
                do_sample=False,
                **({"num_beams": 2} if num_beams == 2 else {}),
                stopping_criteria=StoppingCriteriaList([Deadline()]),
                logits_processor=LogitsProcessorList([FiniteLogits()]),
            )
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        text = self.processor.decode(
            output[0, inputs["input_ids"].shape[-1] :],
            return_format="transcription_only",
        ).strip()
        if not text:
            raise ValueError("Empty ASR transcript; no gold fallback allowed.")
        return text


def load_asr(backend, model_path, language="Vietnamese"):
    if backend not in {"mlx", "transformers"}:
        raise ValueError("Unsupported ASR backend")
    return (MLXASR if backend == "mlx" else TransformersASR)(model_path, language)


def transcribe_row(
    row,
    root,
    split,
    backend,
    deadline=None,
    *,
    context="",
    current_beam_search=False,
    current_auto_language=False,
):
    if type(current_beam_search) is not bool:
        raise ValueError("Current-request beam flag must be boolean")
    if type(current_auto_language) is not bool:
        raise ValueError("Current-request automatic language flag must be boolean")
    if (
        current_auto_language
        and getattr(backend, "supports_auto_language", False) is not True
    ):
        raise ValueError(
            "Automatic language identification requires supported live ASR"
        )
    if (
        current_beam_search
        and getattr(backend, "supports_beam_search", False) is not True
    ):
        raise ValueError("Current-request beam search requires a supported ASR backend")
    # Per-sample only: a prior sample's cache must not hide ASR latency.
    result, segments = {}, []
    for relative in audio_references(row):
        started = time.monotonic()
        result[relative] = backend.transcribe(
            audio_path(
                root,
                split,
                relative,
                require_file=not getattr(backend, "release_audio", False),
            ),
            deadline=deadline,
            **({"context": context} if context else {}),
            **(
                {"automatic_language": True}
                if current_auto_language and relative == row["audio"]
                else {}
            ),
            **(
                {"num_beams": 2}
                if current_beam_search and relative == row["audio"]
                else {}
            ),
        )
        segments.append(
            {
                "audio": relative,
                "text": result[relative],
                **(
                    {"automatic_language": relative == row["audio"]}
                    if current_auto_language
                    else {}
                ),
                "elapsed_seconds": round(time.monotonic() - started, 4),
                **(
                    {"num_beams": 2 if relative == row["audio"] else 1}
                    if current_beam_search
                    else {}
                ),
            }
        )
    return result, segments


def normalized_text(text):
    # Syllable/word surface metric: digits and written-out numbers remain different.
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text).lower()))


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(
                min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (x != y))
            )
        previous = current
    return previous[-1]


def evaluate_asr_train(rows, transcripts):
    references = {}
    for row in rows:
        for turn in [*row.get("history", []), row]:
            if "audio" in turn and "audio_text" in turn:
                references[turn["audio"]] = turn["audio_text"]
    details, words, chars, word_errors, char_errors = [], 0, 0, 0, 0
    for path, gold in references.items():
        if not isinstance(transcripts.get(path), str):
            raise TypeError(f"Missing or non-string prediction: {path}")
        ref, hyp = normalized_text(gold), normalized_text(transcripts[path])
        we, ce = edit_distance(ref.split(), hyp.split()), edit_distance(ref, hyp)
        words += len(ref.split())
        chars += len(ref)
        word_errors += we
        char_errors += ce
        details.append(
            {
                "audio": path,
                "reference": gold,
                "prediction": transcripts[path],
                "word_errors": we,
                "reference_words": len(ref.split()),
                "char_errors": ce,
            }
        )
    return {
        "kind": "train transcript surface metrics; not semantic slot accuracy",
        "normalization": "NFC, lowercase, word characters; punctuation removed; no number verbalization",
        "audio_files": len(references),
        "wer": word_errors / words if words else 0,
        "cer": char_errors / chars if chars else 0,
        "details": details,
    }
