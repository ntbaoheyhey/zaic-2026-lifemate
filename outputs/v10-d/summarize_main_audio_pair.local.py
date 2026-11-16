"""Same-platform main audio/gold comparison after all 152 samples complete."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from diagnose_runs import paired_bootstrap
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
assert not args.output.exists(), "Never overwrite a prior result"
load = lambda p: json.loads(Path(p).read_text())
rows = lambda p: [json.loads(line) for line in Path(p).read_text().splitlines()]
base = Path("outputs/v10-d")
gold = load(base / "main-gold-diagnosis.json")
audio = load(base / "main-mac-audio-diagnosis-01.json")
gr = load(base / "main-gold152-01.run.json")
ar = load(base / "main-audio152-01.run.json")
assert ar["status"] == gr["status"] == "complete"
assert ar["source_sha256"] == gr["source_sha256"]
assert ar["models"]["llm"] == gr["models"]["llm"]
differences = {k: [gr["config"].get(k), ar["config"].get(k)]
               for k in gr["config"].keys() | ar["config"].keys()
               if gr["config"].get(k) != ar["config"].get(k)}
assert set(differences) == {"asr_model", "output"}, differences
assert audio["metrics"]["samples"] == gold["metrics"]["samples"] == 152
def stats(report):
    m = report["metrics"]
    return dict(score=m["score_with_recorded_timeouts"], semantic_proxy_score=m["score"],
                state_matches=sum(d["state_match"] for d in m["details"]),
                timeouts=m["timeouts"], execution_errors=m["execution_errors"],
                false_empty=report["groups"].get("false_empty", {}).get("samples", 0),
                zero_call=sum(d["predicted_calls"] == 0 for d in m["details"]),
                true_empty_correct=sum(d["gold_calls"] == 0 and d["predicted_calls"] == 0 for d in m["details"]),
                schema_rejections=sum(d["schema_rejections"] for d in m["details"]),
                invalid_hashes=sum(not d["hash_valid"] for d in m["details"]))
def transcripts(path):
    return {(t["id"], segment["audio"]): segment["text"] for t in rows(path) for segment in t["asr_segments"]}
control_asr = transcripts("outputs/v9-p-best-mac-audio152-01.traces.jsonl")
new_asr = transcripts(base / "main-audio152-01.traces.jsonl")
assert control_asr.keys() == new_asr.keys()
summary = dict(audio=stats(audio), gold=stats(gold),
               pair_audio_to_gold=paired_bootstrap(audio["metrics"], gold["metrics"], repeats=10000),
               same19coreSHA=True, same_llm_manifest=True, config_differences=differences,
               asr_segments=len(new_asr), changed_vs_best_asr=sum(control_asr[k] != new_asr[k] for k in control_asr),
               files=[audio["predictions"], gold["predictions"]],
               caveat="Mac MLX4bit, diagnostic60s. Gold removes live-ASR time and changes request/history transcripts. Disjoint chunks reset cache/load; not a pure transcription-only causal effect, A30/T4 result, or latency benchmark.")
atomic_json(args.output, summary)
print(json.dumps(summary, ensure_ascii=False))
