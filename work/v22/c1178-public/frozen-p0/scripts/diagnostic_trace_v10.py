"""Reconstruct three complete prompts from recorded dev-A generations, no model."""

import argparse
import copy
import json
from pathlib import Path

from diagnose_v10 import selected

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBackend, FewShotBank
from lifemate.native_agent import parse_native_plan, run_agent
from lifemate.run_io import atomic_json


class RecordedBackend:
    def __init__(self, tokenizer, trace):
        self.tokenizer = tokenizer
        self.context_limit = 16384
        self.events = {}
        for event in trace["trace"]:
            if "model_output" in event:
                self.events.setdefault(event["step"], event)
        self.events = iter(self.events.values())
        self.prompts = []

    def complete(self, messages, tools, **kwargs):
        event = next(self.events)
        options = {
            "tools": tools,
            "add_generation_prompt": True,
            "enable_thinking": False,
        }
        tokens = self.tokenizer.apply_chat_template(
            messages, tokenize=True, return_dict=False, **options
        )
        if len(tokens) != event["prompt_tokens"]:
            raise ValueError(
                f"Prompt changed: {len(tokens)} != {event['prompt_tokens']}"
            )
        self.last_prompt_tokens = len(tokens)
        self.last_finish_reason = event["finish_reason"]
        self.last_generated_tokens = event["generated_tokens"]
        self.prompts.append(
            {
                "messages": copy.deepcopy(messages),
                "tools": tools,
                "rendered_prompt": self.tokenizer.apply_chat_template(
                    messages, tokenize=False, **options
                ),
                "prompt_tokens": len(tokens),
                "recorded_event": event,
            }
        )
        return event["model_output"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve existing traces")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        "models/qwen3.5-4b-4bit", local_files_only=True
    )
    path = Path("outputs/v9-p-best-mac-audio152-01.jsonl")
    preds = {r["id"]: r for r in read_jsonl(path)}
    traces = {r["id"]: r for r in read_jsonl(path.with_suffix(".traces.jsonl"))}
    labels = read_jsonl("outputs/v10-d/best-audio-diagnosis.labels.jsonl")
    rows = {r["id"]: r for r in selected(args.root, "dev-A")}
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    bank = FewShotBank("outputs/e5-fewshot-bank-v4-02")
    chosen = []
    for category in ("correct", "wrong_argument", "false_empty"):
        label = next(
            r for r in labels if r["category"] == category and not r["timed_out"]
        )
        ident = label["id"]
        row, trace = rows[ident], traces[ident]
        transcripts = {s["audio"]: s["text"] for s in trace["asr_segments"]}
        item = make_input(row, "train", transcripts)
        backend = RecordedBackend(tokenizer, trace)
        wrapped = FewShotBackend(
            backend, bank, item, source_id=ident, token_budget=2048
        )
        env = runtime.ToolEnv("train", ident, root=args.root)
        prediction, reconstructed = run_agent(
            item,
            catalog,
            env,
            wrapped,
            timeout=600,
            max_tokens=256,
            block_repeated_calls=True,
            min_generation_seconds=3,
        )
        if prediction != {k: v for k, v in preds[ident].items() if k != "id"}:
            raise ValueError(
                f"Replay changed {ident}: {reconstructed['stop_reason']}; {reconstructed['trace'][-1:]}"
            )
        for prompt in backend.prompts:
            text = prompt["recorded_event"]["model_output"]
            prompt["parsed_calls"] = parse_native_plan(text, catalog)[0]
        chosen.append(
            {
                "id": ident,
                "category": category,
                "score": label["score"],
                "gold_transcript": row["audio_text"],
                "asr_segments": trace["asr_segments"],
                "gold_calls": row["label"]["tool_calls"],
                "prompts": backend.prompts,
                "original_trace": trace,
                "output": preds[ident],
                "prompt_token_counts_verified": True,
                "actual_calls_and_state_verified": True,
                "note": "Exact prompt reconstruction from recorded generations; original timing retained separately, no new inference.",
            }
        )
    atomic_json(args.output, {"source": str(path), "samples": chosen})
    print(json.dumps([{k: r[k] for k in ("id", "category", "score")} for r in chosen]))


if __name__ == "__main__":
    main()
