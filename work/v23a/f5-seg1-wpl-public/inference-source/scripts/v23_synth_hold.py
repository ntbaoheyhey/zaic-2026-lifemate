"""Gold-text ToolEnv probes from invented SYNTH_HOLD fixtures only."""

from __future__ import annotations

import copy
import json
import re
import zipfile
from pathlib import Path

from v22_jobs import digest


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode()


def accepted_hold_assets(repo, rows):
    """Use C's pinned train runtime extension, including its canonical hash rules."""
    from lifemate.data import load_runtime

    repo = Path(repo)
    bus = repo / "outputs/handoff/v22"
    record = json.loads((bus / "C2A.json").read_text())["pack_v1"]
    archive = repo / record["path"]
    if (
        record["leak_check"] != "pass"
        or digest(archive.read_bytes()) != record["sha256"]
    ):
        raise ValueError("Synthetic runtime archive differs from C's accepted pin")
    pack = bus / "synth/pack-v1"
    with zipfile.ZipFile(archive) as source:
        names = [
            name
            for name in source.namelist()
            if name == "tools/all_tools.json"
            or (name.startswith("kit/zaic_tools/") and name.endswith(".py"))
        ]
        local = {
            p.relative_to(pack).as_posix()
            for p in (pack / "kit/zaic_tools").rglob("*.py")
        }
        if set(names) != local | {"tools/all_tools.json"}:
            raise ValueError("Synthetic runtime files differ from the accepted archive")
        for name in names:
            if (pack / name).read_bytes() != source.read(name):
                raise ValueError(
                    "Synthetic runtime content differs from the accepted archive"
                )
    runtime = load_runtime(pack, "kit")
    catalog = json.loads((pack / "tools/all_tools.json").read_text())
    return hold_assets(rows, catalog, runtime, pack / "kit/zaic_tools")


def hold_assets(rows, catalog, runtime, runtime_path):
    """Keep gold labels out of inference rows and environment states at current time."""
    files, visible, gold, hashes = {}, [], [], {}
    for row in rows:
        sid = row["id"]
        if (
            not re.fullmatch(r"[\w:-]+", sid)
            or sid.startswith(("public_", "private_"))
            or sid in hashes
        ):
            raise ValueError("Require unique invented hold IDs")
        fixture = row["validation_row"]
        state = copy.deepcopy(fixture["environment"])
        env = runtime.Session(sid, state, catalog)
        stage = fixture.get("meta", {}).get("environment_stage", "before_history")
        if stage not in {"before_history", "current"}:
            raise ValueError("Unknown synthetic environment stage")
        if stage == "before_history":
            for turn in fixture.get("history", []):
                if turn["role"] == "assistant":
                    for call in turn.get("tool_calls", []):
                        env.call(call["name"], call["arguments"])
        initial = copy.deepcopy(env.get_state())
        hashes[sid] = env.get_state_hash()
        for call in fixture["label"]["tool_calls"]:
            result = env.call(call["name"], call["arguments"])
            if result.get("ok") is False:
                raise ValueError("Invented hold gold rollout failed")
        if env.get_state_hash() != fixture["state_hash_final"]:
            raise ValueError("Invented hold final hash does not match gold rollout")
        label = {
            "tool_calls": copy.deepcopy(fixture["label"]["tool_calls"]),
            "final_state": copy.deepcopy(env.get_state()),
        }
        expected = copy.deepcopy(initial)
        expected.update(
            copy.deepcopy(fixture["label"].get("final_state", label["final_state"]))
        )
        if runtime.state_hash(expected) != env.get_state_hash():
            raise ValueError("Invented hold scoring label differs from gold rollout")
        visible.append(
            {"id": sid, **{k: fixture[k] for k in ("context", "history", "audio_text")}}
        )
        gold.append({"id": sid, "label": label, "history": bool(fixture["history"])})
        # Session.get_state() excludes metadata, but ToolEnv needs it to reopen
        # the fixture with the same installed tools and current time.
        entry = copy.deepcopy(initial)
        if "_meta" in state:
            entry["_meta"] = copy.deepcopy(state["_meta"])
        files[f"data/train/train_environment/{sid}/state.json"] = encoded(entry)
    files["gold.jsonl"] = b"".join(encoded(r) for r in visible)
    files["scoring.jsonl"] = b"".join(encoded(r) for r in gold)
    files["data/train/train_tools_catalog.json"] = encoded(catalog)
    for path in Path(runtime_path).rglob("*.py"):
        files["data/train/zaic_tools/" + path.relative_to(runtime_path).as_posix()] = (
            path.read_bytes()
        )
    manifest = {
        "ids": [r["id"] for r in visible],
        "initial_state_hashes": hashes,
        "files_sha256": {name: digest(payload) for name, payload in files.items()},
        "invented_fixtures_only": True,
    }
    files["manifest.json"] = encoded(manifest)
    return {"synth-hold/" + name: payload for name, payload in files.items()}


def evaluation_inputs(config):
    from v20_g1_evaluate import sha, verify_files

    from lifemate.data import read_jsonl

    bundle = Path(config["synth_hold_bundle"])
    if sha(bundle / "manifest.json") != config["synth_hold_manifest_sha256"]:
        raise ValueError("SYNTH_HOLD manifest changed")
    manifest = json.loads((bundle / "manifest.json").read_text())
    verify_files(bundle, manifest["files_sha256"])
    rows = read_jsonl(bundle / "gold.jsonl")
    ids = manifest["ids"]
    if len(ids) != 100 or len(set(ids)) != 100 or [r["id"] for r in rows] != ids:
        raise ValueError("Require the exact 100-row SYNTH_HOLD panel")
    allowed = {"id", "context", "history", "audio_text"}
    if any(set(row) != allowed for row in rows):
        raise ValueError("SYNTH_HOLD inference must contain only visible fields")
    return bundle, rows, manifest, bundle / "scoring.jsonl"
