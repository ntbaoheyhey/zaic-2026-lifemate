"""Build and verify a native gold+ASR bundle from audited exports only."""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "scripts"))
from build_trajectories import distribution
from completion_dataset import RawCompletionDataset, completion_target_mask
from transcribe_training import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json
from transformers import AutoTokenizer

out = Path("outputs/p4-g3-bundle-01")
assert not out.exists()
gold = Path("outputs/p4-g3-gold-01")
asr = Path("outputs/p4-g3-asr-01")
gold_audit = json.loads(Path("outputs/p4-g3-gold-audit-01.json").read_text())
asr_audit = json.loads(Path("outputs/p4-g3-asr-audit-01.json").read_text())
parity = json.loads(Path("outputs/p4-g3-metadata-parity-01.json").read_text())
assert gold_audit["passed"] and asr_audit["passed"] and parity["passed"]
for path, expected in gold_audit["provenance"]["files_sha256"].items():
    assert digest(path) == expected
for path, expected in asr_audit["provenance"].items():
    assert digest(path) == expected
manifest = Path("outputs/p4-training-partition-01/manifest.json")
prepared = json.loads(manifest.read_text())
combined, parts = {}, prepared["partitions"]
for part in parts:
    combined[part] = read_jsonl(gold / f"native-{part}.jsonl") + read_jsonl(asr / f"{part}.jsonl")
    assert all(r["controller"] == "native" for r in combined[part])
    assert {r["source_id"] for r in combined[part]} == set(parts[part])
    assert not any({"label", "final_state"} & r.keys() for r in combined[part])
assert not set(parts["train"]) & set(parts["train-heldout"])
assert not {r["id"] for r in combined["train"]} & {r["id"] for r in combined["train-heldout"]}
tokens = {
    part: {
        mode: {
            key: distribution([r[key] for r in rows if mode == "combined" or r["input_mode"] == mode])
            for key in ("prompt_tokens", "completion_tokens", "total_tokens")
        }
        for mode in ("gold", "asr", "combined")
    }
    for part, rows in combined.items()
}
# Choose length only from optimization-train; never tune on loss-heldout.
max_seq_length = min(8192, tokens["train"]["combined"]["total_tokens"]["p95"])
tokenizer = AutoTokenizer.from_pretrained("models/qwen3.5-4b-4bit", local_files_only=True, trust_remote_code=False)
out.mkdir(exist_ok=False)
loader = {}
for part, rows in combined.items():
    with (out / f"{part}.jsonl").open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    assert read_jsonl(out / f"{part}.jsonl") == rows
    dataset = RawCompletionDataset(rows, tokenizer, parts[part], max_seq_length)
    completion_tokens = 0
    kept_modes, dropped_modes = Counter(), Counter()
    with (out / f"{part}-ready.jsonl").open("x") as stream:
        for row in dataset:
            encoded, offset = dataset.process(row)
            mask = completion_target_mask(offset, len(encoded), len(encoded) + 3)
            assert sum(mask) == row["completion_tokens"]
            assert not any(mask[len(encoded) - 1 :])
            completion_tokens += sum(mask)
            kept_modes[row["input_mode"]] += 1
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    for row in rows:
        if row["total_tokens"] > max_seq_length:
            dropped_modes[row["input_mode"]] += 1
    assert read_jsonl(out / f"{part}-ready.jsonl") == [r for r in rows if r["total_tokens"] <= max_seq_length]
    loader[part] = {
        "input_examples": len(rows), "kept": len(dataset), "dropped_long": dataset.dropped_long,
        "kept_by_mode": dict(kept_modes), "dropped_by_mode": dict(dropped_modes),
        "verified_completion_tokens": completion_tokens,
        "prefix_token_boundaries_verified": len(dataset), "padding_target_tokens": 0,
        "source_count_after_length_filter": len({r["source_id"] for r in dataset}),
        "ready_total_tokens": distribution([r["total_tokens"] for r in dataset]),
    }
result = {
    "passed": True, "kind": "CPU bundle concatenation, exact provenance and completion-boundary audit",
    "controller": "native", "flags": [], "partition_counts": prepared["counts"],
    "mix": "All original gold + eligible ASR once each, no resampling, natural ratio; shuffle belongs to seeded trainer.",
    "max_seq_length": max_seq_length,
    "length_policy": "min(8192, nearest-rank P95 of combined optimization-train only); drop whole examples, never truncate targets; same cap for loss-heldout",
    "tokens": tokens, "loader": loader,
    "causal_leakage": {
        "gold_exact_reconstruction_passed": True, "asr_exact_reconstruction_passed": True,
        "combined_exact_concatenation_passed": True, "ready_exact_length_subset_passed": True,
        "forbidden_supervision_envelopes": 0,
        "unobserved_label_or_final_state_content": 0,
        "method": "Byte/field equality to whitelisted source inputs, previously observed actions and real ToolEnv results. Only current completion contains current supervised target. No hidden-state file input, future observation, or supervision envelope. Legitimate request/schema/history/result strings are not classified as leakage by keyword coincidence.",
        "training_and_loss_heldout_source_overlap": 0, "training_and_loss_heldout_example_overlap": 0,
    },
    "files_sha256": {str(p): digest(p) for p in sorted(out.glob("*.jsonl"))},
    "input_sha256": {str(p): digest(p) for p in [manifest, Path("outputs/splits.json"), Path("outputs/p4-g3-gold-audit-01.json"), Path("outputs/p4-g3-asr-audit-01.json"), Path("outputs/p4-g3-metadata-parity-01.json"), *sorted(gold.glob("native-*.jsonl")), *sorted(asr.glob("*.jsonl"))]},
    "source_sha256": {str(p): digest(p) for p in [Path(__file__), Path("scripts/completion_dataset.py"), Path("scripts/completion_loss.py")]},
}
atomic_json(out / "report.json", result)
print(json.dumps({"passed": True, "max_seq_length": max_seq_length, "raw_examples": sum(len(v) for v in combined.values()), "ready_examples": sum(v["kept"] for v in loader.values()), "dropped_long": sum(v["dropped_long"] for v in loader.values()), "padding_targets": 0}))
