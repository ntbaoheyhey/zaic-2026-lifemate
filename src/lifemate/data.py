from __future__ import annotations

import collections
import hashlib
import importlib
import json
import unicodedata
from pathlib import Path


def read_jsonl(path):
    rows = [
        json.loads(s)
        for s in Path(path).read_text(encoding="utf-8").splitlines()
        if s.strip()
    ]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate ids in {path}")
    return rows


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def checkpoint_manifest(path):
    manifest = Path(path) / "download-manifest.json"
    return json.loads(manifest.read_text()) if manifest.is_file() else {}


def declared_budget(llm, asr=None):
    lm = checkpoint_manifest(llm)
    speech = checkpoint_manifest(asr) if asr else {}
    lp, sp = (
        lm.get("base_parameter_count"),
        speech.get("base_parameter_count", 0 if not asr else None),
    )
    if lp is not None and lp >= 5_000_000_000:
        raise ValueError("Declared LLM size must be less than 5B.")
    total = lp + sp if lp is not None and sp is not None else None
    if total is not None and total >= 6_000_000_000:
        raise ValueError("Declared total size must be less than 6B.")
    return {
        "llm": lm,
        "asr": speech,
        "declared_parameters": total,
        "status": "declared manifest check; not an independent tensor audit"
        if total
        else "undeclared; verify size before submission",
    }


def tools_from_catalog(root, split):
    path = Path(root) / split / f"{split}_tools_catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    return {t["name"]: t for a in catalog["apps"] for t in a["tools"]}


def load_runtime(root, split):
    """Import the supplied package, not app states; reject mixed-split imports."""
    import sys

    package = (Path(root) / split / "zaic_tools").resolve()
    if not (package / "__init__.py").is_file():
        raise ValueError(f"Runtime missing: {package}")
    existing = sys.modules.get("zaic_tools")
    if existing and Path(existing.__file__).resolve().parent != package:
        raise RuntimeError("Use a separate process for each dataset split/runtime.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(package.parent))
    return importlib.import_module("zaic_tools")


def build_manifest(rows, dataset_sha256, seed=2026):
    """Group duplicate last-turn transcripts, then stratify groups, train only."""
    grouped = collections.defaultdict(list)
    for row in rows:
        text = " ".join(unicodedata.normalize("NFC", row["audio_text"]).lower().split())
        grouped[text].append(row)
    strata = collections.defaultdict(list)
    for text, group in sorted(grouped.items()):
        row = min(group, key=lambda x: x["id"])
        calls = row["label"]["tool_calls"]
        category = (
            "empty"
            if not calls
            else "ask"
            if any(c["name"] == "sys.ask_missing_info" for c in calls)
            else "action"
        )
        key = (category, bool(row.get("history")), min(len(calls), 4))
        rank = hashlib.sha256(f"{seed}:{text}".encode()).hexdigest()
        strata[key].append((rank, [r["id"] for r in group]))
    parts = {"train": [], "dev": [], "validation": []}
    for groups in strata.values():
        groups.sort()
        n = len(groups)
        held = max(1, round(n * 0.15)) if n >= 3 else 0
        for i, (_, ids) in enumerate(groups):
            name = "validation" if i < held else "dev" if i < 2 * held else "train"
            parts[name].extend(ids)
    for ids in parts.values():
        ids.sort(key=lambda q: hashlib.sha256(f"{seed}:{q}".encode()).hexdigest())
    return {
        "version": 1,
        "seed": seed,
        "source_split": "train",
        "dataset_sha256": dataset_sha256,
        "method": "transcript-grouped, stratified by empty/ask/action, history and call count; approximately 70/15/15",
        "counts": {k: len(v) for k, v in parts.items()},
        "partitions": parts,
    }


def select_rows(root, split, manifest=None, partition="dev", limit=None):
    path = Path(root) / split / f"{split}.jsonl"
    rows = read_jsonl(path)
    if manifest:
        if split != "train":
            raise ValueError(
                "A training manifest cannot select public/private samples."
            )
        m = json.loads(Path(manifest).read_text())
        if m["dataset_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(
                "Dataset differs from the split manifest; regenerate deliberately."
            )
        by_id = {r["id"]: r for r in rows}
        rows = [by_id[q] for q in m["partitions"][partition]]
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        rows = rows[:limit]
    return rows


def make_input(row, split, transcripts=None, *, allow_empty_transcripts=False):
    """Whitelist model-visible fields. Never pass labels or private state."""

    def transcript(turn):
        if transcripts is not None:
            value = transcripts.get(turn["audio"])
            if not isinstance(value, str) or (
                not allow_empty_transcripts and not value.strip()
            ):
                raise ValueError(f"Missing ASR transcript for {turn['audio']}")
            return value
        if split != "train":
            raise ValueError(
                "Gold transcript mode is allowed on train only; supply local ASR transcripts."
            )
        return turn["audio_text"]

    history = []
    for turn in row.get("history", []):
        if turn["role"] == "user":
            history.append({"role": "user", "text": transcript(turn)})
        elif turn["role"] == "assistant":
            history.append(
                {
                    k: turn[k]
                    for k in ("role", "text", "tool_calls", "tool_results")
                    if k in turn
                }
            )
    # Context's installed_apps must not smuggle a state field into the prompt.
    ctx = row["context"]
    context = {
        k: ctx[k]
        for k in ("current_time", "timezone", "location", "user_profile")
        if k in ctx
    }
    context["installed_apps"] = {
        app: {"tools": value.get("tools", [])}
        for app, value in ctx["installed_apps"].items()
    }
    return {"context": context, "history": history, "request": transcript(row)}
