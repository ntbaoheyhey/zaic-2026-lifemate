"""Train-schema and invented-only rehearsal fixtures; no public sample input."""

from __future__ import annotations

import copy
import json
import shutil
import wave
from pathlib import Path

CASES = [
    "layout-private",
    "layout-public",
    "data-readonly",
    "result-missing",
    "split-runtime",
    "state-access",
    "output-order",
    "four-fields",
    "kit-validator",
    "duplicate-ids",
    "zero-samples",
    "history-none",
    "history-large",
    "history-missing-audio",
    "audio-missing",
    "audio-zero",
    "audio-long",
    "audio-rate",
    "audio-stereo",
    "audio-disguised",
    "catalog-new",
    "catalog-large",
    "apps-fifteen",
    "context-overflow",
    "loop-malformed",
    "loop-unknown",
    "loop-wrong-type",
    "loop-tool-raises",
    "loop-fifty",
    "loop-empty",
    "loop-ask",
    "llm-raises",
    "asr-raises",
    "time-llm",
    "time-asr",
    "network-blocked",
    "write-boundary",
    "offline-environment",
    "determinism",
    "notebook-parity",
    "flush-kill",
    "scale-2000",
    "scale-end-to-end",
    "source-isolation",
]


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def wav(path, rate=16000, channels=1, seconds=0.02):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\0\0" * int(rate * channels * seconds))


def build(directory, case, kit_root):
    """Each case gets its own split/runtime, state and audio, all C-owned."""
    directory, kit_root = Path(directory), Path(kit_root)
    split = "public_test" if case == "layout-public" else "private_test"
    root = directory / "data"
    folder = root / split
    folder.mkdir(parents=True)
    kit = kit_root / "train"
    shutil.copytree(
        kit / "zaic_tools",
        folder / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    catalog = json.loads((kit / "train_tools_catalog.json").read_text())
    # Copy schemas, never public samples or environments. All values below invented.
    note_app = next(a for a in catalog["apps"] if a["id"] == "notes")
    installed = {"notes": {"tools": [t["name"] for t in note_app["tools"]]}}
    state = {"notes": {"notes": []}}
    if case == "apps-fifteen":
        for app in catalog["apps"]:
            if app["id"] not in {"notes", "sys"} and len(installed) < 15:
                installed[app["id"]] = {"tools": [t["name"] for t in app["tools"]]}
                state[app["id"]] = {}
    if case in {"catalog-new", "loop-tool-raises"}:
        tools = [
            {
                "name": "c_probe_new.apply",
                "kind": "write",
                "app": "c_probe_new",
                "description": "Save a nested invented payload.",
                "returns": "ok",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "payload": {
                            "type": "object",
                            "properties": {
                                "enabled": {"type": "boolean"},
                                "counts": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                },
                            },
                            "required": ["enabled", "counts"],
                        },
                        "mode": {"type": "string", "enum": ["keep", "replace"]},
                        "optional": {"type": "string"},
                    },
                    "required": ["payload", "mode"],
                },
            },
            {
                "name": "c_probe_new.explode",
                "kind": "write",
                "app": "c_probe_new",
                "description": "Deliberately raise inside the supplied runtime.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        ]
        catalog["apps"].append({"id": "c_probe_new", "tools": tools})
        installed["c_probe_new"] = {"tools": [t["name"] for t in tools]}
        state["c_probe_new"] = {}
        # Extend our supplied split runtime, never the release source or original kit.
        with (folder / "zaic_tools/__init__.py").open("a") as out:
            out.write("""\nclass _CProbeApp:
    def __init__(self, session, state):
        self.session, self.state = session, state
    def apply(self, payload, mode, optional=None):
        self.state.update(payload=payload, mode=mode, optional=optional)
        return {"ok": True}
    def explode(self):
        raise RuntimeError("deliberate rehearsal exception")
APPS["c_probe_new"] = _CProbeApp
TOOLS.update({"c_probe_new.apply": "write", "c_probe_new.explode": "write"})
""")
    if case == "catalog-large":
        # Eight train catalogs exceeds the requested fivefold public schema scale;
        # only invented names and train schema structure supply the additional tools.
        original = copy.deepcopy(catalog["apps"])
        for generation in range(8):
            for app in original:
                clone = copy.deepcopy(app)
                name = f"c_scale_{generation}_{app['id']}"
                clone["id"] = name
                for tool in clone["tools"]:
                    tool["name"] = name + "." + tool["name"].split(".")[-1]
                    tool["app"] = name
                catalog["apps"].append(clone)
        for app in catalog["apps"]:
            installed[app["id"]] = {"tools": [t["name"] for t in app["tools"]]}
    dump(folder / f"{split}_tools_catalog.json", catalog)
    count = {"zero-samples": 0, "output-order": 3, "scale-end-to-end": 2000}.get(
        case, 2
    )
    rows, states = [], {}
    for index in range(count):
        sid = f"rehearsal_{index:04d}"
        context = {
            "current_time": "2026-01-03T08:00:00+07:00",
            "timezone": "Asia/Ho_Chi_Minh",
            "installed_apps": installed,
        }
        audio = f"audio/{sid}/{sid}.wav"
        row = {"id": sid, "context": context, "history": [], "audio": audio}
        entry = {
            "_meta": {
                "current_time": context["current_time"],
                "tools": [t for a in installed.values() for t in a["tools"]],
            },
            **copy.deepcopy(state),
        }
        states[sid] = entry
        dump(folder / f"{split}_environment" / sid / "state.json", entry)
        wav(
            folder / audio,
            rate=8000 if case == "audio-rate" and index == 0 else 16000,
            channels=2 if case == "audio-stereo" and index == 0 else 1,
            seconds=60 if case == "audio-long" and index == 0 else 0.02,
        )
        if index == 0 and case in {"audio-missing", "audio-zero", "audio-disguised"}:
            path = folder / audio
            if case == "audio-missing":
                path.unlink()
            else:
                path.write_bytes(b"" if case == "audio-zero" else b"not a wave file")
        if index == 0 and case in {
            "history-large",
            "history-missing-audio",
            "context-overflow",
        }:
            for turn in range(6):
                reference = f"audio/{sid}/{sid}_u{turn + 1}.wav"
                wav(folder / reference)
                row["history"].extend(
                    [
                        {"role": "user", "audio": reference},
                        {
                            "role": "assistant",
                            "text": "Fixture history.",
                            "tool_calls": [{"name": "notes.list", "arguments": {}}],
                            "tool_results": [
                                {
                                    "ok": True,
                                    "notes": [
                                        "invented "
                                        * (4000 if case == "context-overflow" else 1500)
                                    ],
                                }
                            ],
                        },
                    ]
                )
            if case == "history-missing-audio":
                (folder / row["history"][0]["audio"]).unlink()
        rows.append(row)
    if case == "duplicate-ids":
        rows.append(copy.deepcopy(rows[0]))
    (folder / f"{split}.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    return {
        "root": str(root),
        "split": split,
        "rows": rows,
        "states": states,
        "case": case,
        "output": str(directory / "result/submission.jsonl"),
        "catalog_bytes": (folder / f"{split}_tools_catalog.json").stat().st_size,
    }
