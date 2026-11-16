"""Capture real agent prefixes under gold forcing; no model or hidden-state reads."""

from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import random
from collections import Counter
from pathlib import Path

from build_trajectories import step_examples
from p11_mmr_quota import MMRQuotaBank
from render_fewshot_training import render_source

from lifemate import backends, native_agent
from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBackend, FewShotBank
from lifemate.run_io import atomic_json, timestamp


def sha(value):
    return hashlib.sha256(value).hexdigest()


def first_difference(a, b):
    for index, (left, right) in enumerate(zip(a, b)):
        if left != right:
            return index
    return min(len(a), len(b)) if len(a) != len(b) else None


def visible_completion(completion, tokenizer, eos_ids):
    ids = tokenizer.encode(completion, add_special_tokens=False)
    stop = next((i for i, token in enumerate(ids) if token in eos_ids), len(ids))
    return tokenizer.decode(ids[:stop]), ids, stop


class Capture:
    context_limit = 16384

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.turns = []

    def complete(self, messages, *, tools, max_tokens, deadline):
        options = dict(tools=tools, add_generation_prompt=True, enable_thinking=False)
        prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, **options)
        ids = self.tokenizer.apply_chat_template(
            messages, tokenize=True, return_dict=False, **options
        )
        if ids != self.tokenizer.encode(prompt, add_special_tokens=False):
            raise ValueError("Backend text/token template routes disagree")
        if len(ids) + max_tokens > self.context_limit:
            raise ValueError("Real inference context limit exceeded")
        self.turns.append(
            dict(prompt=prompt, token_ids=ids, messages=copy.deepcopy(messages))
        )
        return ""


class GoldBackend:
    context_limit = 16384

    def __init__(self, tokenizer, source, base_pairs, banks, eos_ids):
        self.tokenizer = tokenizer
        self.base_pairs = base_pairs
        self.eos_ids = eos_ids
        self.turn = 0
        self.sinks = {name: Capture(tokenizer) for name in ["none", *banks]}
        self.wrappers = {
            name: FewShotBackend(
                sink, banks[name], source["item"], source_id=source["id"]
            )
            if name in banks
            else sink
            for name, sink in self.sinks.items()
        }

    def complete(self, messages, **kwargs):
        for wrapper in self.wrappers.values():
            wrapper.complete(messages, **kwargs)
        if self.turn not in self.base_pairs:
            raise ValueError("Runner requested a step beyond gold trajectory")
        reply, ids, stop = visible_completion(
            self.base_pairs[self.turn]["completion"], self.tokenizer, self.eos_ids
        )
        self.last_prompt_tokens = len(self.sinks["e5"].turns[-1]["token_ids"])
        self.last_generated_tokens = stop + (stop < len(ids))
        self.last_finish_reason = "stop"
        self.turn += 1
        return reply


