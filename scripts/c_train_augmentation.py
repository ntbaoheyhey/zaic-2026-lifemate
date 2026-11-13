"""Lane C train-only waveform proposal; B owns integration and training."""

from __future__ import annotations

import numpy as np
from c_audio_preproc import RATE, energy_profile, ffmpeg_filter
from scipy import signal

WHISPER_SPEC_AUGMENT = {
    "apply_spec_augment": True,
    "mask_time_prob": 0.05,
    "mask_time_length": 10,
    "mask_feature_prob": 0.025,
    "mask_feature_length": 8,
}


def rms(audio):
    return float(np.sqrt(np.mean(np.asarray(audio, dtype=np.float64) ** 2)))


def voiced_rms(audio):
    threshold = energy_profile(audio)["activity_threshold_dbfs"]
    hop, frame = 160, 320
    padded = np.pad(np.asarray(audio, dtype=np.float64), (0, frame))
    starts = np.arange(0, len(audio), hop)
    sums = np.r_[0.0, np.cumsum(padded * padded)]
    energy = (sums[starts + frame] - sums[starts]) / frame
    active = np.repeat(10 * np.log10(np.maximum(energy, 1e-12)) > threshold, hop)[
        : len(audio)
    ]
    return rms(audio[active]) if active.any() else rms(audio)


def synthetic_noise(size, rng, *, pink=False):
    noise = rng.normal(size=size)
    if pink:
        spectrum = np.fft.rfft(noise)
        scale = np.sqrt(np.maximum(np.arange(len(spectrum)), 1))
        spectrum /= scale
        spectrum[0] = 0
        noise = np.fft.irfft(spectrum, n=size)
    noise -= noise.mean()
    return noise / max(1e-12, rms(noise))


def augment_audio(audio, rng, *, enabled=False):
    """Return waveform and receipt. Caller must use this only for training.

    Pass a dedicated numpy.random.Generator whose state B saves with the training
    checkpoint. No global RNG, external recordings, label text, sample ID or
    filesystem mutation is used. The waveform raw fraction is independent of
    model-side training-only SpecAugment.
    """
    if not enabled:
        return audio, {"enabled": False, "raw": True}
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError("Finite nonempty16kHz mono float waveform required")
    if rng.random() < 0.25:
        return audio, {"enabled": True, "raw": True}
    output = audio.copy()
    receipt = {"enabled": True, "raw": False, "speed": 1.0}
    if rng.random() < 0.5:
        rate = float(rng.uniform(0.85, 1.15))
        output, _ = ffmpeg_filter(output, f"atempo={rate:.9f}")
        receipt["speed"] = rate
    if rng.random() < 0.2:
        rt60, wet = float(rng.uniform(0.10, 0.30)), float(rng.uniform(0.05, 0.15))
        t = np.arange(round(0.35 * RATE)) / RATE
        impulse = rng.normal(size=len(t)) * np.exp(-np.log(1000) * t / rt60)
        impulse[0] = 1.0
        convolved = signal.fftconvolve(output, impulse, mode="full")[: len(output)]
        convolved *= rms(output) / max(1e-12, rms(convolved))
        output = ((1 - wet) * output + wet * convolved).astype(np.float32)
        receipt["reverb"] = {
            "rt60_seconds": rt60,
            "wet_fraction": wet,
            "tail_seconds": 0.35,
        }
    if rng.random() < 0.25:
        snr, pink = float(rng.uniform(20, 35)), bool(rng.random() < 0.5)
        amplitude = voiced_rms(output) / (10 ** (snr / 20))
        output = (
            output + amplitude * synthetic_noise(len(output), rng, pink=pink)
        ).astype(np.float32)
        receipt["noise"] = {"snr_db": snr, "pink": pink, "noise_rms": amplitude}
    gain = float(rng.uniform(-20, 6))
    output *= 10 ** (gain / 20)
    peak = float(np.max(np.abs(output)))
    safety = min(1.0, 0.99 / max(peak, 1e-12))
    output *= safety
    receipt |= {
        "requested_gain_db": gain,
        "peak_attenuation_db": float(20 * np.log10(safety)),
        "effective_gain_db": gain + float(20 * np.log10(safety)),
        "input_seconds": len(audio) / RATE,
        "output_seconds": len(output) / RATE,
    }
    if not len(output) or not np.isfinite(output).all():
        raise ValueError("Invalid augmented waveform")
    return output, receipt
