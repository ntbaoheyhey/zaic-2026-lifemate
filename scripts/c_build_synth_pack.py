"""Build a portable catalog/code/train-only teammate pack; no test state reads."""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import re
import shutil
import statistics
import sys
from collections import Counter
from pathlib import Path

from v19_synthetic import APPS

from lifemate.native_agent import SYSTEM
from lifemate.partial_capability import partial_capability


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def build(root, repo, out):
    out.mkdir(parents=True, exist_ok=True)
    for folder in ("kit/zaic_tools", "tools", "examples", "fixtures/examples"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    train_kit = root / "train/zaic_tools"
    extension = root / "public_test/zaic_tools"
    difference = []
    for path in sorted(extension.rglob("*.py")):
        rel = path.relative_to(extension)
        old = train_kit / rel
        if not old.exists() or digest(old) != digest(path):
            difference.append(
                {
                    "file": str(rel),
                    "change": "added" if not old.exists() else "different",
                }
            )
    for path in train_kit.rglob("*.py"):
        dest = out / "kit/zaic_tools" / path.relative_to(train_kit)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    for app in (*APPS, "_shop_match", "_geo"):
        shutil.copyfile(
            extension / "apps" / (app + ".py"),
            out / "kit/zaic_tools/apps" / (app + ".py"),
        )
    # Only usage-example identifiers in docstrings are changed; execution is intact.
    for path in (out / "kit").rglob("*.py"):
        source = path.read_text()
        tree = ast.parse(source)
        spans = []
        for node in ast.walk(tree):
            if (
                isinstance(
                    node,
                    (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
                )
                and node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc = node.body[0]
                spans.append((doc.lineno - 1, doc.end_lineno))
        lines = source.splitlines(keepends=True)
        for start, end in spans:
            for i in range(start, end):
                lines[i] = re.sub(r"public_\d+", "sample_demo", lines[i]).replace(
                    "public_test", "demo"
                )
        path.write_text("".join(lines))
    catalog = json.loads((root / "train/train_tools_catalog.json").read_text())
    newer = json.loads(
        (root / "public_test/public_test_tools_catalog.json").read_text()
    )
    added = [a for a in newer["apps"] if a["id"] in APPS]
    catalog["apps"].extend(added)
    catalog["note"] = (
        "Catalog/code and program-invented fixtures only; no test examples."
    )
    save(out / "tools/all_tools.json", catalog)
    save(out / "tools/new_apps_tools.json", {"apps": added})
    tools = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    count = sum(len(a["tools"]) for a in added)
    assert count == 34
    for name in ("synthlib.py", "validate_synth.py"):
        shutil.copyfile(repo / "scripts/c_synth_assets" / name, out / name)
    shutil.copyfile(
        repo / "scripts/c_synth_assets/convert_to_trainer.py",
        out / "tools/convert_to_trainer.py",
    )
    (out / "tools/trainer-system.txt").write_text(partial_capability(SYSTEM))
    # Extract only the established program-invented builders, not model/IO code.
    source = (repo / "scripts/v19_synthetic.py").read_text()
    tree = ast.parse(source)
    funcs = {
        n.name: ast.get_source_segment(source, n)
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
    }
    body = '"""Program-invented U2 fixture constructors; no dataset access."""\nimport copy\nimport json\nimport re\nfrom datetime import date, timedelta\n'
    body += (
        f"APPS = {APPS!r}\n\n" + funcs["call"] + "\n\n" + funcs["invented_tasks"] + "\n"
    )
    source = (repo / "scripts/v19_program_tasks.py").read_text()
    tree = ast.parse(source)
    funcs = {
        n.name: ast.get_source_segment(source, n)
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
    }
    pool = next(
        n
        for n in tree.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id == "ENTITY_POOLS"
    )
    body += "\n" + ast.get_source_segment(source, pool) + "\n"
    for name in (
        "annotate_visible_missing",
        "blueprints",
        "instantiate",
        "diversified",
        "compose",
    ):
        body += "\n\n" + funcs[name]
    (out / "fixtures/builders.py").write_text(body + "\n")
    (out / "fixtures/__init__.py").write_text('"""Invented fixtures."""\n')
    sys.path.insert(0, str(out))
    from fixtures.builders import blueprints
    from synthlib import CATALOG, make_env, normalize, render, write_rows

    tasks = blueprints(CATALOG)
    for app in APPS:
        candidates = [t for t in tasks if t["app"] == app]
        task = next(
            (
                t
                for t in candidates
                if any(tools[c["name"]]["kind"] == "read" for c in t["reference_calls"])
                and any(
                    tools[c["name"]]["kind"] == "write" for c in t["reference_calls"]
                )
            ),
            copy.deepcopy(candidates[0]),
        )
        if app == "public_transit":
            task["reference_calls"] += candidates[1]["reference_calls"]
        if app == "translator":
            task["initial_state"]["notes"] = {"notes": []}
            task["initial_state"]["_meta"]["tools"] += ["notes.create"]
            task["reference_calls"].append(
                {
                    "name": "notes.create",
                    "arguments": {
                        "title": "Bản dịch thử nghiệm",
                        "content": "Have a peaceful day",
                    },
                }
            )
        alias = "transit" if app == "public_transit" else app
        save(out / "fixtures/examples" / (alias + ".json"), task["initial_state"])
        calls = task["reference_calls"]
        demo = '"""Run the invented fixture with the same Session returned by ToolEnv."""\nimport json\nimport sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1]))\nfrom synthlib import CATALOG\nfrom zaic_tools import Session\n'
        demo += f'initial = json.loads((Path(__file__).parent / "examples/{alias}.json").read_text())\nenv = Session("demo-{alias}", initial, CATALOG)\n'
        demo += f"calls = json.loads({json.dumps(calls, ensure_ascii=False)!r})\n"
        demo += 'for call in calls:\n    result = env.call(call["name"], call["arguments"])\n    assert result.get("ok") and result.get("done") is not False, result\n    print(call["name"], json.dumps(result, ensure_ascii=False))\nprint("state_hash_final", env.get_state_hash())\n'
        (out / "fixtures" / ("demo_" + alias + ".py")).write_text(demo)
    raw = [json.loads(s) for s in (root / "train/train.jsonl").read_text().splitlines()]
    sentences = {
        normalize(s)
        for row in raw
        for turn in [row, *row["history"]]
        for s in re.split(r"[.!?\n]+", turn.get("audio_text", ""))
        if normalize(s)
    }
    save(
        out / "tools/train-sentence-hashes.json",
        sorted(hashlib.sha256(s.encode()).hexdigest() for s in sentences),
    )
    dev = set()
    for path, keys in [
        ("outputs/dev-ab.json", ("partitions", "dev-A")),
        ("outputs/v8-r-agent-heldout-150-01/manifest.json", ("ids",)),
        ("outputs/v13-eng/t001-dfit-01/plan.json", ("ids",)),
    ]:
        value = json.loads((repo / path).read_text())
        for key in keys:
            value = value[key]
        dev.update(value)
    raw.sort(
        key=lambda r: (r["id"] in dev, hashlib.sha256(r["id"].encode()).hexdigest())
    )

    def calls(r):
        return r["label"]["tool_calls"]

    def writes(r):
        return [c for c in calls(r) if tools[c["name"]]["kind"] == "write"]

    def rw(r):
        return any(
            tools[c["name"]]["kind"] == "read"
            and any(tools[v["name"]]["kind"] == "write" for v in calls(r)[i + 1 :])
            for i, c in enumerate(calls(r))
        )

    selectors = [
        ("empty", 3, lambda r: not calls(r)),
        (
            "ask_only",
            3,
            lambda r: (
                len(calls(r)) == 1 and calls(r)[0]["name"] == "sys.ask_missing_info"
            ),
        ),
        (
            "ask_after_read",
            2,
            lambda r: (
                len(calls(r)) > 1
                and calls(r)[-1]["name"] == "sys.ask_missing_info"
                and any(tools[c["name"]]["kind"] == "read" for c in calls(r)[:-1])
            ),
        ),
        (
            "history_3plus",
            5,
            lambda r: (
                len(r["history"]) >= 3
                and any(t.get("tool_results") for t in r["history"])
            ),
        ),
        (
            "multi_item_write",
            3,
            lambda r: (
                max(Counter(c["name"] for c in writes(r)).values(), default=0) >= 2
            ),
        ),
        (
            "condition_exclusion",
            4,
            lambda r: bool(
                re.search(r"\b(nếu|trừ|chỉ|không .*thì)\b", r["audio_text"].lower())
            ),
        ),
        (
            "one_call",
            4,
            lambda r: (
                len(calls(r)) == 1 and calls(r)[0]["name"] != "sys.ask_missing_info"
            ),
        ),
        ("read_write_2to3", 6, lambda r: 2 <= len(calls(r)) <= 3 and rw(r)),
    ]
    selected, ids = [], set()
    for category, count_wanted, predicate in selectors:
        group = [r for r in raw if r["id"] not in ids and predicate(r)][:count_wanted]
        assert len(group) == count_wanted, category
        for original in group:
            row = copy.deepcopy(original)
            ids.add(row["id"])
            row["environment"] = json.loads(
                (
                    root / "train/train_environment" / row["id"] / "state.json"
                ).read_text()
            )
            row["meta"] = {
                "provenance": "official_train_reference_only",
                "environment_stage": "current",
                "selection_category": category,
            }
            env = make_env(row)
            for c in calls(row):
                env.call(c["name"], c["arguments"])
            row["state_hash_final"] = env.get_state_hash()
            selected.append(row)
    write_rows(out / "examples/train-30.jsonl", selected)
    all_tasks = {
        t["id"]: t
        for t in json.loads(
            (repo / "outputs/handoff/v20/g2-manifest-01/tasks.json").read_text()
        )
    }
    original_rows = [
        json.loads(s)
        for s in (repo / "outputs/handoff/v20/g2-accepted-assembly-04/messages.jsonl")
        .read_text()
        .splitlines()
    ]
    chosen, source_rows, used_apps = [], [], set()
    for original in original_rows:
        task = all_tasks.get(original["id"])
        if (
            not task
            or task["app"] not in APPS
            or task["app"] in used_apps
            or not task["id"].startswith("u2")
            or task["visible_input"]["history"]
        ):
            continue
        if not any(
            tools[c["name"]]["kind"] == "write" for c in task["reference_calls"]
        ):
            continue
        row = {
            "id": task["id"],
            "audio_text": task["visible_input"]["request"],
            "context": task["visible_input"]["context"],
            "history": [],
            "environment": task["initial_state"],
            "label": {
                "tool_calls": task["reference_calls"],
                "tool_results": task["reference_results"],
            },
            "meta": {
                "provenance": "retained_U2_program_fixture",
                "environment_stage": "before_history",
                "template_id": task["template_id"],
            },
        }
        env = make_env(row)
        for c in calls(row):
            env.call(c["name"], c["arguments"])
        row["state_hash_final"] = env.get_state_hash()
        candidate = render(row)
        assert (
            candidate["messages"] == original["messages"]
            and candidate["tools"] == original["tools"]
            and candidate["first_current_message"] == original["first_current_message"]
        ), row["id"]
        from validate_synth import worker

        if not worker((candidate, "trainer"))["pass"]:
            continue
        chosen.append(candidate)
        source_rows.append(row)
        used_apps.add(task["app"])
        if len(chosen) == 5:
            break
    assert len(chosen) == 5
    write_rows(out / "examples/synth-format-5.jsonl", chosen)
    write_rows(out / "examples/teammate-format-5.jsonl", source_rows)
    history = Counter(len(r["history"]) for r in raw)
    sizes = [len(r["context"]["installed_apps"]) for r in raw]
    family = Counter()
    historical_ids = 0
    write_samples = 0
    asks = []
    for row in raw:
        if writes(row):
            write_samples += 1
        hist = set(strings(row["history"]))
        if any(
            str(v) in hist
            for c in writes(row)
            for k, v in c["arguments"].items()
            if k == "id" or k.endswith("_id")
        ):
            historical_ids += 1
        for i, c in enumerate(calls(row)):
            if c["name"] == "sys.ask_missing_info":
                asks.append(c["arguments"])
            if tools[c["name"]]["kind"] != "write":
                continue
            family["writes"] += 1
            previous = [a for a in calls(row)[:i] if tools[a["name"]]["kind"] == "read"]
            family["preceded_by_read"] += bool(previous)
            for verb in ("list", "search", "get", "status"):
                family[verb] += any(verb in a["name"].split(".")[-1] for a in previous)
    lines = [
        "# Train-label conventions",
        f"{len(raw)} official train samples; counts are descriptive, not new policy.",
        f"Write calls: {family['writes']}; preceded by any current-turn read: {family['preceded_by_read']} ({100 * family['preceded_by_read'] / family['writes']:.2f}%).",
        "| Earlier read family | Write calls preceded by family |",
        "|---|---:|",
    ]
    lines += [
        f"| {verb} | {family[verb]} |" for verb in ("list", "search", "get", "status")
    ]
    lines += [
        "Families overlap; get/status includes tools whose names contain that token.",
        f"Write samples with an exact ID argument already in history: {historical_ids}/{write_samples}.",
        f"Installed apps min/median/max: {min(sizes)}/{statistics.median(sizes):g}/{max(sizes)}.",
        f"Samples with history: {sum(bool(r['history']) for r in raw)}/{len(raw)}.",
        "History entries (user + assistant): "
        + ", ".join(f"{n}: {count}" for n, count in sorted(history.items()))
        + ".",
        f"Clarification labels: {len(asks)}; arguments use tool_name plus params (schema parameter names).",
        "Example: " + json.dumps(asks[0], ensure_ascii=False),
        "Dates are YYYY-MM-DD; date-times are ISO-8601 (usually seconds plus +07:00).",
        "Time-only tools use HH:MM. Money amounts are numeric VND; no currency symbols in numeric arguments.",
        "Use the supplied current_time/timezone, exact enum values and actual retrieved IDs.",
        "History actions are already applied in official train environment snapshots. Synthetic rows use a pre-history environment, replayed once before the label.",
    ]
    (out / "conventions.md").write_text("\n".join(lines) + "\n")
    save(
        out / "tools/kit-diff.json",
        {
            "differences": difference,
            "policy": "Train runtime unchanged except docstring examples; add eleven app modules and two shared helpers. Dynamic discovery registers them. Train utils/canon retained; no evaluation data copied.",
            "new_tools": 34,
            "all_tools": len(tools),
            "apps": len(catalog["apps"]),
        },
    )
    save(
        out / "tools/build-receipt.json",
        {
            "train_rows": 30,
            "selection": dict(
                Counter(r["meta"]["selection_category"] for r in selected)
            ),
            "dev_ids_selected": sum(r["id"] in dev for r in selected),
            "u2_rows": 5,
            "new_tools": 34,
            "all_tools": len(tools),
            "no_audio_or_weights": True,
        },
    )
    print(
        json.dumps(
            {
                "output": str(out),
                "new_tools": 34,
                "all_tools": len(tools),
                "train_rows": len(selected),
                "u2_rows": len(chosen),
            }
        )
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--repo", type=Path, default=Path("."))
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    build(args.data_root, args.repo.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
