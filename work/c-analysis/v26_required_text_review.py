"""Independent C review of the exact required-text fallback source."""
import ast
import base64
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
MAIN = Path("/Users/bao/Documents/ChatGPT/zaic")
H = MAIN / "outputs/handoff/v22"
SNAP = BASE / "work/c-analysis/v26D-33feae61"
ROOT = Path("/Users/bao/Downloads/train+public_test")
OUT = H / "C/analysis-public"
sys.path[:0] = [str(SNAP / "src"), str(SNAP / "scripts"), str(BASE / "scripts")]
from v26_controller_replay import parity, replay
from v26_g1_audit import corpus_index, fivegrams


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


request = json.loads((H / "D2C.json").read_text())["rule_review"]
assert request["commit"] == "33feae611e8a8a04bd5261b3e944b77dc88ac4f0"
assert sha(MAIN / request["diff"]) == request["diff_sha256"]
assert sha(MAIN / request["validation"]) == request["validation_sha256"]
prefix = "v26D-33feae61"
for name in ["off-p0", "off-p1", "replay", "literal-scan", "components"]:
    assert not (OUT / f"{prefix}-{name}.json").exists()
job = MAIN / "outputs/kaggle/v25a-f4-0163eab2c0-both-01"
plan_path = job / "launch/plan.local.json"
plan = json.loads(plan_path.read_text())
source_parent = BASE / "work/c-analysis/v26D-33feae61-f4-baseline"
source = source_parent / "source"
source.mkdir(parents=True, exist_ok=True)
verified = 0
for name, encoded in plan["files"].items():
    if not name.startswith(("src/", "scripts/")):
        continue
    payload = base64.b64decode(encoded, validate=True)
    assert hashlib.sha256(payload).hexdigest() == plan["pins"][name]
    assert plan["paired_shard"]["pins"][name] == plan["pins"][name]
    assert ".." not in Path(name).parts and not Path(name).is_absolute()
    target = source / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert target.read_bytes() == payload
    else:
        target.write_bytes(payload)
    verified += 1
payload = base64.b64decode(plan["files"]["spec.json"], validate=True)
assert hashlib.sha256(payload).hexdigest() == plan["pins"]["spec.json"]
(source_parent / "spec.json").write_bytes(payload)
tokenizer = MAIN / "outputs/handoff/v20/qwen3-tokenizer"
template = json.loads((tokenizer / "tokenizer_config.json").read_text())["chat_template"]
assert hashlib.sha256(template.encode()).hexdigest() == "64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326"
parities = []
for shard in [0, 1]:
    output = OUT / f"{prefix}-off-p{shard}.json"
    report = parity(SNAP, source, ROOT, job / f"collected/p{shard}", output, tokenizer)
    assert report["samples"] == report["retained_prediction_matches"] == 317
    assert report["byte_identical_predictions_conversations_traces"]
    d_parity = json.loads((MAIN / f"work/v26d/refinements/required-text-token-implemented/all-off-parity-p{shard}.json").read_text())
    assert {k: v for k, v in report.items() if k != "chat_template_sha256"} == {
        k: v for k, v in d_parity.items() if k != "chat_template_sha256"
    }
    parities.append(report)
print(json.dumps({"component": "all-off-parity", "samples": 634, "identical": 634}), flush=True)
replayed = replay(ROOT, [job / "collected/p0", job / "collected/p1"], OUT / f"{prefix}-replay.json")
declared = json.loads((MAIN / "work/v26d/refinements/required-text-token-implemented/replay.json").read_text())
assert replayed == declared
details = json.loads((OUT / f"{prefix}-replay-details.json").read_text())
token_attempts = [a for row in details for a in row["attempts"] if a["stage"] == "required_text_token" and a["executed"]]
assert len(token_attempts) == 11
assert sum(bool(a.get("nonempty")) for a in token_attempts) == 2
print(json.dumps({"component": "read-recovery-replay", "samples": replayed["samples"], "matches_D": True}), flush=True)
corpus, corpus_receipt = corpus_index(
    [MAIN / "outputs/kaggle", MAIN / "outputs/handoff/v22", MAIN / "work/v26d/public"],
    ROOT / "public_test/public_test_environment",
)
scans = []
new_constants = []
for name in ["src/lifemate/grounding_controller.py", "tests/test_grounding_controller.py"]:
    content = (SNAP / name).read_text()
    previous = subprocess.check_output(["git", "show", request["base_commit"] + ":" + name], cwd=BASE, text=True)
    old_counts = Counter(n.value for n in ast.walk(ast.parse(previous)) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    hits, count = [], 0
    for node in ast.walk(ast.parse(content)):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        count += 1
        matches = fivegrams(node.value) & corpus
        if matches:
            hits.append({"line": node.lineno, "fivegram_matches": len(matches)})
        if old_counts[node.value]:
            old_counts[node.value] -= 1
        else:
            new_constants.append({"file": name, "line": node.lineno, "sha256": hashlib.sha256(node.value.encode()).hexdigest(), "fivegram_matches": len(matches)})
    scans.append({"file": name, "sha256": sha(SNAP / name), "constants": count, "matches": hits})
scan_report = {"commit": request["commit"], "corpus": corpus_receipt, "files": scans, "added_constants": new_constants, "scope": "Public wording stays in memory; output contains only hashes, source lines and counts."}
save_new(OUT / f"{prefix}-literal-scan.json", scan_report)
assert not any(s["matches"] for s in scans), "Literal overlap requires independent provenance review."
assert not any(s["fivegram_matches"] for s in new_constants)
component = {
    "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
    "request_time": request["time"],
    "commit": request["commit"],
    "status": "PASS",
    "source_files_from_pinned_baseline_verified": verified,
    "source_plan_sha256": sha(plan_path),
    "all_off_samples": 634,
    "all_off_identical_predictions_prompts_traces": 634,
    "all_off_retained_predictions_match": 634,
    "template_binding": {
        "C_template_sha256": hashlib.sha256(template.encode()).hexdigest(),
        "D_report_template_sha256": "40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541",
        "comparison": "Every other report field, including exact prediction/conversation/trace pair hashes, matches D.",
        "scope": "The recorded backend only uses the template to select JSON protocol; it never renders tokens. C uses its retained Qwen3 tokenizer metadata. D's differing template bytes were not located; no exact template, GPU-generation or rendered-token parity claim."
    },
    "replay_exact_match_D": True,
    "replay": replayed,
    "single_token_executed_reads": len(token_attempts),
    "single_token_nonempty_reads": sum(bool(a.get("nonempty")) for a in token_attempts),
    "scan": scan_report,
    "no_model_loaded": True,
    "no_gpu_or_network": True,
    "scope": "Rule and CPU replay checks only; no A152, timing, public-score, delivery, freeze or Docker approval."
}
save_new(OUT / f"{prefix}-components.json", component)
print(json.dumps({"component": "complete", "status": "PASS", "corpus": corpus_receipt, "added_literals": len(new_constants), "literal_matches": 0}), flush=True)
