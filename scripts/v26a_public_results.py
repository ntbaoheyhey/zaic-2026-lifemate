"""Assemble G1 measurements and rank complete files against D's exact reference."""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import math
from datetime import datetime
from pathlib import Path

from v22_public import assemble
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS
from v26a_score import checked_collection, standalone_checkpoint
from v26a_training_plan import load, sha

from lifemate.run_io import atomic_json


def validate_bindings(plan, expected, recorded):
    if not expected or not isinstance(recorded, list) or len(expected) != len(recorded):
        raise ValueError("Public input binding evidence is incomplete")
    for pre, actual in zip(expected, recorded, strict=True):
        if (
            any(actual.get(key) != value for key, value in pre.items())
            or actual.get("original_contract") != plan["v26_input_binding"]
            or actual.get("bound_contract")
            != {
                key: plan["pins"][name]
                for key, name in (
                    ("spec_sha256", "spec.json"),
                    ("reference_sha256", "reference.json"),
                )
            }
            or actual.get("input_file_pins_unchanged") is not True
        ):
            raise ValueError("Public input bytes or their exact stack binding changed")


def public_evidence(repo, job, *, g1):
    directory = Path(repo) / "outputs/kaggle" / job
    launch, collected = directory / "launch", directory / "collected"
    plan, pre = load(launch / "plan.local.json"), load(launch / "cpu-preflight.json")
    receipt = checked_collection(collected, job)
    required = {
        "input-provenance.json",
        "wall-result.json",
        *[
            f"p{i}/public{suffix}"
            for i in (0, 1)
            for suffix in (".jsonl", ".traces.jsonl", ".run.json")
        ],
    }
    if (
        plan["job"] != job
        or pre["panel"] != "public"
        or plan["training"] is not False
        or sha(launch / "plan.local.json") != pre["plan_sha256"]
        or not required <= receipt["files_sha256"].keys()
        or load(collected / "wall-result.json")["exit_code"] != 0
    ):
        raise ValueError("Require complete, unchanged public inference evidence")
    spec_raw = base64.b64decode(plan["files"]["spec.json"], validate=True)
    spec = json.loads(spec_raw)
    reference = json.loads(base64.b64decode(plan["files"]["reference.json"]))
    from v26a_measure import digest

    if digest(spec_raw) != plan["pins"]["spec.json"] or spec != pre["checkpoint_spec"]:
        raise ValueError("Public spec differs from its sealed preflight")
    provenance = load(collected / "input-provenance.json")
    bindings = pre.get("input_bindings", pre.get("input_manifest_bindings"))
    if provenance["job"] != job or provenance["file_pins"] != plan["pins"]:
        raise ValueError("Runtime source or public input binding changed")
    validate_bindings(
        plan,
        bindings,
        provenance.get("input_bindings", provenance.get("v26_input_bindings")),
    )
    for i in (0, 1):
        run = load(collected / f"p{i}/public.run.json")
        if (
            run["spec_sha256"] != plan["pins"]["spec.json"]
            or run["reference_sha256"] != plan["pins"]["reference.json"]
            or run["source_sha256"] != reference["source_sha256"]
            or run["fit_receipt"] != reference["fit_receipt"]
            or run["status"] != "complete"
            or run["samples"] != 317
            or run["index"] != i
            or run["watchdog_seconds"] != 50
        ):
            raise ValueError("A public shard used a different stack or is incomplete")
    if g1:
        sealed(launch)
        current_review(repo, plan)
        if spec["job"] != plan["g1_checkpoint"]["job"] or spec["alpha"] != 1:
            raise ValueError("Measured public weights differ from the G1 checkpoint")
    return plan, pre, spec, collected


