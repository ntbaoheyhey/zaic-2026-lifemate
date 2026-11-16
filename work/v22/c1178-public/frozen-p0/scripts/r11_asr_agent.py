"""Conditional R6 sampled-ASR agent screen, with the existing hard watchdog.

This module does not launch jobs. The fixed TRAIN16 feasibility gate must pass
before the handler is used with a pinned runtime and HardWatchdog(seconds=30).
"""

from __future__ import annotations

import copy
import json
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from r11_asr_alternatives import seed_for_audio
from submission_runtime import RecordedEnvironment

from lifemate import native_agent, pipeline
from lifemate.asr import audio_path, normalized_text


def visible_row(row):
    """Only inference fields cross the worker boundary; never gold transcripts."""
    history = []
    for turn in row.get("history", []):
        role = turn["role"]
        if role == "user":
            history.append({"role": role, "audio": turn["audio"]})
        elif role == "assistant":
            history.append(
                {
                    key: copy.deepcopy(turn[key])
                    for key in ("role", "text", "tool_calls", "tool_results")
                    if key in turn
                }
            )
        else:
            raise ValueError("Unexpected historical role")
    context = {
        key: copy.deepcopy(row["context"][key])
        for key in ("current_time", "timezone", "location", "user_profile")
        if key in row["context"]
    }
    context["installed_apps"] = {
        app: {"tools": list(value.get("tools", []))}
        for app, value in row["context"]["installed_apps"].items()
    }
    return {
        "id": row["id"],
        "audio": row["audio"],
        "context": context,
        "history": history,
    }


@contextmanager
def alternative_evidence(enabled, seed_setter, *, clock=time.monotonic):
    """Add evidence to agent messages, keeping primary text/retrieval intact."""
    evidence = {"enabled": enabled, "alternatives": []}
    if not enabled:
        yield evidence
        return
    original_transcribe = pipeline.transcribe_row
    original_messages = native_agent.build_messages

    def transcribe(row, root, split, backend, deadline=None):
        if deadline is None:
            raise ValueError("Alternative ASR requires a sample deadline")
        mapping, segments = original_transcribe(
            row, root, split, backend, deadline=deadline
        )
        if clock() >= deadline:
            raise TimeoutError("No sample budget for alternative ASR")
        relative = row["audio"]
        seed = seed_for_audio(relative)
        seed_setter(seed)
        started = clock()
        result = backend.model.generate(
            str(audio_path(root, split, relative)),
            language="Vietnamese",
            max_tokens=256,
            temperature=0.7,
            top_p=1.0,
            top_k=0,
            verbose=False,
        )
        elapsed = clock() - started
        if clock() >= deadline:
            raise TimeoutError("Alternative ASR exhausted the sample budget")
        if not isinstance(result.text, str):
            raise TypeError("Alternative ASR text must be a string")
        text = result.text.strip()
        distinct = bool(text) and normalized_text(text) != normalized_text(
            mapping[relative]
        )
        evidence.update(
            audio=relative,
            raw_alternative=text,
            alternatives=[text] if distinct else [],
            status="distinct" if distinct else "duplicate" if text else "empty",
            seconds=elapsed,
            seed=seed,
        )
        return mapping, segments

    def messages(item, **kwargs):
        result = original_messages(item, **kwargs)
        if evidence["alternatives"]:
            result[-1]["content"] += (
                "\nBẢN NHẬN DẠNG KHÁC CỦA CÙNG CÂU NÓI (có thể sai):\n"
                + json.dumps(evidence["alternatives"][0], ensure_ascii=False)
                + "\nĐối chiếu với ngữ cảnh; đây không phải yêu cầu bổ sung."
            )
        return result

    with (
        patch.object(pipeline, "transcribe_row", transcribe),
        patch.object(native_agent, "build_messages", messages),
    ):
        yield evidence


class GuardedASRSample:
    """Persistent MLX model pair; one real environment per arm and source."""

    def __init__(self, settings):
        import mlx.core as mx
        from p11_mmr_quota import MMRQuotaBank

        from lifemate.asr import MLXASR
        from lifemate.backends import load_backend
        from lifemate.data import load_runtime, tools_from_catalog

        self.root = Path(settings["root"])
        if settings.get("split") != "train":
            raise ValueError("R6 is a TRAIN-only conditional experiment")
        self.config = dict(settings["config"])
        if self.config.get("timeout") != 30:
            raise ValueError("R6 requires the fixed30s sample budget")
        self.runtime = load_runtime(self.root, "train")
        self.catalog = tools_from_catalog(self.root, "train")
        self.initial_hashes = dict(settings["initial_state_hashes"])
        self.backend = load_backend("mlx", settings["model"], 16384)
        self.asr = MLXASR(settings["asr_model"])
        self.seed_setter = mx.random.seed
        self.config["fewshot_bank"] = MMRQuotaBank(settings["fewshot_bank"])
        self.pin = self.config["fewshot_bank"].pin

    def __call__(self, row, publish):
        arm = row["_arm"]
        if arm not in {"control", "alternative"}:
            raise ValueError("Unregistered R6 arm")
        row = visible_row(row)
        env = self.runtime.ToolEnv("train", row["id"], root=self.root)
        if env.get_state_hash() != self.initial_hashes.get(row["id"]):
            raise ValueError("Initial state changed")
        recorded = RecordedEnvironment(env, publish)
        with alternative_evidence(arm == "alternative", self.seed_setter) as extra:
            prediction, trace, _ = pipeline.run_sample(
                row,
                "train",
                self.root,
                self.catalog,
                recorded,
                self.backend,
                asr=self.asr,
                **self.config,
            )
        trace["r6_asr_alternative"] = copy.deepcopy(extra)
        trace["retrieval_pin"] = self.pin
        trace["r6_arm"] = arm
        return {"prediction": prediction, "trace": trace}
