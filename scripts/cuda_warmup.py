"""Warm CUDA kernels on synthetic input before a real sample reaches the worker."""

import tempfile
import time
import wave
from pathlib import Path

import submission_entrypoint
from cuda_audio import CudaAudioSample


def synthetic_warmup(backend, asr):
    started = time.monotonic()
    for count in (64, 1024, 4096):
        backend.complete(
            [{"role": "user", "content": "0 " * count}],
            max_tokens=2,
            deadline=time.monotonic() + 240,
        )
    with tempfile.TemporaryDirectory(prefix="lifemate-synthetic-audio-") as folder:
        path = Path(folder) / "silence.wav"
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(16000)
            handle.writeframes(b"\0\0" * 16000)
        warmup = getattr(type(asr), "warmup", None)
        if warmup is None:
            asr.transcribe(path, deadline=time.monotonic() + 120)
        else:
            warmup(asr, path, deadline=time.monotonic() + 120)
    backend.start_sample()
    return time.monotonic() - started


class WarmedCudaAudioSample(CudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.warmup_seconds = synthetic_warmup(self.backend, self.asr)

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"]["synthetic_warmup_seconds"] = self.warmup_seconds
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = WarmedCudaAudioSample
    submission_entrypoint.main()