def select_sources(raw, trained, count):
    eligible = sorted(
        sid for sid in trained if len(raw[sid]["label"]["tool_calls"]) >= 2
    )
    rng = random.Random(1401)
    asks = [
        sid
        for sid in eligible
        if any(
            call["name"] == "sys.ask_missing_info"
            for call in raw[sid]["label"]["tool_calls"]
        )
    ]
    selected = rng.sample(asks, min(5, len(asks), count))
    longest = sorted(
        eligible, key=lambda sid: (-len(raw[sid]["label"]["tool_calls"]), sid)
    )
    selected += [sid for sid in longest if sid not in selected][
        : min(5, count - len(selected))
    ]
    selected += rng.sample(
        [sid for sid in eligible if sid not in selected], count - len(selected)
    )
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--model", type=Path, default=Path("models/v10-d-main-4bit"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--count", type=int, default=30)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh run directory; never overwrite a journal")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    raw = {row["id"]: row for row in read_jsonl(args.root / "train/train.jsonl")}
    historical_path = Path("outputs/e5-training-bundle-v4-01/train-ready.jsonl")
    historical = {
        (r["source_id"], r["step"]): r
        for r in read_jsonl(historical_path)
        if r["input_mode"] == "gold"
    }
    trained = {sid for sid, _ in historical}
    heldout = set(
        json.loads(Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text())[
            "ids"
        ]
    )
    original = json.loads(Path("outputs/splits.json").read_text())
    if not trained <= set(original["partitions"]["train"]) or trained & heldout:
        raise ValueError("Training selection leaked heldout/dev")
    selected = select_sources(raw, trained, args.count)
    replays = {
        row["id"]: row
        for row in read_jsonl("outputs/p4-g3-gold-01/replay.jsonl")
        if row["id"] in selected
    }
    catalog = tools_from_catalog(args.root, "train")
    runtime = load_runtime(args.root, "train")
    banks = {
        "e5": FewShotBank("outputs/e5-fewshot-bank-v4-02"),
        "mmr": MMRQuotaBank("outputs/e5-fewshot-bank-v4-02"),
    }
    if any(heldout & {r["id"] for r in bank.examples} for bank in banks.values()):
        raise ValueError("Heldout example in demonstration bank")
    eos_ids = {tokenizer.eos_token_id}
    config = json.loads((args.model / "generation_config.json").read_text())
    configured = config["eos_token_id"]
    eos_ids.update(configured if isinstance(configured, list) else [configured])
    args.output.mkdir(parents=True)
    pins = {}
    for obj in [
        native_agent.run_agent,
        backends.MLXBackend,
        step_examples,
        render_source,
        FewShotBackend,
        MMRQuotaBank,
    ]:
        p = Path(inspect.getfile(obj))
        pins[f"{obj.__module__}.{obj.__name__}"] = sha(p.read_bytes())
    atomic_json(
        args.output / "plan.json",
        dict(
            id="F1",
            time=timestamp(),
            source_ids=selected,
            seed=1401,
            selection="5 ask, 5 longest, 20 seeded multi-step own-train; no outcomes used",
            code_hashes=pins,
            historical_sha256=sha(historical_path.read_bytes()),
            eos_ids=sorted(eos_ids),
            bank_pins={k: v.pin for k, v in banks.items()},
            max_steps=10,
            max_calls=10,
            max_tokens=256,
            timeout=30,
        ),
    )
    summaries = []
    with (
        (args.output / "steps.jsonl").open("x") as steps,
        (args.output / "journal.jsonl").open("x") as journal,
    ):
        for sid in selected:
            trajectory = replays[sid]
            if trajectory["item"] != make_input(raw[sid], "train"):
                raise ValueError("Cached model-visible source changed")
            if [r["action"] for r in trajectory["steps"]] != raw[sid]["label"][
                "tool_calls"
            ]:
                raise ValueError("Cached gold calls changed")
            base = {
                row["step"]: row
                for row in step_examples(trajectory, catalog, "native", tokenizer)
            }
            train = {"none": base}
            for name, bank in banks.items():
                train[name] = {
                    row["step"]: row
                    for row, _ in render_source(
                        trajectory, catalog, tokenizer, bank, "gold", base
                    )
                }
            backend = GoldBackend(tokenizer, trajectory, base, banks, eos_ids)
            env = runtime.ToolEnv("train", sid, root=args.root)
            prediction, trace = native_agent.run_agent(
                trajectory["item"],
                catalog,
                env,
                backend,
                timeout=30,
                max_steps=10,
                max_calls=10,
                max_tokens=256,
                block_repeated_calls=True,
                min_generation_seconds=3,
            )
            observed = [event for event in trace["trace"] if "executed" in event]
            summary = dict(
                source_id=sid,
                expected_steps=len(base),
                captured_steps=backend.turn,
                gold_calls=len(trajectory["steps"]),
                actual_calls=len(prediction["tool_calls"]),
                stop_reason=trace["stop_reason"],
                calls_match=prediction["tool_calls"] == raw[sid]["label"]["tool_calls"],
                observations_match=[e["result"] for e in observed]
                == [e["result"] for e in trajectory["steps"]],
                mismatches=[],
                parser_failures=[],
                unreachable=[],
                trace=trace,
            )
            for name, pairs in train.items():
                captures = backend.sinks[name].turns
                for step, pair in pairs.items():
                    reply, target_ids, stop = visible_completion(
                        pair["completion"], tokenizer, eos_ids
                    )
                    expected = (
                        []
                        if pair["terminal"]
                        else [trajectory["steps"][step]["action"]]
                    )
                    try:
                        parsed, _ = native_agent.parse_native_plan(reply, catalog)
                        parser_ok = parsed == expected
                    except (ValueError, TypeError):
                        parser_ok = False
                    if not parser_ok:
                        summary["parser_failures"].append([name, step])
                    if step >= len(captures):
                        summary["unreachable"].append(
                            [
                                name,
                                step,
                                "post-ask terminal"
                                if trace["stop_reason"] == "ask_missing_info"
                                else trace["stop_reason"],
                            ]
                        )
                        continue
                    captured = captures[step]
                    train_ids = tokenizer.encode(
                        pair["prompt"], add_special_tokens=False
                    )
                    byte_diff = first_difference(
                        pair["prompt"].encode(), captured["prompt"].encode()
                    )
                    token_diff = first_difference(train_ids, captured["token_ids"])
                    old = historical.get((sid, step)) if name == "e5" else None
                    record = dict(
                        source_id=sid,
                        arm=name,
                        step=step,
                        terminal=pair["terminal"],
                        inference_prompt=captured["prompt"],
                        inference_token_ids=captured["token_ids"],
                        training_prompt=pair["prompt"],
                        training_token_ids=train_ids,
                        target=pair["completion"],
                        target_ids=target_ids,
                        target_eos_index=stop,
                        tokens_after_eos=target_ids[stop + 1 :],
                        parser_accepts_target=parser_ok,
                        byte_first_difference=byte_diff,
                        token_first_difference=token_diff,
                        historical_pair_matches=None
                        if old is None
                        else all(old[k] == pair[k] for k in ["prompt", "completion"]),
                        demo_source_ids=[]
                        if name == "none"
                        else backend.wrappers[name].turns[step]["source_ids"],
                    )
                    if byte_diff is not None or token_diff is not None:
                        summary["mismatches"].append(
                            [name, step, byte_diff, token_diff]
                        )
                    steps.write(json.dumps(record, ensure_ascii=False) + "\n")
            journal.write(json.dumps(summary, ensure_ascii=False) + "\n")
            journal.flush()
            steps.flush()
            summaries.append(summary)
            print(
                json.dumps(
                    {
                        k: summary[k]
                        for k in [
                            "source_id",
                            "captured_steps",
                            "stop_reason",
                            "mismatches",
                            "calls_match",
                        ]
                    }
                ),
                flush=True,
            )
    report = dict(
        id="F1",
        time=timestamp(),
        sources=len(summaries),
        captured_steps=sum(r["captured_steps"] for r in summaries),
        expected_steps=sum(r["expected_steps"] for r in summaries),
        mismatches=[
            {"source_id": r["source_id"], "differences": r["mismatches"]}
            for r in summaries
            if r["mismatches"]
        ],
        parser_failures=sum(len(r["parser_failures"]) for r in summaries),
        actual_calls_match_sources=sum(r["calls_match"] for r in summaries),
        observations_match_sources=sum(r["observations_match"] for r in summaries),
        stops=dict(Counter(r["stop_reason"] for r in summaries)),
        unreachable=[
            {"source_id": r["source_id"], "steps": r["unreachable"]}
            for r in summaries
            if r["unreachable"]
        ],
        journal_sha256=sha((args.output / "journal.jsonl").read_bytes()),
        steps_sha256=sha((args.output / "steps.jsonl").read_bytes()),
    )
    atomic_json(args.output / "report.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