def match_reference(candidate, reference):
    """The reference is F4-final under the same ASR, flags and controller code."""
    plan, _, spec, _ = candidate
    ref_plan, _, ref_spec, _ = reference
    if (
        not ref_plan["job"].startswith("v26d-")
        or "c00006188" not in ref_spec["adapter_directory"].split("/")
        or any(
            spec[key] != ref_spec[key]
            for key in ("alpha", "controller", "asr_sha256", "base_sha256")
        )
        or any(plan["pins"][key] != ref_plan["pins"][key] for key in OVERLAYS)
        or spec["controller"].get("date_table") is not True
    ):
        raise ValueError("D's reference must be the exact matched F4-final+flags stack")


def counter_module(repo, path):
    contract = load(Path(repo) / "outputs/handoff/v22/C2A.json")["spurious_counter"]
    if contract["status"] != "PUBLISHED" or sha(path) != contract["source_sha256"]:
        raise ValueError("Use C's published counter without modification")
    spec = importlib.util.spec_from_file_location("v26_counters", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checkpoint_pilot_gate(training, checkpoint, pilot, score_sha256):
    """Bind early public ranking to the exact scored first checkpoint."""
    if training["mode"] == "pilot":
        if (
            checkpoint["mode"] != "pilot"
            or checkpoint["job"] != pilot["job"]
            or training["job"] != pilot["job"]
            or checkpoint["sources_seen"] != pilot["sources_seen"]
            or checkpoint["collection_sha256"] != pilot["collection_sha256"]
            or checkpoint["source_plan_sha256"] != pilot["plan_sha256"]
            or checkpoint["pilot_score_sha256"] != score_sha256
        ):
            raise ValueError("Early public ranking needs its exact pilot score")
        gate = checkpoint.get("pilot_gate")
    else:
        gate = training.get("pilot_gate")
    if not isinstance(gate, dict) or gate != pilot.get("pilot_gate"):
        raise ValueError("Public checkpoint has a different pilot gate")
    return gate


def checkpoint_a152(repo, checkpoint, score_path):
    """Never rank a mid/final adapter using its earlier pilot's score."""
    if score_path is None:
        raise ValueError("Rank a mid/final checkpoint using its own measured A152")
    measured = load(score_path)
    directory = Path(repo) / "outputs/kaggle" / measured["job"]
    plan = load(directory / "launch/plan.local.json")
    checked_collection(directory / "collected", measured["job"])
    if (
        measured["status"] != "MEASURED"
        or measured["samples"] != 152
        or measured["mode"] != checkpoint["mode"]
        or measured["sources_seen"] != checkpoint["sources_seen"]
        or measured["plan_sha256"] != sha(directory / "launch/plan.local.json")
        or measured["collection_sha256"] != sha(directory / "collected/collection.json")
        or plan["job"] != measured["job"]
        or not math.isfinite(measured["value"])
        or not 0 <= measured["value"] <= 100
    ):
        raise ValueError("A152 does not bind the measured public checkpoint")
    if checkpoint["mode"] == "mid":
        if (
            measured.get("g1_checkpoint") != checkpoint
            or plan.get("g1_checkpoint") != checkpoint
        ):
            raise ValueError("Mid A152 names a different training checkpoint")
        _, _, spec = standalone_checkpoint(repo, plan)
        if measured["stack"] != {
            k: spec[k]
            for k in (
                "controller",
                "alpha",
                "asr_sha256",
                "base_sha256",
                "evaluation_manifest_sha256",
            )
        }:
            raise ValueError("Mid A152 used a different evaluation stack")
        return measured["value"], "exact mid checkpoint"
    if (
        checkpoint["mode"] != "continuation"
        or measured["job"] != checkpoint["job"]
        or measured["plan_sha256"] != checkpoint["source_plan_sha256"]
        or measured["collection_sha256"] != checkpoint["collection_sha256"]
    ):
        raise ValueError("Final A152 names a different training checkpoint")
    return measured["value"], "exact final checkpoint"


def measure(repo, root, job, counter_script, pilot_score, checkpoint_score=None):
    repo, root, counter_script, pilot_score = map(
        Path, (repo, root, counter_script, pilot_score)
    )
    bus = repo / "outputs/handoff/v22"
    candidate = public_evidence(repo, job, g1=True)
    plan, pre, _, collected = candidate
    freeze = load(bus / "D2B.json").get("controller_freeze", {})
    selected = freeze.get("public_reference") or load(bus / "D2A.json").get(
        "g1_public_reference"
    )
    if (
        not isinstance(selected, dict)
        or not {"job", "file", "sha256"} <= selected.keys()
    ):
        raise ValueError("D has not identified its exact F4+flags reference")
    reference = public_evidence(repo, selected["job"], g1=False)
    match_reference(candidate, reference)
    reference_file = (repo / selected["file"]).resolve()
    if (
        not reference_file.is_relative_to(repo.resolve())
        or sha(reference_file) != selected["sha256"]
    ):
        raise ValueError("D's selected reference file changed")
    pilot = load(pilot_score)
    training = load(
        repo
        / "outputs/kaggle"
        / plan["g1_checkpoint"]["job"]
        / "launch/plan.local.json"
    )
    gate = checkpoint_pilot_gate(
        training, plan["g1_checkpoint"], pilot, sha(pilot_score)
    )
    pilot_root = repo / "outputs/kaggle" / pilot["job"]
    checked_collection(pilot_root / "collected", pilot["job"])
    if (
        pilot["pilot_gate"] != gate
        or gate["verdict"] != "PASS"
        or sha(pilot_root / "launch/plan.local.json") != pilot["plan_sha256"]
        or sha(pilot_root / "collected/collection.json") != pilot["collection_sha256"]
        or not math.isfinite(pilot["value"])
        or pilot["value"] != gate["value"]
    ):
        raise ValueError(
            "A152 ranking value must come from this checkpoint's passed pilot"
        )
    a152, a152_basis = pilot["value"], "exact first checkpoint"
    if plan["g1_checkpoint"]["mode"] != "pilot":
        a152, a152_basis = checkpoint_a152(
            repo, plan["g1_checkpoint"], checkpoint_score
        )
    stage = bus / "A/public" / job
    output = stage / "public.jsonl"
    if (stage / "measurement.json").exists():
        raise ValueError("Preserve the recorded public measurement")
    shards = [collected / f"p{i}" for i in (0, 1)]
    if output.exists():
        validation = load(output.with_suffix(".validation.json"))
        if validation["sha256"] != sha(output):
            raise ValueError("Previously assembled predictions changed")
    else:
        validation = assemble(root, shards, output)
    counter = counter_module(repo, counter_script)
    ref_paths = [reference[3] / f"p{i}/public.traces.jsonl" for i in (0, 1)]
    ref_predictions = counter.reference_predictions(ref_paths)
    selected_rows = counter.read_rows([reference_file])
    if {k: v["tool_calls"] for k, v in ref_predictions.items()} != {
        k: v["tool_calls"] for k, v in selected_rows.items()
    }:
        raise ValueError("D's reference file differs from its executed trace calls")
    paths = [p / "public.traces.jsonl" for p in shards]
    predictions = counter.read_rows([output])
    samples = counter.read_rows([root / "public_test/public_test.jsonl"])
    catalog = load(root / "public_test/public_test_tools_catalog.json")
    seen = {app["id"] for app in load(root / "train/train_tools_catalog.json")["apps"]}
    counters, _ = counter.summarize(
        predictions,
        counter.read_rows(paths),
        samples,
        catalog,
        seen,
        ref_predictions,
        "t4",
    )
    baseline, _ = counter.summarize(
        ref_predictions,
        counter.read_rows(ref_paths),
        samples,
        catalog,
        seen,
        hardware="t4",
    )
    result = {
        "status": "MEASURED_PRIVATE",
        "time": datetime.now().astimezone().isoformat(),
        "job": job,
        "arm": plan["g1_checkpoint"]["arm"],
        "checkpoint": plan["g1_checkpoint"],
        "file": str(output.relative_to(repo)),
        "sha256": sha(output),
        "plan_sha256": pre["plan_sha256"],
        "collection_sha256": sha(collected / "collection.json"),
        "controller_freeze_sha256": plan["controller_freeze_sha256"],
        "reference": selected,
        "reference_collection_sha256": sha(reference[3] / "collection.json"),
        "counter_source_sha256": sha(counter_script),
        "counters": counters,
        "reference_counters": baseline,
        "pilot_a152": pilot["value"],
        "pilot_score_sha256": sha(pilot_score),
        "a152": a152,
        "a152_basis": a152_basis,
        "checkpoint_score_sha256": sha(checkpoint_score) if checkpoint_score else None,
        "kit_validation": validation,
        "public_score": None,
        "scope": "Label-free measurements only; not training data or correctness labels. Sunday files are retained privately.",
    }
    atomic_json(stage / "measurement.json", result)
    return result


def rank_measurements(reports):
    """Lexicographic user order; retain one best measured file per G1 arm."""
    if not reports:
        raise ValueError("No measured G1 public files to rank")
    reference, freeze = None, None
    for row in reports:
        counters = row["counters"]
        if (
            row["status"] != "MEASURED_PRIVATE"
            or row["kit_validation"]["kit_validation_exit"] != 0
            or counters["samples"] != 634
            or not math.isfinite(row["a152"])
            or any(
                type(counters[key]) is not int
                for key in ("empty_then_ask", "read_only_stops")
            )
        ):
            raise ValueError("Rank only complete validated public measurements")
        if reference is not None and (
            row["reference"] != reference or row["controller_freeze_sha256"] != freeze
        ):
            raise ValueError("Rank against one matched reference and frozen stack")
        reference, freeze = row["reference"], row["controller_freeze_sha256"]
    ordered = sorted(
        reports,
        key=lambda row: (
            row["counters"]["empty_then_ask"],
            row["counters"]["read_only_stops"],
            -row["a152"],
            row["job"],
        ),
    )
    result, seen = [], set()
    for row in ordered:
        if row["arm"] not in seen:
            result.append({"rank": len(result) + 1, **row})
            seen.add(row["arm"])
    return result


def write_ranking(repo, reports):
    repo = Path(repo)
    bus = repo / "outputs/handoff/v22"
    rows = []
    for path in reports:
        row = load(path)
        public_evidence(repo, row["job"], g1=True)
        if sha(repo / row["file"]) != row["sha256"]:
            raise ValueError("Ranked public bytes changed")
        rows.append(row)
    ranked = rank_measurements(rows)
    result = {
        "time": datetime.now().astimezone().isoformat(),
        "status": "RANKED_MEASUREMENTS_AWAIT_PUBLIC_SCORES",
        "order": [
            "empty_then_ask ascending",
            "read_only_stops ascending",
            "A152 descending",
        ],
        "ranking": ranked,
        "public_scores_inferred": False,
        "final_selection": False,
        "Sunday_user_delivery": False,
    }
    message = load(bus / "A2U.json") if (bus / "A2U.json").exists() else {}
    message["v26_G1_ranking"] = result
    atomic_json(bus / "A2U.json", message)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    measurement = commands.add_parser("measure")
    for name in ("repo", "root", "counter-script", "pilot-score"):
        measurement.add_argument("--" + name, type=Path, required=True)
    measurement.add_argument("--checkpoint-score", type=Path)
    measurement.add_argument("job")
    ranking = commands.add_parser("rank")
    ranking.add_argument("--repo", type=Path, required=True)
    ranking.add_argument("reports", type=Path, nargs="+")
    args = vars(parser.parse_args())
    command = args.pop("command")
    result = measure(**args) if command == "measure" else write_ranking(**args)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("job", "status", "file", "sha256", "counters")
                if k in result
            }
        )
    )


if __name__ == "__main__":
    main()
