"""Fixed, default-off waveform transforms for a bounded ASR_DEV experiment."""

from __future__ import annotations

import json
import math
import re
import subprocess
import time

import numpy as np
from scipy import ndimage, signal

RATE = 16000
VARIANTS = (
    "none",
    "loudnorm",
    "trim",
    "stretch09",
    "highpass80",
    "loudnorm_trim",
    "denoise",
)


def energy_profile(audio):
    """Energy activity is a diagnostic proxy, not a learned speech/VAD label."""
    audio = np.asarray(audio, dtype=np.float64)
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError("Nonempty finite mono waveform required")
    frame, hop = 320, 160
    starts = np.arange(0, len(audio), hop)
    padded = np.pad(audio, (0, frame))
    squares = np.r_[0.0, np.cumsum(padded * padded)]
    energy = (squares[starts + frame] - squares[starts]) / frame
    db = 10 * np.log10(np.maximum(energy, 1e-12))
    threshold = max(-65.0, float(np.percentile(db, 95)) - 35.0)
    active = db > threshold
    indices = np.flatnonzero(active)
    first = int(starts[indices[0]]) if len(indices) else len(audio)
    last = (
        min(len(audio), int(starts[indices[-1]]) + frame)
        if len(indices)
        else len(audio)
    )
    voiced = min(len(audio), int(active.sum()) * hop) / RATE
    return {
        "duration_seconds": len(audio) / RATE,
        "rms_dbfs": float(20 * np.log10(max(1e-6, np.sqrt(np.mean(audio * audio))))),
        "peak_dbfs": float(20 * np.log10(max(1e-6, np.max(np.abs(audio))))),
        "clipped_share": float(np.mean(np.abs(audio) >= 32767 / 32768)),
        "leading_silence_seconds": first / RATE,
        "trailing_silence_seconds": (len(audio) - last) / RATE if len(indices) else 0.0,
        "voiced_seconds": voiced,
        "activity_threshold_dbfs": threshold,
        "edge_start_active": bool(active[0]),
        "edge_end_active": bool(active[-1]),
        "all_silent": not len(indices),
    }


def ffmpeg_filter(audio, expression, *, timeout=10, report=False):
    command = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "info" if report else "error",
        "-threads",
        "1",
        "-f",
        "f32le",
        "-ar",
        str(RATE),
        "-ac",
        "1",
        "-i",
        "pipe:0",
        "-af",
        expression,
        "-ar",
        str(RATE),
        "-ac",
        "1",
        "-f",
        "f32le",
        "pipe:1",
    ]
    result = subprocess.run(
        command,
        input=np.asarray(audio, dtype="<f4").tobytes(),
        capture_output=True,
        check=True,
        timeout=timeout,
    )
    output = np.frombuffer(result.stdout, dtype="<f4").copy()
    metadata = {}
    if report:
        blocks = re.findall(r"\{[^{}]*\}", result.stderr.decode(errors="replace"))
        if not blocks:
            raise ValueError("Missing loudness measurement")
        metadata = json.loads(blocks[-1])
    return output, metadata


def preprocess(audio, *, variant="none", deadline=None):
    if variant not in VARIANTS:
        raise ValueError("Unknown preprocessing variant")
    if variant == "none":
        return audio, {}
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError("Nonempty finite mono waveform required")

    def remaining():
        value = 10.0 if deadline is None else min(10.0, deadline - time.monotonic())
        if value <= 0:
            raise TimeoutError("Preprocessing is inside the sample watchdog")
        return value

    metadata = {}
    output = audio
    if variant in {"loudnorm", "loudnorm_trim"}:
        _, measured = ffmpeg_filter(
            audio,
            "loudnorm=I=-20:TP=-1:LRA=11:print_format=json",
            timeout=remaining(),
            report=True,
        )
        keys = ["input_i", "input_tp", "input_lra", "input_thresh", "target_offset"]
        if all(math.isfinite(float(measured[k])) for k in keys):
            expression = (
                "loudnorm=I=-20:TP=-1:LRA=11:linear=true:print_format=json"
                f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
                f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
                f":offset={measured['target_offset']}"
            )
            output, metadata = ffmpeg_filter(
                audio, expression, timeout=remaining(), report=True
            )
        else:
            metadata = {"loudnorm_skipped_nonfinite_measurement": True}
    if variant in {"trim", "loudnorm_trim"}:
        profile = energy_profile(output)
        if not profile["all_silent"]:
            start = max(0, round((profile["leading_silence_seconds"] - 0.150) * RATE))
            end = min(
                len(output),
                round(
                    (
                        profile["duration_seconds"]
                        - profile["trailing_silence_seconds"]
                        + 0.150
                    )
                    * RATE
                ),
            )
            output = output[start:end].copy()
            metadata |= {"trim_start_samples": start, "trim_end_samples": end}
    if variant == "stretch09":
        output, metadata = ffmpeg_filter(audio, "atempo=0.9", timeout=remaining())
    if variant == "highpass80":
        output = signal.sosfilt(
            signal.butter(2, 80, btype="highpass", fs=RATE, output="sos"), audio
        ).astype(np.float32)
    if variant == "denoise":
        # One fixed mild spectral gate. No tuning on public or per-clip gold.
        _, _, spec = signal.stft(
            audio, fs=RATE, nperseg=512, noverlap=384, boundary="zeros"
        )
        magnitude = np.abs(spec)
        noise = np.quantile(magnitude, 0.10, axis=1, keepdims=True)
        gain = np.clip(1 - noise / np.maximum(magnitude, 1e-10), 0.5, 1.0)
        gain = ndimage.uniform_filter(gain, size=(3, 5), mode="nearest")
        _, output = signal.istft(
            spec * gain, fs=RATE, nperseg=512, noverlap=384, boundary=True
        )
        output = output[: len(audio)].astype(np.float32)
    if len(output) == 0 or not np.isfinite(output).all():
        raise ValueError("Invalid preprocessed waveform")
    remaining()
    return output, metadata
