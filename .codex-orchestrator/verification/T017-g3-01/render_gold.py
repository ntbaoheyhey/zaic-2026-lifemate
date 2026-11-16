"""T017 CPU re-render from immutable, previously audited train replay."""

import json
import shutil
import sys
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "scripts"))
from build_trajectories import distribution, step_examples
from transcribe_training import digest

from lifemate import native_agent
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json
from transformers import AutoTokenizer

root = Path("/Users/bao/Downloads/train+public_test")
out = Path("outputs/p4-g3-gold-01")
replay = Path("outputs/p4-gold-trajectories-01/replay.jsonl")
audit = json.loads(Path("research/lifemate/p4-gold-export-audit-01.json").read_text())
manifest = Path("outputs/p4-training-partition-01/manifest.json")
prepared = json.loads(manifest.read_text())
state = json.loads(Path("outputs/autopilot-state.json").read_text())
g1 = json.loads(Path("outputs/g1-c1-dev-b-gold-01.run.json").read_text())
assert state["best"]["g1_decided"]
assert state["best"]["controller"] == g1["config"]["controller"] == "native"
assert state["best"]["flags"] == []
assert all(not g1["config"][k] for k in ("ask_continues", "recheck_empty_done", "compact_tool_spec", "normalize_arguments", "ask_policy_fix"))
assert audit["passed"] and audit["provenance"]["files_sha256"][str(replay)] == digest(replay)
assert audit["provenance"]["files_sha256"][str(manifest)] == digest(manifest)
trajectories = read_jsonl(replay)
parts = {sid: part for part, ids in prepared["partitions"].items() for sid in ids}
assert [t["id"] for t in trajectories] == [sid for ids in prepared["partitions"].values() for sid in ids]
model = Path(state["best"]["model"])
tokenizer = AutoTokenizer.from_pretrained(str(model), local_files_only=True, trust_remote_code=False)
catalog = tools_from_catalog(root, "train")
out.mkdir(exist_ok=False)
shutil.copyfile(replay, out / "replay.jsonl")
lengths = {f"{c}-{p}": [] for c in ("baseline", "native") for p in prepared["partitions"]}
with ExitStack() as stack:
    handles = {key: stack.enter_context((out / f"{key}.jsonl").open("x")) for key in lengths}
    for trajectory in trajectories:
        for controller in ("baseline", "native"):
            key = f"{controller}-{parts[trajectory['id']]}"
            for example in step_examples(trajectory, catalog, controller, tokenizer):
                handles[key].write(json.dumps(example, ensure_ascii=False) + "\n")
                lengths[key].append(example["total_tokens"])
report = {
    "kind": "CPU re-render from audited original-train replay; no inference or new replay",
    "selected_controller": "native", "flags": [],
    "baseline_files": "Compatibility material for existing gold causal auditor; excluded from final bundle",
    "system_sha256": __import__("hashlib").sha256(native_agent.SYSTEM.encode()).hexdigest(),
    "counts": {"sources": len(trajectories), "reused_actual_calls": sum(len(t["steps"]) for t in trajectories)},
    "tokens": {k: distribution(v) for k, v in lengths.items()},
    "files_sha256": {str(p): digest(p) for p in sorted(out.glob("*.jsonl"))},
    "source_sha256": {str(p): digest(p) for p in [Path(__file__), Path("scripts/build_trajectories.py"), Path("src/lifemate/native_agent.py"), manifest, replay]},
}
atomic_json(out / "report.json", report)
print(json.dumps({"sources": len(trajectories), "native_examples": sum(len(v) for k,v in lengths.items() if k.startswith("native")), "flags_enabled": 0}))
