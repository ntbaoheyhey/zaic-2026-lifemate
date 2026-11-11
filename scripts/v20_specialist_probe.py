"""Measure an unmodified specialist on the fixed H50 panel with native tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json


def no_thinking_template(template, expected_sha256):
    """Repair only the pinned specialist's ignored no-thinking argument."""
    marker = "{{- '<|im_start|>assistant\\n' }}"
    if (
        hashlib.sha256(template.encode()).hexdigest() != expected_sha256
        or template.count(marker) != 1
        or "enable_thinking" in template
    ):
        raise ValueError("No-thinking repair requires the exact diagnosed template")
    return template.replace(
        marker,
        marker
        + "\n    {%- if enable_thinking is defined and enable_thinking is false %}"
        + "\n        {{- '<think>\\n\\n</think>\\n\\n' }}\n    {%- endif %}",
    )


def panel_rows(bundle):
    config = json.loads((bundle / "config.json").read_text())
    ids = config["panels"]["h50"]
    rows = read_jsonl(bundle / "data/train/train.jsonl")
    indexed = {row["id"]: row for row in rows}
    if (
        len(ids) != 50
        or len(set(ids)) != 50
        or len(rows) != 50
        or set(indexed) != set(ids)
    ):
        raise ValueError("Require exactly the complete frozen H50 panel")
    allowed = {"id", "context", "history", "audio_text"}
    if any(set(row) - allowed for row in rows):
        raise ValueError("Only visible gold-text evaluation inputs are allowed")
    if set(config["initial_state_hashes"]) != set(ids):
        raise ValueError("Initial-state pins differ from the panel")
    return [indexed[sid] for sid in ids], config


class SpecialistSample(CudaSubmissionSample):
    def __init__(self, settings):
        super().__init__(settings)
        # Some exported training checkpoints disable cache in config.json.
        # Match the cache-enabled inference used by the fitted G0 sample.
        self.backend.model.config.use_cache = True
        self.backend.model.generation_config.use_cache = True
        if settings.get("suppress_reasoning"):
            self.backend.tokenizer.chat_template = no_thinking_template(
                self.backend.tokenizer.chat_template, settings["template_sha256"]
            )
        self.diagnostics = Path(settings["diagnostics"])
        self.diagnostics.mkdir(parents=True, exist_ok=True)
        original_generate = self.backend.model.generate

        def generate(tokens, **kwargs):
            from transformers import StoppingCriteria, StoppingCriteriaList

            prompt_length = tokens.shape[-1]
            started = time.monotonic()
            path = self.sample_diagnostics / f"{self.generation_index:03d}.json"
            self.generation_index += 1
            record = {"prompt_tokens": prompt_length, "generated_tokens": 0}
            atomic_json(path, record)

            class Observe(StoppingCriteria):
                def __call__(self, input_ids, scores, **unused):
                    count = input_ids.shape[-1] - prompt_length
                    if count in (1, 8, 32, 64, 128, 256):
                        if count == 1:
                            record["first_token_seconds"] = time.monotonic() - started
                        record.update(
                            generated_tokens=count,
                            elapsed_seconds=time.monotonic() - started,
                            first_tokens=input_ids[0, prompt_length:][:32].tolist(),
                        )
                        atomic_json(path, record)
                    return False

            kwargs["stopping_criteria"] = StoppingCriteriaList(
                [*kwargs.get("stopping_criteria", []), Observe()]
            )
            return original_generate(tokens, **kwargs)

        self.backend.model.generate = generate

    def __call__(self, row, publish):
        self.sample_diagnostics = self.diagnostics / hashlib.sha256(
            row["id"].encode()
        ).hexdigest()[:16]
        self.sample_diagnostics.mkdir(parents=True, exist_ok=False)
        self.generation_index = 0
        return super().__call__(row, publish)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, choices=(0, 1), required=True)
    parser.add_argument("--suppress-reasoning", action="store_true")
    parser.add_argument("--template-sha256")
    args = parser.parse_args()
    rows, manifest = panel_rows(args.bundle)
    controller = manifest["controller"]
    if not (
        controller["timeout"] == 30
        and controller["max_tokens"] == 256
        and controller["context_limit"] == 16384
        and controller["controller"] == "native"
        and controller["fewshot_token_budget"] == 0
    ):
        raise ValueError("Specialist probe must preserve its registered runtime")
    rows = rows[args.shard :: 2]
    settings = {
        "root": str(args.bundle / "data"),
        "split": "train",
        "model": str(args.base),
        "config": controller,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "suppress_reasoning": args.suppress_reasoning,
        "template_sha256": args.template_sha256,
        "diagnostics": str(args.output / "diagnostics"),
    }
    args.output.mkdir(parents=True, exist_ok=False)
    watchdog = HardWatchdog(SpecialistSample, settings, startup=600)
    with RunStore(
        args.output / "h50.jsonl",
        {
            "panel": "h50",
            "mode": "gold",
            "stack": "FP16 specialist",
            "status": "running",
        },
        [row["id"] for row in rows],
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, args.output / "h50-attempts")
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


if __name__ == "__main__":
    main()
