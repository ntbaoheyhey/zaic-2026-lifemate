"""Sample-local batched Qwen or Whisper speech recognition for the offline release."""

import gc
import time
from pathlib import Path

from lifemate.asr import audio_path, audio_references


class BatchedASR:
    supports_beam_search = False
    supports_auto_language = False
    release_audio = False

    def __init__(self, model_path, kind, *, cpu=False, release_audio=False):
        import torch
        from transformers import (
            AutoModelForMultimodalLM,
            AutoProcessor,
            WhisperForConditionalGeneration,
            WhisperProcessor,
        )

        if kind not in {"qwen", "whisper"}:
            raise ValueError("Unsupported release ASR")
        self.kind, self.device = kind, "cpu" if cpu else "cuda"
        self.release_audio = release_audio
        dtype = torch.float32 if cpu else torch.float16
        processor_cls = AutoProcessor if kind == "qwen" else WhisperProcessor
        model_cls = (
            AutoModelForMultimodalLM
            if kind == "qwen"
            else WhisperForConditionalGeneration
        )
        self.processor = processor_cls.from_pretrained(
            model_path, local_files_only=True
        )
        self.model = (
            model_cls.from_pretrained(
                model_path,
                dtype=dtype,
                attn_implementation="sdpa",
                local_files_only=True,
                trust_remote_code=False,
            )
            .to(self.device)
            .eval()
        )
        if kind == "qwen":
            self.processor.tokenizer.padding_side = "left"
        else:
            self.model.generation_config.forced_decoder_ids = None
        self.begin_sample([])

    @property
    def tokenizer(self):
        return self.processor.tokenizer

    def begin_sample(self, paths):
        self.paths = list(dict.fromkeys(str(Path(p).resolve()) for p in paths))
        self.transcripts = None

    def transcribe(self, path, deadline=None, context=""):
        key = str(Path(path).resolve())
        if key not in self.paths:
            raise ValueError("ASR requested audio outside this sample")
        if self.transcripts is None:
            texts = self.decode(self.paths, deadline, context)
            if len(texts) != len(self.paths) or any(
                not isinstance(t, str) or (not self.release_audio and not t.strip())
                for t in texts
            ):
                raise ValueError(
                    "ASR batch must produce one nonempty transcript per clip"
                )
            self.transcripts = dict(zip(self.paths, texts, strict=True))
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR sample budget exhausted")
        return self.transcripts[key]

    def decode(self, paths, deadline, context):
        """Keep normal batch decoding; recover only CUDA allocation failures.

        Once transcripts exist the LLM no longer needs the acoustic model on
        its GPU. Moving the unchanged FP16 weights to CPU releases that space
        for the LLM's prefill and KV cache, without changing either decoder.
        """
        if self.device != "cuda":
            return self._decode_batch(paths, deadline, context)

        import torch

        try:
            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError("ASR sample budget exhausted")
            # Previous LLM turns leave differently sized cached allocations.
            # Release them before loading ASR weights for the next sample.
            gc.collect()
            torch.cuda.empty_cache()
            self.model.to(self.device)
            return self._decode_with_oom_retry(paths, deadline, context)
        finally:
            self.model.to("cpu")
            torch.cuda.empty_cache()

    def _decode_with_oom_retry(self, paths, deadline, context):
        import torch

        try:
            return self._decode_batch(paths, deadline, context)
        except torch.cuda.OutOfMemoryError:
            if len(paths) <= 1:
                raise
        # Retry outside the exception handler: its traceback otherwise keeps
        # the failed generation's tensors alive. Never change a successful batch.
        gc.collect()
        torch.cuda.empty_cache()
        middle = len(paths) // 2
        return self._decode_with_oom_retry(
            paths[:middle], deadline, context
        ) + self._decode_with_oom_retry(paths[middle:], deadline, context)

    def _decode_batch(self, paths, deadline, context):
        import torch
        from transformers import (
            LogitsProcessorList,
            StoppingCriteria,
            StoppingCriteriaList,
        )
        from v22_asr_train import read_audio

        from lifemate.numerics import FiniteLogits

        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR sample budget exhausted")
        if self.release_audio:
            from v24_release_audio import read_release_audio

            loaded = [read_release_audio(p) for p in paths]
            indices = [i for i, audio in enumerate(loaded) if audio is not None]
            audios = [loaded[i] for i in indices]
            if not audios:
                return [""] * len(paths)
        else:
            audios = [read_audio(p) for p in paths]
            indices = list(range(len(paths)))
        if self.kind == "qwen":
            messages = [
                {"role": "system", "content": context},
                {"role": "user", "content": [{"type": "audio", "audio": ""}]},
            ]
            prompt = (
                self.processor.apply_chat_template(
                    messages, add_generation_prompt=True, tokenize=False
                )
                + "language Vietnamese<asr_text>"
            )
            inputs = self.processor(
                text=[prompt] * len(audios),
                audio=audios,
                padding=True,
                audio_kwargs={"sampling_rate": 16000},
                return_tensors="pt",
            ).to(self.device, self.model.dtype)
            options = {}
        else:
            if context:
                raise ValueError("Whisper release does not use ASR context prompts")
            inputs = self.processor.feature_extractor(
                audios,
                sampling_rate=16000,
                return_tensors="pt",
                return_attention_mask=True,
            ).to(self.device, self.model.dtype)
            options = {
                "language": "vi",
                "task": "transcribe",
                "return_timestamps": False,
            }

        class Deadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return deadline is not None and time.monotonic() >= deadline

        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                **options,
                do_sample=False,
                num_beams=1,
                max_new_tokens=256,
                use_cache=True,
                stopping_criteria=StoppingCriteriaList([Deadline()]),
                logits_processor=LogitsProcessorList([FiniteLogits()]),
            )
        if self.device == "cuda":
            torch.cuda.synchronize()
        if self.kind == "qwen":
            texts = [
                self.processor.decode(
                    tokens[inputs["input_ids"].shape[1] :],
                    return_format="transcription_only",
                ).strip()
                for tokens in output
            ]
        else:
            texts = [
                text.strip()
                for text in self.processor.batch_decode(
                    output, skip_special_tokens=True
                )
            ]
        if len(texts) != len(indices):
            raise ValueError("ASR batch output length differs from valid audio")
        result = [""] * len(paths)
        for index, text in zip(indices, texts, strict=True):
            result[index] = text
        return result


def sample_audio_paths(row, root, split, *, allow_missing=False):
    return [
        audio_path(root, split, reference, require_file=not allow_missing)
        for reference in audio_references(row)
    ]
