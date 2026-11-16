import argparse
import hashlib
import json
from pathlib import Path

from transformers import AutoTokenizer

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
if Path(args.output).exists():
    raise ValueError("Fresh output required")
tokenizer = AutoTokenizer.from_pretrained("models/v10-d-main-4bit", local_files_only=True)
runtime = load_runtime(Path("data"), "train")
catalog = tools_from_catalog("data", "train")
bank = FewShotBank("outputs/e5-fewshot-bank-v4-02")
rows = {r["id"]: r for r in read_jsonl("data/train/train.jsonl")}
expected = {r["id"]: r for r in read_jsonl("outputs/v10-d/main-gold152-01.jsonl")}
traces = read_jsonl("outputs/v10-d/main-gold152-01.traces.jsonl")


class Backend:
    context_limit = 16384

    def __init__(self, events):
        self.tokenizer = tokenizer
        self.events = list({e["step"]: e for e in events if "model_output" in e}.values())
        self.prompts = []

    def complete(self, messages, tools, **kwargs):
        event = self.events[len(self.prompts)]
        prompt = tokenizer.apply_chat_template(
            messages, tools=tools, tokenize=False, add_generation_prompt=True,
            enable_thinking=False,
        )
        self.prompts.append(hashlib.sha256(prompt.encode()).hexdigest())
        for field in ("finish_reason", "generated_tokens", "prefill_seconds", "generate_seconds"):
            setattr(self, "last_" + field, event.get(field))
        return event["model_output"]


result = []
for original in traces:
    sid = original["id"]
    backend = Backend(original["trace"])
    env = runtime.ToolEnv("train", sid, root=Path("data"))
    prediction, trace, _ = run_sample(
        rows[sid], "train", Path("data"), catalog, env, backend,
        timeout=60, max_steps=10, max_tokens=256, controller="native",
        block_repeated_calls=True, min_generation_seconds=3,
        fewshot_bank=bank, fewshot_token_budget=2048,
    )
    reference = {k: v for k, v in expected[sid].items() if k != "id"}
    result.append({
        "id": sid, "prediction": prediction,
        "matches_recorded": prediction == reference,
        "prompts": backend.prompts,
        "fewshot": trace.get("fewshot"),
        "stop_reason": trace["stop_reason"],
        "error": trace.get("execution_error"),
    })
atomic_json(args.output, {
    "samples": len(result),
    "matches_recorded": sum(r["matches_recorded"] for r in result),
    "records": result,
    "scope": "Recorded model output replay only; exact prompt hashes and actual ToolEnv results, no new inference",
})
print(json.dumps({"samples": len(result), "matches_recorded": sum(r["matches_recorded"] for r in result)}))
