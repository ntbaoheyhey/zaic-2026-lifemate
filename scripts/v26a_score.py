"""Score collected A152 outputs locally and bind G1 gates to matched parents."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric
from v26a_training_plan import load, sha
from v26a_training_worker import segment_eligible

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def checked_collection(collected, job):
    collected = Path(collected)
    receipt = load(collected / "collection.json")
    if receipt["job"] != job or receipt["remote_status"] != "COMPLETE":
        raise ValueError("Require a complete collection from this exact job")
    for name, pin in receipt["files_sha256"].items():
        path = (collected / name).resolve()
        if not path.is_relative_to(collected.resolve()) or sha(path) != pin:
            raise ValueError("Collected evidence changed or escaped its root")
    return receipt


def pilot_gate(child, parent):
    for row in (child, parent):
        if (
            not math.isfinite(row["value"])
            or not 0 <= row["value"] <= 100
            or type(row["empty"]) is not int
            or not 0 <= row["empty"] <= 152
        ):
            raise ValueError("Require finite scores and valid empty counts")
    if (
        child["status"] != "MEASURED"
        or parent["status"] != "MEASURED"
        or child["samples"] != 152
        or parent["samples"] != 152
        or child["stack"] != parent["stack"]
        or child["parent_plan_sha256"] != parent["plan_sha256"]
        or child.get("mode") != "pilot"
        or parent["stack"]["controller"].get("date_table") is not True
        or any(
            parent["stack"]["controller"].get(k)
            for k in ("recover_empty_search", "untranslated_fallback")
        )
    ):
        raise ValueError("G1 needs its exact complete date-only parent comparison")
    score_pass = child["value"] >= parent["value"] - 1.0
    empty_pass = child["empty"] <= parent["empty"] + 2
    return {
        "verdict": "PASS" if score_pass and empty_pass else "FAIL",
        "score_pass": score_pass,
        "empty_pass": empty_pass,
        "value": child["value"],
        "empty": child["empty"],
        "parent_value": parent["value"],
        "parent_empty": parent["empty"],
        "job": child["job"],
        "parent_job": parent["job"],
        "plan_sha256": child["plan_sha256"],
        "parent_plan_sha256": parent["plan_sha256"],
        "training_sha256": child["training_sha256"],
        "sources_seen": child["sources_seen"],
    }


def standalone_checkpoint(repo, plan):
    """Rebind a separate mid evaluation to the immutable training collection."""
    from v26a_kaggle import current_review, sealed
    from v26a_public import checkpoint_evidence

    current_review(repo, plan)
    checkpoint = plan["g1_checkpoint"]
    directory = Path(repo) / "outputs/kaggle" / checkpoint["job"]
    training, pre, _ = sealed(directory / "launch")
    receipt = checked_collection(directory / "collected", checkpoint["job"])
    if checkpoint["mode"] == "retained":
        from v27a_retained import retained_evidence

        spec, expected = retained_evidence(repo, checkpoint["job"])
    else:
        spec, expected = checkpoint_evidence(training, directory / "collected", receipt)
        expected["source_plan_sha256"] = pre["plan_sha256"]
    if checkpoint != expected:
        raise ValueError("Standalone A152 names a different collected checkpoint")
    if "g1_matched_public" in plan:
        from v27a_final_a152 import checked_public

        spec = checked_public(repo, plan)
    return training, pre, spec


def score(repo, job, root, evaluation_bundle, output, parent_score=None):
    repo, root, evaluation_bundle, output = map(
        Path, (repo, root, evaluation_bundle, output)
    )
    if output.exists():
        raise ValueError("Preserve the prior score and gate")
    launch = repo / "outputs/kaggle" / job / "launch"
    collected = launch.parent / "collected"
    plan, pre = load(launch / "plan.local.json"), load(launch / "cpu-preflight.json")
    if plan["job"] != job or sha(launch / "plan.local.json") != pre["plan_sha256"]:
        raise ValueError("The sealed job changed")
    receipt = checked_collection(collected, job)
    training = plan["training"]
    provenance_name = (
        "fit/input-provenance.json" if training else "input-provenance.json"
    )
    required = {
        provenance_name,
        "wall-result.json",
        *[
            f"p{i}/A152{suffix}"
            for i in (0, 1)
            for suffix in (".jsonl", ".traces.jsonl", ".run.json")
        ],
    }
    if training:
        required.update({"fit/training-finished.json", "g1-spec.json"})
    if not required <= receipt["files_sha256"].keys():
        raise ValueError("Required evidence is absent from the terminal collection")
    provenance = load(collected / provenance_name)
    if (
        provenance["job"] != job
        or provenance.get("pins", provenance.get("file_pins")) != plan["pins"]
        or load(collected / "wall-result.json")["exit_code"] != 0
    ):
        raise ValueError("Runtime provenance differs or the worker failed")
    spec = load(collected / "g1-spec.json") if training else provenance["spec"]
    expected = plan["config"]["evaluation_spec"] if training else pre["checkpoint_spec"]
    separate = None
    if not training:
        if spec != expected:
            raise ValueError("Standalone A152 measured a different checkpoint spec")
        if "g1_checkpoint" in plan:
            separate = standalone_checkpoint(repo, plan)
            if spec != separate[2]:
                raise ValueError("Mid A152 changed the selected evaluation stack")
    stack = {
        k: spec[k]
        for k in (
            "controller",
            "alpha",
            "asr_sha256",
            "base_sha256",
            "evaluation_manifest_sha256",
        )
    }
    if stack != {k: expected[k] for k in stack}:
        raise ValueError("The measured evaluation stack changed")
    manifest_path = evaluation_bundle / "manifest.json"
    if sha(manifest_path) != spec["evaluation_manifest_sha256"]:
        raise ValueError("The local scoring panel differs from the remote input")
    ids = load(manifest_path)["panels"]["A152"]
    if len(ids) != 152 or len(set(ids)) != 152:
        raise ValueError("Require the exact A152 panel")
    for i in (0, 1):
        run = load(collected / f"p{i}/A152.run.json")
        if (
            run["status"] != "complete"
            or run["watchdog_seconds"] != 50
            or run["samples"] != 76
            or run["index"] != i
        ):
            raise ValueError(
                "A152 shard did not finish with the matched 50-second budget"
            )
    panel = collect_panel([collected / f"p{i}/A152.jsonl" for i in (0, 1)], ids)
    if not panel["complete"]:
        raise ValueError("Never score an incomplete A152 panel as a pilot pass")
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    metric = rollout_metric(
        panel,
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    result = {
        "status": "MEASURED",
        "job": job,
        "samples": 152,
        "watchdog": 50,
        "value": metric["score"],
        "empty": sum(not r["tool_calls"] for r in panel["predictions"].values()),
        "timeouts": metric["timeouts"],
        "execution_errors": metric["execution_errors"],
        "stack": stack,
        "plan_sha256": pre["plan_sha256"],
        "collection_sha256": sha(collected / "collection.json"),
        "metric": metric,
        "labels_scored_locally": True,
    }
    if training:
        finished = load(collected / "fit/training-finished.json")
        if not segment_eligible(finished, plan["mode"]):
            raise ValueError(
                "Training stopped for nonfinite arithmetic or incomplete epoch"
            )
        result.update(
            mode=plan["mode"],
            sources_seen=finished["state"]["sources_seen"],
            parent_plan_sha256=pre["parent_plan_sha256"],
            training_sha256=plan["config"]["pool_pins"]["G1_MIX"],
            final_all_data=True,
            collapse_alarm_only=True,
        )
        if plan["mode"] == "pilot":
            if parent_score is None:
                raise ValueError(
                    "Pilot verdict requires its locally scored matched parent"
                )
            result["pilot_gate"] = pilot_gate(result, load(parent_score))
            result["parent_score_sha256"] = sha(parent_score)
    elif separate is not None and "g1_matched_public" in plan:
        from v27a_final_a152 import checked_parent_score, matched_parent_gate

        if parent_score is None:
            raise ValueError("Final A152 requires its exact matched parent score")
        result.update(
            mode=plan["g1_checkpoint"]["mode"], sources_seen=plan["g1_checkpoint"]["sources_seen"],
            g1_checkpoint=plan["g1_checkpoint"],
            g1_matched_public=plan["g1_matched_public"],
        )
        result["matched_parent_gate"] = matched_parent_gate(
            result, checked_parent_score(repo, plan, load(parent_score)),
            plan["g1_matched_parent_job"],
        )
        result["parent_score_sha256"] = sha(parent_score)
    elif separate is not None:
        if parent_score is None:
            raise ValueError("Mid A152 requires its locally scored date-only parent")
        source, source_pre, _ = separate
        result.update(
            mode="mid",
            sources_seen=plan["g1_checkpoint"]["sources_seen"],
            g1_checkpoint=plan["g1_checkpoint"],
            parent_plan_sha256=source_pre["parent_plan_sha256"],
            training_sha256=source["config"]["pool_pins"]["G1_MIX"],
        )
        result["checkpoint_gate"] = pilot_gate(
            {**result, "mode": "pilot"}, load(parent_score)
        )
        result["parent_score_sha256"] = sha(parent_score)
    atomic_json(output, result)
    return {
        k: v
        for k, v in result.items()
        if k in ("job", "status", "value", "empty", "timeouts", "pilot_gate")
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job")
    for name in ("repo", "root", "evaluation-bundle", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--parent-score", type=Path)
    print(json.dumps(score(**vars(p.parse_args()))))


if __name__ == "__main__":
    main()
