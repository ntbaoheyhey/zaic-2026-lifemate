"""Build the v22 clean, ASR-view and replay pools from train-only provenance."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from build_trajectories import replay
from v20_prepare_g0 import whole_messages
from v20_prepare_g3 import gold_rows
from v20_train_core import render_trajectory
from v21_noise import CURRENT_PREFIX
from v21_training import heldout_exclusion

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json

PUBLIC_APPS = {
    "grocery",
    "recipes",
    "parking",
    "public_transit",
    "pantry",
    "train_bus_tickets",
    "ecommerce",
    "event_tickets",
    "stocks",
    "translator",
    "habit_tracker",
}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def decode_plan(path):
    plan = json.loads(Path(path).read_text())
    data = base64.b64decode(plan["files"]["bundle/messages.jsonl"], validate=True)
    return (
        [json.loads(line) for line in data.splitlines()],
        json.loads(base64.b64decode(plan["files"]["bundle/config.json"])),
    )


def validate_sources(rows, excluded, *, final_all_data=False):
    """Dev ancestry is disallowed; real test inputs are disallowed in every arm."""
    excluded = set(excluded)
    for row in rows:
        ancestry = [row["id"], row.get("parent_id", ""), *row.get("ancestor_ids", [])]
        if row.get("split") in {"public_test", "private_test"} or any(
            str(sid).startswith(("public_test", "private_test", "public_", "private_"))
            for sid in ancestry
        ):
            raise ValueError("Test data cannot enter training")
        if not final_all_data and excluded.intersection(ancestry):
            raise ValueError("Dev ancestry cannot enter a dev arm")


def noisy_view(source, original, transcripts, source_name):
    """Replace every spoken user turn; empty ASR is the sole row-drop rule."""
    turns = [t for t in original.get("history", []) if t.get("role") == "user"]
    turns.append(original)
    indices = [i for i, m in enumerate(source["messages"]) if m["role"] == "user"]
    if len(indices) != len(turns):
        raise ValueError("ASR turns must align with the original trajectory")
    texts = [transcripts[turn["audio"]] for turn in turns]
    if any(not isinstance(text, str) for text in texts):
        raise ValueError("ASR transcript must be text")
    if any(not text.strip() for text in texts):
        return None
    result = copy.deepcopy(source)
    for n, (index, turn, text) in enumerate(zip(indices, turns, texts, strict=True)):
        prefix = CURRENT_PREFIX if n == len(turns) - 1 else ""
        if source["messages"][index]["content"] != prefix + turn["audio_text"]:
            raise ValueError("Noisy views require unmodified original speech")
        result["messages"][index]["content"] = prefix + text.strip()
    result.update(id=source["id"] + ":noisy", kind="noisy", asr_source=source_name)
    return result


def scalar_strings(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from scalar_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from scalar_strings(child)
    elif isinstance(value, str):
        yield value


def replace_exact(value, mapping):
    if isinstance(value, dict):
        return {mapping.get(k, k): replace_exact(v, mapping) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_exact(v, mapping) for v in value]
    return mapping.get(value, value) if isinstance(value, str) else value


def replace_text(value, old, new):
    if isinstance(value, dict):
        return {k: replace_text(v, old, new) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_text(v, old, new) for v in value]
    if isinstance(value, str):
        return re.sub(r"(?<!\w)" + re.escape(old) + r"(?!\w)", lambda _: new, value)
    return value


def history_mapping(row):
    item = make_input(row, "train")
    past = {
        value
        for turn in row.get("history", [])
        if turn.get("role") == "assistant"
        for value in scalar_strings(turn.get("tool_results", []))
    }
    current = json.dumps(
        {k: item[k] for k in ("request", "context")}, ensure_ascii=False
    )
    chosen = {
        value
        for call in row["label"]["tool_calls"]
        for key, arg in call.get("arguments", {}).items()
        if key == "id" or key.endswith(("_id", "_ids"))
        for value in scalar_strings(arg)
        if value in past and value not in current
    }
    return {
        value: "history_" + digest((row["id"] + ":" + value).encode())[:12]
        for value in sorted(chosen)
    }


def augmentation_pools(repo, raw, catalog, runtime, original_gold):
    """Extend the retained B1 free-text and B6 history-ID transformations."""
    retained, decisions = [], []
    paths = {
        "B1": "outputs/handoff/v19/b1-value20-v193-01/accepted-trajectories.jsonl",
        "B6": "outputs/handoff/v19/b6-history20-v193-01/augmented-trajectories.jsonl",
    }
    old = set()
    replacements = defaultdict(set)
    outcomes = json.loads(
        (repo / "outputs/handoff/v19/b1-value20-v193-01/outcomes.json").read_text()
    )
    for kind, name in paths.items():
        for trajectory in read_jsonl(repo / name):
            messages, tools, first = whole_messages(trajectory, catalog)
            retained.append(
                {
                    "id": trajectory["id"],
                    "parent_id": trajectory["parent_id"],
                    "kind": kind,
                    "messages": messages,
                    "tools": tools,
                    "first_current_message": first,
                    "function_masked": False,
                }
            )
            old.add((trajectory["parent_id"], kind))
            if kind == "B1":
                outcome = next(r for r in outcomes if r["id"] == trajectory["id"])
                before, after = (
                    outcome["replacement"]["from"],
                    outcome["replacement"]["to"],
                )
                for call in raw[trajectory["parent_id"]]["label"]["tool_calls"]:
                    for field, value in call.get("arguments", {}).items():
                        if value == before:
                            replacements[(call["name"], field)].add(after)
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary)
        (target / "train").mkdir()
        (target / "train/train_tools_catalog.json").write_bytes(
            (original_gold / "train/train_tools_catalog.json").read_bytes()
        )
        for sid, row in sorted(raw.items()):
            initial = json.loads(
                (
                    original_gold / "train/train_environment" / sid / "state.json"
                ).read_text()
            )
            transforms = []
            if (sid, "B1") not in old:
                candidates = []
                for call in row["label"]["tool_calls"]:
                    for field, value in call.get("arguments", {}).items():
                        if (
                            isinstance(value, str)
                            and len(value) >= 2
                            and value in row["audio_text"]
                        ):
                            for replacement in sorted(
                                replacements.get((call["name"], field), ())
                            ):
                                if replacement != value:
                                    candidates.append((value, replacement))
                if candidates:
                    before, after = min(
                        candidates, key=lambda v: digest((sid + str(v)).encode())
                    )
                    transforms.append(
                        (
                            "B1",
                            replace_text(row, before, after),
                            replace_text(initial, before, after),
                        )
                    )
            if (sid, "B6") not in old:
                mapping = history_mapping(row)
                if mapping:
                    transforms.append(
                        (
                            "B6",
                            replace_exact(row, mapping),
                            replace_exact(initial, mapping),
                        )
                    )
            for kind, changed, changed_state in transforms:
                changed["id"] = kind.lower() + "v22-" + sid
                state_path = (
                    target / "train/train_environment" / changed["id"] / "state.json"
                )
                state_path.parent.mkdir(parents=True)
                atomic_json(state_path, changed_state)
                env = runtime.ToolEnv("train", changed["id"], root=target)
                expected = copy.deepcopy(changed_state)
                expected.update(copy.deepcopy(changed["label"]["final_state"]))
                try:
                    trajectory = replay(
                        changed, catalog, lambda _, current_env=env: current_env
                    )
                    valid = env.get_state_hash() == runtime.state_hash(
                        expected
                    ) and all(
                        step["result"].get("ok") is not False
                        for step in trajectory["steps"]
                    )
                    if not valid:
                        raise ValueError(
                            "Augmented execution differs from transformed gold state"
                        )
                    messages, tools, first = whole_messages(trajectory, catalog)
                    retained.append(
                        {
                            "id": changed["id"],
                            "parent_id": sid,
                            "kind": kind,
                            "messages": messages,
                            "tools": tools,
                            "first_current_message": first,
                            "function_masked": False,
                        }
                    )
                    decisions.append({"id": changed["id"], "accepted": True})
                except ValueError as error:
                    decisions.append(
                        {"id": changed["id"], "accepted": False, "reason": str(error)}
                    )
    return retained, decisions


def transcripts_for(repo):
    bus = json.loads((repo / "outputs/handoff/v22/B2A.json").read_text())
    crossfit = bus.get("crossfit_transcripts", {})
    wpm = bus.get("crossfit_transcripts_wpm", {})
    if wpm.get("status") == "READY":
        crossfit = wpm
    if crossfit.get("status") == "READY":
        path = Path(
            crossfit.get("path") or crossfit.get("file") or crossfit["transcripts_path"]
        )
        path = path if path.is_absolute() else repo / path
        if crossfit.get("transcripts_sha256") and (
            digest(path.read_bytes()) != crossfit["transcripts_sha256"]
        ):
            raise ValueError("Crossfit transcript file differs from B's published pin")
        paths, name = (
            [path],
            crossfit.get("name", crossfit.get("asr_name", "deployment") + "-crossfit"),
        )
    else:
        paths = [
            repo
            / "outputs/handoff/v20/asr-screen/Zipformer-30M-RNNT-6000h/segments.jsonl",
            repo / "outputs/handoff/v20/v21-zipformer-train/transcripts.jsonl",
        ]
        name = "Zipformer-30M-RNNT-6000h"
    result = {}
    for path in paths:
        for row in (
            json.loads(line) for line in path.read_text().splitlines() if line.strip()
        ):
            audio = row.get("audio", row.get("clip"))
            if not isinstance(audio, str) or not audio:
                raise ValueError("ASR transcript lacks an audio or clip identity")
            if "audio" in row and "clip" in row and row["audio"] != row["clip"]:
                raise ValueError("ASR transcript audio and clip identities disagree")
            if audio in result and result[audio] != row["text"]:
                raise ValueError("Conflicting ASR transcript provenance")
            result[audio] = row["text"]
    return result, {
        "name": name,
        "files": {str(p.relative_to(repo)): digest(p.read_bytes()) for p in paths},
        "clips": len(result),
        "crossfit_ready": crossfit.get("status") == "READY",
    }


def build(repo, root, output):
    repo, root, output = map(Path, (repo, root, output))
    if output.exists():
        raise ValueError("Use a new version directory; preserve running inputs")
    c2, config = decode_plan(repo / "kaggle/jobs/v21-c2-seg01-r02/plan.local.json")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    excluded = heldout_exclusion(config["heldout_panels"], list(raw.values()))
    validate_sources(c2, excluded)
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    gold, _ = gold_rows(
        raw,
        [r for r in c2 if r["kind"] == "gold"],
        catalog,
        lambda sid: runtime.ToolEnv("train", sid, root=root),
    )
    augmented, decisions = augmentation_pools(repo, raw, catalog, runtime, root)
    transcripts, provenance = transcripts_for(repo)
    noisy = [
        view
        for row in gold
        if (view := noisy_view(row, raw[row["id"]], transcripts, provenance["name"]))
        is not None
    ]
    replay_program = read_jsonl(
        repo / "outputs/handoff/v20/g2-accepted-assembly-04/messages.jsonl"
    )
    replay_program = [
        r
        for r in replay_program
        if r.get("kind") == "program"
        and any(
            call["function"]["name"].split(".")[0] in PUBLIC_APPS
            for message in r["messages"][r["first_current_message"] :]
            for call in message.get("tool_calls", [])
        )
    ]
    g1, _ = decode_plan(repo / "kaggle/jobs/v20-g1-b-02/plan.local.json")
    masked = [r for r in g1 if r.get("kind") == "gold" and r.get("function_masked")]
    pools = {
        "GOLD_DEV": c2,
        "GOLD_ALL": gold + augmented,
        "NOISY_DEV": [r for r in noisy if r["parent_id"] not in excluded],
        "NOISY_ALL": noisy,
        "REPLAY_PUBLIC": replay_program,
        "REPLAY_MASKED": masked,
    }
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        repo / "outputs/handoff/v20/qwen3-tokenizer", local_files_only=True
    )
    output.mkdir(parents=True)
    report = {
        "excluded_ancestry": excluded,
        "asr": provenance,
        "pools": {},
        "heldout_panels": config["heldout_panels"],
        "training_test_rows": 0,
        "noisy_drop_rule": "empty transcript only",
        "noisy_scope": "All original gold sources; synthetic B1/B6 utterances have no recorded speech",
        "augmentation": {
            "retained_and_extended": len(augmented),
            "extension_attempts": decisions,
        },
        "renderer": "v20_train_core.render_trajectory all-turn; no truncation",
        "template_sha256": digest(tokenizer.chat_template.encode()),
    }
    for name, rows in pools.items():
        final = name.endswith("_ALL") or name == "REPLAY_MASKED"
        validate_sources(rows, excluded, final_all_data=final)
        folder = output / name
        folder.mkdir()
        messages = folder / "messages.jsonl"
        messages.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        )
        tokens = folder / "training.jsonl"
        maximum = 0
        with tokens.open("x") as stream:
            for row in rows:
                rendered = render_trajectory(row["messages"], row["tools"], tokenizer)
                maximum = max(maximum, len(rendered["input_ids"]))
                value = {
                    k: row[k] for k in ("id", "parent_id", "kind", "function_masked")
                }
                value.update({k: rendered[k] for k in ("input_ids", "labels", "spans")})
                stream.write(json.dumps(value, separators=(",", ":")) + "\n")
        report["pools"][name] = {
            "rows": len(rows),
            "kinds": dict(Counter(r["kind"] for r in rows)),
            "ids": [r["id"] for r in rows],
            "max_tokens": maximum,
            "messages": str(messages.relative_to(repo)),
            "training": str(tokens.relative_to(repo)),
            "messages_sha256": digest(messages.read_bytes()),
            "training_sha256": digest(tokens.read_bytes()),
            "dev_eligible_rows": sum(r.get("parent_id") not in excluded for r in rows),
        }
        atomic_json(output / "progress.json", report)
        print(
            json.dumps({"pool": name, "rows": len(rows), "max_tokens": maximum}),
            flush=True,
        )
    atomic_json(output / "datasets.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    build(args.repo.resolve(), args.root.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
