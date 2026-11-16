"""Aggregate-only metadata overlap and G1 prompt parity verification."""

import hashlib
import importlib
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "scripts"))
from audit_training import overlap_audit
from transcribe_training import digest

from lifemate import native_agent
from lifemate.data import make_input, read_jsonl
from lifemate.run_io import atomic_json

out = Path("outputs/p4-g3-metadata-parity-01.json")
assert not out.exists()
root = Path("/Users/bao/Downloads/train+public_test")
original = json.loads(Path("outputs/splits.json").read_text())
prepared = json.loads(Path("outputs/p4-training-partition-01/manifest.json").read_text())
dev_ab = json.loads(Path("outputs/dev-ab.json").read_text())
selected = [sid for ids in prepared["partitions"].values() for sid in ids]
selected_set = set(selected)
metadata, rows = [], {}
with (root / "train/train.jsonl").open() as stream:
    for line in stream:
        row = json.loads(line)
        metadata.append({k: row[k] for k in ("id", "audio_text")})
        if row["id"] in selected_set:
            rows[row["id"]] = row
transcripts = json.loads(Path("outputs/p4-train-asr-01/transcripts.json").read_text())
eligible = [sid for name in ("train", "heldout") for sid in json.loads(Path(f"outputs/p4-g3-slots-{name}-01/eligible.json").read_text())["ids"]]
asr_metadata = [{"id": r["id"], "audio_text": transcripts[rows[r["id"]]["audio"]] if r["id"] in selected_set else r["audio_text"]} for r in metadata]
gold_overlap = overlap_audit(metadata, selected, original, dev_ab)
asr_overlap = overlap_audit(asr_metadata, eligible, original, dev_ab)
assert gold_overlap["passed"] and asr_overlap["passed"]

# Load the hash-pinned G1 source as an isolated Python package. No model loads.
snapshot = Path("outputs/g1-source-01/lifemate")
g1_run = json.loads(Path("outputs/g1-c1-dev-b-gold-01.run.json").read_text())
checked = 0
for name, expected in g1_run["source_sha256"].items():
    path = snapshot / Path(name).name
    assert path.is_file() and digest(path) == expected
    checked += 1
spec = importlib.util.spec_from_file_location("g1_lifemate", snapshot / "__init__.py", submodule_search_locations=[str(snapshot)])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
g1_native = importlib.import_module("g1_lifemate.native_agent")
assert native_agent.SYSTEM == g1_native.SYSTEM
messages_checked = 0
for sid in selected:
    for mapping in (None, transcripts):
        item = make_input(rows[sid], "train", mapping)
        assert native_agent.build_messages(item) == g1_native.build_messages(item)
        messages_checked += 1
replays = read_jsonl(Path("outputs/p4-gold-trajectories-01/replay.jsonl"))
assert len(replays) == len(selected)
assert all(t["item"] == make_input(rows[t["id"]], "train") for t in replays)
result = {
    "passed": True,
    "gold_overlap": gold_overlap,
    "eligible_asr_overlap": asr_overlap,
    "heldout_access": "Only id/current-request audio_text metadata for exact and word-trigram dedup; no held-out labels, results, replay or inference used.",
    "g1_rendering": {
        "passed": True, "controller": "native", "flags": [], "g1_decided": True, "g1_passed": False,
        "risk": "C1 frozen downstream fallback; G1 latency failed; CLI remains baseline.",
        "snapshot_source_files_verified": checked,
        "gold_and_asr_message_arrays_equal_to_g1": messages_checked,
        "system_sha256": hashlib.sha256(native_agent.SYSTEM.encode()).hexdigest(),
        "tokenizer": "Pinned local Qwen3.5 tokenizer; no weight loading or model generation",
    },
    "provenance": {str(p): digest(p) for p in [Path(__file__), Path("outputs/splits.json"), Path("outputs/dev-ab.json"), Path("outputs/p4-training-partition-01/manifest.json"), Path("outputs/g1-c1-dev-b-gold-01.run.json"), Path("outputs/p4-train-asr-01/transcripts.json"), root / "train/train.jsonl"]},
}
atomic_json(out, result)
print(json.dumps({"gold_overlap": gold_overlap["matches"], "eligible_asr_overlap": asr_overlap["matches"], "g1_prompt_parity": messages_checked, "g1_source_hashes": checked}))
