"""Audit existing pinned G1 rows in memory; create no training data or model."""
import argparse
import copy
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
SNAP = BASE / "work/c-analysis/v26A-d32958db"
sys.path[:0] = [str(SNAP / "scripts"), str(SNAP / "src")]
from v26_g1_data import checked_variant, empty_action, load_contract, serialize, with_date_table
from v26_g1_provenance import transform_gold
from v26_g1_seeds import checked_replay, content_hash, contextual_noise_views, list_choice_candidates, noise_candidates, user_turns
from v20_prepare_g0 import whole_messages
from v22_data import noisy_view
from v2010_prepare import unmask
from lifemate.data import load_runtime, tools_from_catalog

H = BASE / "outputs/handoff/v22"
MAIN = Path("/Users/bao/Documents/ChatGPT/zaic")
KIT = Path("/Users/bao/Downloads/train+public_test")

def load(path):
    return json.loads(Path(path).read_text())

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def rows(path):
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]

def require(value, reason):
    if not value:
        raise ValueError(reason)

def write_new(path, data):
    with path.open("x") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope", choices=["train", "program"], required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    request = load(H / "A2C.json")["g1_data_ready"]
    require(sha(BASE / request["report"]) == request["report_sha256"], "Arm report changed")
    for name, digest in request["code_sha256"].items():
        require(sha(SNAP / name) == digest, "Pinned A audit source changed")
    data = H / "A/g1/data-v1"
    seeds = H / "A/g1/seeds-v4"
    replay = H / "A/g1/replay-v1"
    data_report, seed_report, replay_report = map(load, [data / "data-report.json", seeds / "seed-report.json", replay / "replay-report.json"])
    require(sha(data / "data-report.json") == request["pools_report_sha256"], "Pool report changed")
    require(sha(seeds / "seed-report.json") == data_report["seed_report_sha256"], "Seed report changed")
    for folder, report in [(seeds, seed_report), (replay, replay_report)]:
        for name, digest in report["files_sha256"].items():
            require(sha(folder / name) == digest, "Seed or replay bytes changed")
    controller, formats = load_contract(MAIN, H / "A/g1/D-formats-v1.json")
    require(formats == data_report["formats"], "D format contract mismatch")
    pools = {}
    for name, pin in data_report["pools"].items():
        require(sha(data / name / "messages.jsonl") == pin["messages_sha256"], "Pool messages changed")
        require(sha(data / name / "training.jsonl") == pin["training_sha256"], "Pool tokens changed")
        pools[name] = rows(data / name / "messages.jsonl")
    selected, arm_counts = {}, {}
    for arm, pin in request["counts_and_pins"].items():
        folder = BASE / request["path"] / arm
        require(sha(folder / "messages.jsonl") == pin["messages_sha256"], "Arm messages changed")
        require(sha(folder / "training.jsonl") == pin["training_sha256"], "Arm tokens changed")
        counts = Counter()
        for line, value in enumerate(rows(folder / "messages.jsonl"), 1):
            kind, index = value["g1_pool"], value["pool_row_index"]
            original = pools[kind][index]
            expected = copy.deepcopy(original)
            expected.update(pool_row_index=index, original_row_id=original["id"], g1_pool=kind)
            expected["id"] = f"v26:{kind}:{original.get('dataset', kind)}:{original['id']}"
            require(value == expected, "Packed arm differs from its exact source pool row")
            selected[(kind, index)] = original
            counts[kind] += 1
        require(sum(counts.values()) == pin["rows"] == 2600, "Arm row count mismatch")
        arm_counts[arm] = dict(counts)
    originals = {(r["dataset"], r["id"]): r for r in rows(replay / "F4-replay-messages.jsonl")}
    raw = {r["id"]: r for r in rows(KIT / "train/train.jsonl")}
    require(sha(KIT / "train/train.jsonl") == seed_report["inputs_sha256"]["train/train.jsonl"], "Train bytes changed")
    tasks_path = H.parent / "v20/g2-manifest-01/tasks.json"
    manifest_path = H.parent / "v20/g2-accepted-assembly-04/manifest.json"
    tasks = {r["id"]: r for r in load(tasks_path)}
    assembly = load(manifest_path)
    require(sha(tasks_path) == assembly["assets_sha256"][str(tasks_path.relative_to(BASE))], "Invented task pin mismatch")
    b6_path = H.parent / "v19/b6-history20-v193-01/augmentation-outcomes.json"
    b6 = {r["id"]: r for r in load(b6_path)}
    runtime = load_runtime(KIT, "public_test" if args.scope == "program" else "train")
    catalog = tools_from_catalog(KIT, "train") if args.scope == "train" else None
    errors = rows(H / "A/g1/error-table.jsonl") if args.scope == "train" else []
    transcripts = {}
    if args.scope == "train":
        for name, filename in [("W-PM", "asr-crossfit-wpm-transcripts.jsonl"), ("ASR2", "asr-crossfit-transcripts.jsonl")]:
            require(sha(H / filename) == seed_report["inputs_sha256"][filename], "Cross-fit transcript changed")
            transcripts[name] = {r["clip"]: r["text"] for r in rows(H / filename)}
    gold_cache = {}
    def gold_source(sid):
        if sid not in gold_cache:
            trajectory = checked_replay(raw[sid], catalog, lambda x: runtime.ToolEnv("train", x, root=KIT))
            messages, specs, first = whole_messages(trajectory, catalog)
            base = {"id": sid, "parent_id": sid, "kind": "gold", "split": "train", "messages": messages, "tools": specs, "first_current_message": first, "function_masked": False, "state_receipt": trajectory["state_receipt"], "date_table_applied": False, "training_ready": False}
            choices = {x["call_index"]: x for x in list_choice_candidates(raw[sid], trajectory, catalog)}
            gold_cache[sid] = base, choices
        return gold_cache[sid]
    failures, counts, checked = [], Counter(), []
    with tempfile.TemporaryDirectory(prefix="v26-c-rereview-") as temp:
        stage = Path(temp)
        (stage / "train").mkdir()
        for (pool, index), value in selected.items():
            program = pool == "F4_REPLAY" and value["kind"] == "program"
            if program != (args.scope == "program"):
                continue
            try:
                sid = value["parent_id"]
                if pool == "F4_REPLAY":
                    source = originals[(value["dataset"], value["id"])]
                    require(value == with_date_table(source, controller), "F4 row changed beyond the pinned date table")
                    target = unmask(value)
                    if program:
                        task = tasks[sid]
                        require(task["training_eligible"] and sid.startswith(("u2", "v20-")), "Source is not an eligible invented fixture")
                        initial, calls, expected_hash = task["initial_state"], task["reference_calls"], task["reference_hash"]
                        catpath = MAIN / task["catalog_path"]
                        require(sha(catpath) == assembly["assets_sha256"][task["catalog_path"]], "Invented catalog pin mismatch")
                        expected_state = None
                    else:
                        initial = load(KIT / "train/train_environment" / sid / "state.json")
                        changed, initial = transform_gold(raw[sid], initial, target, b6)
                        calls = changed["label"]["tool_calls"]
                        expected_state = copy.deepcopy(initial)
                        expected_state.update(copy.deepcopy(changed["label"]["final_state"]))
                        expected_hash = runtime.state_hash(expected_state)
                        catpath = KIT / "train/train_tools_catalog.json"
                else:
                    require(sid in raw, "New G1 parent is not train")
                    gold, choices = gold_source(sid)
                    if pool in ("T1", "T4"):
                        changed = copy.deepcopy(raw[sid])
                        if pool == "T1":
                            candidate = value["noise_provenance"]
                            error = errors[candidate["error_line"] - 1]
                            found = [q for q in noise_candidates(raw[sid], catalog, [(candidate["error_line"], error)]) if q["id"] == candidate["query_candidate_id"]]
                            require(len(found) == 1, "Query error does not reproduce from the pinned train error")
                            require(candidate in contextual_noise_views(raw[sid], found[0], transcripts), "ASR context does not reproduce from train cross-fit")
                            for turn in user_turns(changed):
                                if turn["audio"] == candidate["clip"]:
                                    turn["audio_text"] = candidate["corrupted_transcript"]
                                elif turn["audio"] in candidate["context_transcripts"]:
                                    turn["audio_text"] = candidate["context_transcripts"][turn["audio"]]
                            call_index = candidate["call_index"]
                            action = copy.deepcopy(changed["label"]["tool_calls"][call_index])
                            action["arguments"][candidate["field"]] = controller.shorten_search_text(candidate["corrupted_query"])
                        else:
                            call_index = int(value["id"].rsplit(":", 1)[1])
                            action = empty_action(changed["label"]["tool_calls"][call_index], catalog, controller)
                        trajectory = checked_variant(changed, catalog, lambda x: runtime.ToolEnv("train", x, root=KIT), controller, call_index, action, choices[call_index]["gold_selected_ids"], recover=pool == "T1")
                        rebuilt = serialize(trajectory, catalog, controller)
                        rebuilt.update(id=value["id"], kind=pool)
                        if pool == "T1":
                            rebuilt["noise_provenance"] = candidate
                    elif pool == "T2":
                        name = value["asr_source"]
                        rebuilt = noisy_view(gold, raw[sid], transcripts[name], name)
                        rebuilt.update(id=value["id"], kind="T2")
                    elif pool == "T3":
                        rebuilt = {**gold, "id": value["id"], "kind": "T3", "oversampling": "one additional gold copy beside F4 replay"}
                    else:
                        raise ValueError("Unknown G1 pool")
                    require(value == with_date_table(rebuilt, controller), "Final G1 messages do not reproduce from allowed source and D format")
                    target = value
                    initial = load(KIT / "train/train_environment" / sid / "state.json")
                    expected_state = copy.deepcopy(initial)
                    expected_state.update(copy.deepcopy(raw[sid]["label"]["final_state"]))
                    expected_hash = runtime.state_hash(expected_state)
                    catpath = KIT / "train/train_tools_catalog.json"
                    calls = [copy.deepcopy(c["function"]) for m in target["messages"][target["first_current_message"]:] for c in m.get("tool_calls", [])]
                current_calls = [c["function"] for m in target["messages"][target["first_current_message"]:] for c in m.get("tool_calls", [])]
                require(current_calls == calls, "Current targets differ from expected source calls")
                state_path = stage / "train/train_environment/audit/state.json"
                state_path.parent.mkdir(parents=True, exist_ok=True)
                state_path.write_text(json.dumps(initial, ensure_ascii=False))
                (stage / "train/train_tools_catalog.json").write_bytes(catpath.read_bytes())
                env = runtime.ToolEnv("train", "audit", root=stage)
                observations = {}
                for message in target["messages"][target["first_current_message"]:]:
                    for call in message.get("tool_calls", []):
                        action = call["function"]
                        require(env.validate(action["name"], action["arguments"])["ok"], "Actual ToolEnv rejects a target")
                        result = copy.deepcopy(env.call(action["name"], action["arguments"]))
                        if action["name"] != "sys.ask_missing_info":
                            observations[call["id"]] = action["name"], result
                    if message["role"] == "tool":
                        name, result = observations.pop(message["tool_call_id"])
                        require(message["name"] == name and json.loads(message["content"]) == result, "Tool observation differs from actual execution")
                require(not observations and env.get_tool_calls() == calls, "Missing observation or call log mismatch")
                require(env.get_state_hash() == expected_hash, "Full final state differs from source gold")
                if expected_state is not None:
                    # ToolEnv.get_state() and the kit state hash exclude root _meta.
                    expected_state.pop("_meta", None)
                    require(env.get_state() == expected_state, "Full final state dictionary mismatch")
                if pool != "F4_REPLAY":
                    receipt = value["state_receipt"]
                    require(content_hash(env.get_state()) == receipt["actual_final_sha256"] == receipt["expected_final_sha256"], "State receipt does not match independent execution")
                    require(content_hash(env.get_tool_calls()) == receipt["actual_calls_sha256"], "Actual call receipt mismatch")
                counts[pool] += 1
                counts["masked_unmasked"] += bool(value.get("function_masked"))
                checked.append({"pool": pool, "pool_row_index": index, "actual_final_sha256": env.get_state_hash(), "calls_sha256": content_hash(calls), "source_reproduced": True})
            except (ValueError, KeyError, TypeError, IndexError) as error:
                failures.append({"pool": pool, "pool_row_index": index, "error_type": type(error).__name__, "reason": str(error)[:160]})
            if (len(checked) + len(failures)) % 250 == 0:
                print(json.dumps({"scope": args.scope, "checked": len(checked), "failed": len(failures)}), flush=True)
    report = {"status": "PASS" if not failures else "FAIL", "scope": args.scope, "request_time": request["time"], "arm_report_sha256": request["report_sha256"], "unique_selected_rows": len(selected), "checked": len(checked), "counts": dict(counts), "arm_counts": arm_counts, "failures": failures, "receipts": checked, "inputs": {"train": sha(KIT / "train/train.jsonl"), "invented_tasks": sha(tasks_path), "assembly": sha(manifest_path), "b6_outcomes": sha(b6_path)}, "no_model_loaded": True, "no_training_rows_generated_or_saved": True, "final_g1_go": False}
    write_new(args.report, report)
    print(json.dumps({k: v for k, v in report.items() if k not in ("receipts", "arm_counts", "failures")}), flush=True)
    raise SystemExit(bool(failures))

if __name__ == "__main__":
    main()
