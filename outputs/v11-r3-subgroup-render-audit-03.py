"""CPU analysis of one completed R3 part or its verified four-part aggregate."""

import argparse
import json
from pathlib import Path

from completion_dataset import RawCompletionDataset
from r11_audit_rationalization import audit, read_rollouts
from r11_rationalize import digest, summarize
from r11_render_training import render
from transformers import AutoTokenizer

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json, timestamp

p = argparse.ArgumentParser()
p.add_argument("--source", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
assert not a.output.is_absolute() and not a.output.exists()
root = Path("data")
planpath = Path("outputs/v11-r3-pilot-plan-01.json")
plan = json.loads(planpath.read_text())
assert digest(root / "train/train.jsonl") == plan["dataset_sha256"]
for path, sha in plan["input_sha256"].items():
    assert digest(path) == sha
reportpath = a.source / "report.json"
report = json.loads(reportpath.read_text())
paths = [a.source / "rollouts.jsonl", a.source / "stripped-trajectories.jsonl"]
for path in paths:
    assert digest(path) == report["files_sha256"][str(path)]
records, accepted = read_rollouts(paths[0]), read_jsonl(paths[1])
assert len(accepted) == report["kept_unique_trajectories"]
ids = sorted({r["id"] for r in records})
assert set(ids) <= set(plan["ids"])
assert len(ids) in (16, 64)
mainpath = Path("outputs/v11-r5-main-trajectories-01/trajectories.jsonl")
mainreportpath = mainpath.with_name("report.json")
mainreport = json.loads(mainreportpath.read_text())
assert digest(mainpath) == mainreport["files_sha256"][str(mainpath)]
prior = read_jsonl(mainpath)
raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in ids}
runtime = load_runtime(root, "train")
result = audit(accepted, records, raw, prior, runtime, root)
assert all(report[k] == v for k, v in result["pilot_yield"].items())
seen = {r["source_id"] for r in prior if r.get("input_mode") == "gold"}
boundpath = Path("outputs/v11-r3-firstprompt-bound-cpu-01.json")
bound = json.loads(boundpath.read_text())
over = {r["id"] for r in bound["details"] if r["prompt_already_over_cap"]}
result["subgroups"] = {}
for name, selected in [
    ("prior_main_gold", set(ids) & seen),
    ("no_prior_main_gold", set(ids) - seen),
    ("first_prompt_over8072", set(ids) & over),
    ("first_prompt_not_over8072", set(ids) - over),
]:
    result["subgroups"][name] = (
        summarize([r for r in records if r["id"] in selected], sorted(selected))
        if selected
        else {"samples": 0}
    )
# Restore full inference schema; exclude source-family examples through existing renderer.
tokenizer = AutoTokenizer.from_pretrained(
    "models/v10-d-main-4bit", local_files_only=True, trust_remote_code=False
)
bank = FewShotBank("outputs/e5-fewshot-bank-v4-02")
catalog = tools_from_catalog(root, "train")
details = {r["id"]: r for r in result["details"]}
fit = []
rendered = []
for row in accepted:
    pairs = render(row, catalog, tokenizer, bank)
    length = max(p["total_tokens"] for p in pairs)
    fits = length <= 8072
    details[row["id"]].update(max_total_tokens=length, fits8072=fits)
    if fits:
        dataset = RawCompletionDataset(pairs, tokenizer, ids, 8072)
        for pair in pairs:
            dataset.process(pair)
        fit.append(row)
        rendered.extend(pairs)
result["restored_schema"] = {
    "cap": 8072,
    "fit_unique_trajectories": len(fit),
    "fit_unique_sources": len({r["source_id"] for r in fit}),
    "fit_rescued_sources": len(
        {r["source_id"] for r in fit if details[r["id"]]["rescued_greedy_failure"]}
    ),
    "fit_prior_duplicates": sum(
        details[r["id"]]["exact_prior_training_trajectory"] for r in fit
    ),
    "fit_exact_gold_calls": sum(details[r["id"]]["exact_gold_calls"] for r in fit),
    "fit_pairs": len(rendered),
    "fit_no_call_trajectories": sum(not r["steps"] for r in fit),
    "balanced_for_training": False,
}
a.output.mkdir(parents=True)
for name, rows in [("fit-trajectories.jsonl", fit), ("rendered-fit.jsonl", rendered)]:
    with (a.output / name).open("x") as h:
        for row in rows:
            h.write(json.dumps(row, ensure_ascii=False) + "\n")
result.update(
    time=timestamp(),
    source=str(a.source),
    input_sha256={
        str(p): digest(p)
        for p in [
            planpath,
            reportpath,
            *paths,
            mainpath,
            mainreportpath,
            boundpath,
            Path("outputs/v11-r3-subgroup-render-audit-03.py"),
        ]
    },
    files_sha256={
        str(a.output / n): digest(a.output / n)
        for n in ["fit-trajectories.jsonl", "rendered-fit.jsonl"]
    },
)
atomic_json(a.output / "report.json", result)
print(
    json.dumps(
        {k: result[k] for k in ["pilot_yield", "restored_schema"]}, ensure_ascii=False
    )
)
