"""Release-only PCM normalization; unusable clips become empty transcripts."""

import math
import wave


def read_release_audio(path):
    """Preserve exact 16k mono PCM16 arrays; normalize other valid PCM WAVs."""
    import numpy as np

    try:
        with wave.open(str(path), "rb") as wav:
            rate, channels, width, frames = (
                wav.getframerate(),
                wav.getnchannels(),
                wav.getsampwidth(),
                wav.getnframes(),
            )
            if rate <= 0 or channels <= 0 or width not in (1, 2, 3, 4) or frames <= 0:
                return None
            raw = wav.readframes(frames)
        if len(raw) != frames * channels * width:
            return None
        if width == 1:
            audio = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128
        elif width == 3:
            packed = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            values = packed[:, 0] | (packed[:, 1] << 8) | (packed[:, 2] << 16)
            values = (values ^ 0x800000) - 0x800000
            audio = values.astype(np.float32) / 8388608
        else:
            audio = np.frombuffer(raw, dtype=f"<i{width}").astype(np.float32)
            audio = audio / (32768 if width == 2 else 2147483648)
        if channels != 1:
            audio = audio.reshape(-1, channels).mean(axis=1, dtype=np.float32)
        if rate != 16000:
            count = max(1, math.ceil(len(audio) * 16000 / rate))
            audio = np.interp(
                np.arange(count) * (rate / 16000), np.arange(len(audio)), audio
            ).astype(np.float32)
        return audio.astype(np.float32, copy=False)
    except (OSError, EOFError, ValueError, wave.Error):
        return None
