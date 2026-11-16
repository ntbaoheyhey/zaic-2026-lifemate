"""Score complete T007 arms locally on separate train100/heldout150 panels."""

import argparse
import json
from pathlib import Path

from kaggle_inputs import verify_files
from v13_checkpoint_pair import ARMS, verify_input
from v13_evaluate import evaluate_artifact, panel_rows, source_pair, unique_index
from v13_teacher import digest

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp


def verify_complete_pair(bundle, result):
    verify_files(bundle, "research-manifest.json")
    cfg = verify_input(bundle)
    ids = cfg["panels"]["train100"] + cfg["panels"]["heldout150"]
    records, outputs, provenance = {}, {}, {}
    for arm in ARMS:
        path = result / f"checkpoint-{arm}.jsonl"
        run = json.loads(path.with_suffix(".run.json").read_text())
        merged = json.loads((result / f"merge-{arm}.json").read_text())
        if (
            run["ticket"] != "T-007"
            or run["arm"] != arm
            or run["status"] != "complete"
            or run["samples"] != 250
            or run["input_manifest_sha256"] != digest(bundle / "research-manifest.json")
            or run["config"] != cfg["runtime"]
            or run["runtime"]["gpu"] != ["Tesla T4", "Tesla T4"]
            or run["runtime"]["dtype"] != "torch.float16"
            or merged["arm"] != arm
            or merged["status"] != "export-complete"
            or merged["adapter_sha256"] != cfg["adapter_sha256"][arm]
            or merged["llm_parameters"] != 4539265536
            or merged["total_parameters"] != 5321691648
            or (arm == "200" and merged["historical200_exact"] is not True)
        ):
            raise ValueError("Require both complete approved paired arms")
        records[arm] = run
        predictions, traces = (
            read_jsonl(path),
            read_jsonl(path.with_suffix(".traces.jsonl")),
        )
        unique_index(predictions, ids, "predictions")
        unique_index(traces, ids, "traces")
        if [r["id"] for r in predictions] != ids or [t["id"] for t in traces] != ids:
            raise ValueError("Frozen panel order differs")
        if any(
            t.get("watchdog_seconds") != 30
            or t.get("watchdog_kind") != "spawn-process-sigkill"
            for t in traces
        ):
            raise ValueError("Missing hard-watchdog evidence")
        outputs[arm] = {"predictions": predictions, "traces": traces, "run": run}
        for p in (
            path,
            path.with_suffix(".traces.jsonl"),
            path.with_suffix(".run.json"),
            result / f"merge-{arm}.json",
        ):
            provenance[str(p)] = digest(p)
    if records["200"]["runtime"] != records["307"]["runtime"]:
        raise ValueError("Paired GPU/version/approval drift")
    return cfg, outputs, provenance


def score(root, bundle, result, output):
    if output.exists():
        raise ValueError("Preserve prior evaluations")
    cfg, arms, provenance = verify_complete_pair(bundle, result)
    panel = Path("outputs/v13-eng/t003-eval-01/panels.json")
    heldout, panel_spec = panel_rows(root, panel, "train-heldout")
    if [r["id"] for r in heldout] != cfg["panels"]["heldout150"]:
        raise ValueError("Heldout changed from INF2")
    by_id = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    reports = {}
    for name, ids in cfg["panels"].items():
        summaries, scores = {}, {}
        for arm in ARMS:
            target = output / name / f"checkpoint-{arm}.jsonl"
            target.parent.mkdir(parents=True, exist_ok=True)
            data = arms[arm]
            membership = set(ids)
            for key, path in (
                ("predictions", target),
                ("traces", target.with_suffix(".traces.jsonl")),
            ):
                path.write_text(
                    "".join(
                        json.dumps(row, ensure_ascii=False) + "\n"
                        for row in data[key]
                        if row["id"] in membership
                    )
                )
            atomic_json(
                target.with_suffix(".run.json"),
                {
                    **data["run"],
                    "samples": len(ids),
                    "panel": name,
                    "parent_artifacts_sha256": provenance,
                },
            )
            scores[arm], summaries[arm] = evaluate_artifact(
                root, [by_id[sid] for sid in ids], target, catalog, runtime
            )
        paired = source_pair(scores["200"], scores["307"], repeats=10000, seed=13001)
        groups = (
            summaries["200"]["lost_points_by_group"].keys()
            | summaries["307"]["lost_points_by_group"].keys()
        )
        reports[name] = {
            "control": summaries["200"],
            "candidate": summaries["307"],
            "paired": paired,
            "error_group_loss_delta": {
                g: summaries["307"]["lost_points_by_group"].get(g, 0)
                - summaries["200"]["lost_points_by_group"].get(g, 0)
                for g in sorted(groups)
            },
            "details": {arm: scores[arm]["details"] for arm in ARMS},
        }
    primary = reports["heldout150"]["paired"]
    receipt = {
        "ticket": "T-007",
        "created_at": timestamp(),
        "panels": reports,
        "heldout_metric_gate": primary["delta_points"] >= 5 and primary["ci95"][0] > 0,
        "train80_diagnostic": reports["train100"]["candidate"]["score"] >= 80,
        "input_manifest_sha256": digest(bundle / "research-manifest.json"),
        "source_artifacts_sha256": provenance,
        "scorer_sha256": digest(__file__),
        "limitations": [
            panel_spec["heldout_limitation"],
            "Train score is diagnostic, not semantic-fit or generalization proof.",
            "Official-kit-compatible proxy; no BEST promotion or A30 inference.",
        ],
        "decision": "ARCH review required; advance only to separately approved confirmation if kept",
    }
    atomic_json(output / "report.json", receipt)
    print(json.dumps({"primary": primary, "gate": receipt["heldout_metric_gate"]}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "bundle", "result", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    score(a.root, a.bundle, a.result, a.output)
