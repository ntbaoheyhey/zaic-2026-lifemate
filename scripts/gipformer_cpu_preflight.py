"""CPU2 wiring check: supplied ToolEnv and E5, explicitly synthetic ASR/LLM."""

import argparse
import json
from pathlib import Path

from cuda_audio import CudaAudioSample
from cuda_latency import verify_bundle
from submission_entrypoint import runtime_config
from submission_runtime import HardWatchdog

from lifemate.asr import audio_references
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json


class StubTokenizer:
    chat_template = '<tool_call>\n{"name": "example", "arguments": {}}\n</tool_call>'

    def apply_chat_template(self, messages, **kwargs):
        return [0] * (len(json.dumps(messages, ensure_ascii=False)) // 4)


class StubBackend:
    tokenizer = StubTokenizer()
    context_limit = 16384
    last_finish_reason = "stop"

    def __init__(self):
        self.turn = 0

    def complete(self, messages, tools=None, **kwargs):
        self.turn += 1
        if self.turn == 1:
            eligible = [
                t["function"]
                for t in tools or []
                if not t["function"].get("parameters", {}).get("required")
            ]
            if eligible:
                return (
                    "<tool_call>"
                    + json.dumps({"name": eligible[0]["name"], "arguments": {}})
                    + "</tool_call>"
                )
        return "Đã kiểm tra."


class StubASR:
    def __init__(self):
        self.seen = []

    def transcribe(self, path, deadline=None):
        if not Path(path).is_file():
            raise ValueError("Missing actual audio path")
        self.seen.append(str(path))
        return "Kiểm tra thông tin."


class CpuSample(CudaAudioSample):
    def __init__(self, settings):
        self.root, self.split = Path(settings["root"]), "train"
        self.config = dict(settings["config"])
        self.config["fewshot_bank"] = FewShotBank(**settings["fewshot"])
        self.runtime = load_runtime(self.root, self.split)
        self.catalog = tools_from_catalog(self.root, self.split)
        self.initial_state_hashes = settings["initial_state_hashes"]
        self.backend, self.asr = StubBackend(), StubASR()
        self.tensor_count = self.asr_count = 0
        self.reset_memory_peak = lambda: None

    def __call__(self, row, publish):
        self.asr.seen.clear()
        self.backend.turn = 0
        result = super().__call__(row, publish)
        if len(self.asr.seen) != len(audio_references(row)):
            raise ValueError("History or current audio bypassed live ASR interface")
        result["trace"]["cpu_stub_audio_calls"] = len(self.asr.seen)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "bundle", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    bundle, _ = verify_bundle(args.bundle, audio=True)
    meta = json.loads((args.package / "package.json").read_text())
    rows = read_jsonl(args.bundle / "data/train/train.jsonl")
    indices = [
        0,
        next(i for i, row in enumerate(rows) if len(audio_references(row)) > 1),
    ]
    settings = {
        "root": str(args.bundle / "data"),
        "config": runtime_config(meta["config"]),
        "fewshot": {
            "directory": str(args.package / meta["fewshot"]["directory"]),
            "original_manifest": str(
                args.package / meta["fewshot"]["original_manifest"]
            ),
        },
        "initial_state_hashes": bundle["initial_state_hashes"],
    }
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    worker = HardWatchdog(CpuSample, settings)
    try:
        for index in indices:
            result = worker.run(rows[index], args.output / str(index))
            trace, prediction = result["trace"], result["prediction"]
            if (
                trace.get("execution_error")
                or trace.get("error")
                or trace.get("timed_out")
                or not prediction["state_hash"]
            ):
                raise ValueError("CPU2 failed its ToolEnv/live-audio wiring gate")
            results.append(
                {
                    "id": rows[index]["id"],
                    "audio_calls": trace["cpu_stub_audio_calls"],
                    "actual_calls": len(prediction["tool_calls"]),
                    "passed": True,
                }
            )
    finally:
        worker.close()
    atomic_json(
        args.output / "summary.json",
        {
            "samples": results,
            "model_loaded": False,
            "synthetic_asr_and_llm": True,
            "quality_measurement": False,
        },
    )
    print(json.dumps(results))


if __name__ == "__main__":
    main()
