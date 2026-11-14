"""Assemble complete v26 measurements and enforce the user's delivery gates."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import zlib
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from v22_public import assemble
from v26_measure import FLAGS, OVERLAYS

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def controller_review(repo, commit, receipt=None, receipt_sha256=None):
    """Bind an earlier measured controller to its immutable C-owned review."""
    bus = repo / "outputs/handoff/v22"
    message = load(bus / "C2D.json")
    current = message["rule_review"]
    current_evidence = {
        "path": "outputs/handoff/v22/C2D.json#rule_review",
        "review": current,
    }
    if (receipt is None) != (receipt_sha256 is None):
        raise ValueError("Archived C review requires both path and SHA256")
    if receipt is None:
        return current, current_evidence
    path = Path(receipt)
    path = (path if path.is_absolute() else repo / path).resolve()
    if not path.is_relative_to((bus / "C").resolve()):
        raise ValueError("Archived review must be a C-owned receipt")
    if sha(path) != receipt_sha256:
        raise ValueError("Archived C review bytes changed")
    archived = load(path)
    if archived.get("reviewer") != "C" or archived.get("commit") != commit:
        raise ValueError("Archived review does not name this controller and reviewer")
    # A later negative verdict for this same commit must not be bypassed by an
    # earlier GO. A review of another revision does not revoke the old revision.
    matching = [
        item
        for item in [*message.get("rule_review_history", []), current]
        if item.get("commit") == commit
    ]
    if matching and matching[-1].get("status") != "GO":
        latest = matching[-1]
        return latest, {
            "path": "outputs/handoff/v22/C2D.json",
            "review": latest,
        }
    return archived, {
        "path": str(path.relative_to(repo.resolve())),
        "sha256": receipt_sha256,
        "review": archived,
    }


def checked_collection(repo, job):
    directory = repo / "outputs/kaggle" / job
    collection = load(directory / "collected/collection.json")
    pre = load(directory / "launch/cpu-preflight.json")
    if (
        collection["job"] != job
        or collection["remote_status"] != "COMPLETE"
        or collection["weights_downloaded"] is not False
    ):
        raise ValueError("Require complete collected inference evidence")
    if sha(directory / "launch/plan.local.json") != pre["plan_sha256"]:
        raise ValueError("Sealed inference plan changed")
    plan = load(directory / "launch/plan.local.json")
    if pre["source_overlay_sha256"] != {n: plan["pins"][n] for n in OVERLAYS}:
        raise ValueError("Controller preflight differs from sealed source pins")
    for name, pin in collection["files_sha256"].items():
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or sha(directory / "collected" / name) != pin
        ):
            raise ValueError("Collected evidence changed")
    if load(directory / "collected/wall-result.json")["exit_code"] != 0:
        raise ValueError("Measurement worker failed")
    provenance = load(directory / "collected/input-provenance.json")
    if provenance["job"] != job:
        raise ValueError("Worker provenance names another job")
    if pre["panel"] == "A152":
        if (
            provenance["spec"] != pre["checkpoint_spec"]
            or provenance["pins"] != plan["pins"]
        ):
            raise ValueError("A152 worker used another configuration or source")
    else:
        if provenance["file_pins"] != plan["pins"]:
            raise ValueError("Public worker used another source")
        if pre.get("input_manifest_bindings") and (
            provenance.get("v26_input_bindings") != pre["input_manifest_bindings"]
        ):
            raise ValueError("Public worker differs from CPU manifest rebinding proof")
        raw = base64.b64decode(plan["files"]["spec.json"], validate=True)
        if (
            hashlib.sha256(raw).hexdigest() != plan["pins"]["spec.json"]
            or json.loads(raw) != pre["checkpoint_spec"]
        ):
            raise ValueError("Public preflight differs from the measured spec")
        for i in (0, 1):
            run = load(directory / f"collected/p{i}/public.run.json")
            if run["spec_sha256"] != plan["pins"]["spec.json"] or any(
                run["source_sha256"].get(n) != plan["pins"][n] for n in OVERLAYS
            ):
                raise ValueError("Public shard differs from the sealed inference")
    return directory, pre, collection


def score_a152(repo, root, job):
    directory, pre, _collection = checked_collection(repo, job)
    if pre["panel"] != "A152":
        raise ValueError("Expected A152 measurement")
    output = directory / "A152.score.json"
    if output.exists():
        result = load(output)
        if (
            result["collection_sha256"] != sha(directory / "collected/collection.json")
            or result["spec"] != pre["checkpoint_spec"]
            or result.get("source_overlay_sha256") != pre["source_overlay_sha256"]
        ):
            raise ValueError("Existing score used different collected evidence")
        return result
    plan = load(directory / "launch/plan.local.json")
    manifests = []
    for asset in plan["external_assets"]:
        if not asset["name"].startswith("v22-assets-evaluation-"):
            continue
        path = directory / "shared-assets" / asset["name"]
        if sha(path) != asset["sha256"]:
            raise ValueError("Evaluation asset changed")
        entries = json.loads(zlib.decompress(path.read_bytes()))
        raw = base64.b64decode(entries["g1-evaluation/manifest.json"])
        if (
            hashlib.sha256(raw).hexdigest()
            != pre["checkpoint_spec"]["evaluation_manifest_sha256"]
        ):
            raise ValueError("A152 manifest differs from F4")
        manifests.append(json.loads(raw))
    if len(manifests) != 1:
        raise ValueError("Require the original A152 manifest")
    ids = manifests[0]["panels"]["A152"]
    paths = [directory / f"collected/p{i}/A152.jsonl" for i in (0, 1)]
    for i, path in enumerate(paths):
        if [r["id"] for r in read_jsonl(path)] != ids[i * 76 : (i + 1) * 76]:
            raise ValueError("A152 ordinal shard changed")
        if load(path.with_suffix(".run.json"))["status"] != "complete":
            raise ValueError("A152 shard incomplete")
    data = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    scored = rollout_metric(
        collect_panel(paths, ids),
        ids,
        root,
        data,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    if not scored["complete"] or len(scored["details"]) != 152:
        raise ValueError("A152 scoring coverage incomplete")
    result = {
        "job": job,
        "variant": pre["variant"],
        "collection_sha256": sha(directory / "collected/collection.json"),
        "spec": pre["checkpoint_spec"],
        "source_overlay_sha256": pre["source_overlay_sha256"],
        "at_50": at_budget(scored, 50),
        "at_30": at_budget(scored, 30),
        "score": scored["score"],
        "timeouts": scored["timeouts"],
        "execution_errors": scored["execution_errors"],
        "details": scored,
    }
    atomic_json(output, result)
    return result


def delivery_gates(counters, baseline, candidate, control, review, controller_commit):
    left, right = candidate["spec"].copy(), control["spec"].copy()
    if any(right["controller"].get(flag, False) for flag in FLAGS):
        raise ValueError("A152 control must have all three flags off")
    flags = {
        "recover_empty_search",
        "date_table",
        "untranslated_fallback",
        "max_recovery_calls",
    }
    for spec in (left, right):
        spec["controller"] = {
            k: v for k, v in spec["controller"].items() if k not in flags
        }
    if left != right:
        raise ValueError("A152 pair differs beyond controller flags")
    delta = candidate["at_50"]["value"] - control["at_50"]["value"]
    slow_delta = (
        counters["samples_over_27_5s_on_t4"] - baseline["samples_over_27_5s_on_t4"]
    )
    gates = {
        "C_rule_GO": review.get("status") == "GO"
        and review.get("commit") == controller_commit,
        "timeouts_at_50_zero": counters["timeouts_at_50s"] == 0,
        "T4_slow_increase_at_most_10": slow_delta <= 10,
        "A152_drop_at_most_1": delta >= -1.0,
    }
    return {
        "pass": all(gates.values()),
        "gates": gates,
        "A152_delta": delta,
        "T4_over27_5_delta": slow_delta,
        "required_recovery_cap_if_slow_gate_fails": 1 if slow_delta > 10 else None,
    }


def bind_public_measurement(pre, candidate, control, approved_sources):
    """Only exact public settings and source bytes may reuse an A152 score."""
    if pre["checkpoint_spec"] != candidate["spec"]:
        raise ValueError("Public and candidate A152 configurations differ")
    sources = pre["source_overlay_sha256"]
    if any(
        item != sources
        for item in (
            candidate.get("source_overlay_sha256"),
            control.get("source_overlay_sha256"),
            approved_sources,
        )
    ):
        raise ValueError("Public, A152 pair and reviewed controller source differ")


def public(
    repo,
    root,
    job,
    counter_script,
    candidate_job,
    control_job,
    controller_commit,
    review_receipt=None,
    review_sha256=None,
):
    directory, pre, _ = checked_collection(repo, job)
    if pre["panel"] != "public":
        raise ValueError("Expected public measurement")
    candidate = score_a152(repo, root, candidate_job)
    control = score_a152(repo, root, control_job)
    approved_sources = {
        name: hashlib.sha256(
            subprocess.run(
                ["git", "show", controller_commit + ":" + name],
                cwd=repo,
                check=True,
                capture_output=True,
            ).stdout
        ).hexdigest()
        for name in OVERLAYS
    }
    bind_public_measurement(pre, candidate, control, approved_sources)
    review, review_evidence = controller_review(
        repo, controller_commit, review_receipt, review_sha256
    )
    stage = repo / "work/v26d/public" / job
    stage.mkdir(parents=True, exist_ok=True)
    output = stage / "public.jsonl"
    shards = [directory / f"collected/p{i}" for i in (0, 1)]
    if not output.exists():
        validation = assemble(root, shards, output)
    else:
        validation = load(output.with_suffix(".validation.json"))
        if validation["sha256"] != sha(output):
            raise ValueError("Staged submission changed")
    baseline_paths = [
        repo
        / f"outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p{i}/public.traces.jsonl"
        for i in (0, 1)
    ]
    report_path = stage / "counters.json"
    subprocess.run(
        [
            sys.executable,
            str(counter_script),
            str(output),
            *[str(p / "public.traces.jsonl") for p in shards],
            "--ref",
            *map(str, baseline_paths),
            "--data-root",
            str(root),
            "--hardware",
            "t4",
            "--json-out",
            str(report_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    report = load(report_path)
    baseline_report = stage / "baseline-counters.json"
    subprocess.run(
        [
            sys.executable,
            str(counter_script),
            str(
                repo
                / "outputs/public/v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl"
            ),
            *map(str, baseline_paths),
            "--data-root",
            str(root),
            "--hardware",
            "t4",
            "--json-out",
            str(baseline_report),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    gates = delivery_gates(
        report["counters"],
        load(baseline_report)["counters"],
        candidate,
        control,
        review,
        controller_commit,
    )
    gates["controller_review"] = review_evidence
    gates["measurement_binding"] = {
        "public_job": job,
        "candidate_job": candidate_job,
        "control_job": control_job,
        "public_plan_sha256": pre["plan_sha256"],
        "candidate_collection_sha256": candidate["collection_sha256"],
        "control_collection_sha256": control["collection_sha256"],
        "controller_commit": controller_commit,
        "source_overlay_sha256": approved_sources,
    }
    gates["kit_validator_pass"] = validation["kit_validation_exit"] == 0
    gates["pass"] &= gates["kit_validator_pass"]
    atomic_json(stage / "delivery-gates.json", gates)
    if not gates["pass"]:
        return {"job": job, "status": "NOT_READY", **gates}
    final = repo / "outputs/public" / (job + "-public.jsonl")
    if final.exists():
        if sha(final) != sha(output):
            raise ValueError("Never replace a delivered public file")
    else:
        with final.open("xb") as handle:
            handle.write(output.read_bytes())
    report["file"] = str(final.relative_to(repo))
    atomic_json(final.with_suffix(".counters.json"), report)
    atomic_json(
        final.with_suffix(".validation.json"),
        {
            **validation,
            "D3_gates": gates,
            "controller_commit": controller_commit,
        },
    )
    return {
        "job": job,
        "status": "READY_FOR_USER_UPLOAD",
        "file": str(final.relative_to(repo)),
        "sha256": sha(final),
        "counters": report["counters"],
        **gates,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("A152", "public"))
    p.add_argument("job")
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--counter-script", type=Path)
    p.add_argument("--candidate-job")
    p.add_argument("--control-job")
    p.add_argument("--controller-commit")
    p.add_argument("--controller-review", type=Path)
    p.add_argument("--controller-review-sha256")
    args = p.parse_args()
    if args.mode == "A152":
        result = score_a152(args.repo, args.root, args.job)
        print(
            json.dumps(
                {k: v for k, v in result.items() if k not in {"details", "spec"}}
            )
        )
    else:
        if not all(
            (
                args.counter_script,
                args.candidate_job,
                args.control_job,
                args.controller_commit,
            )
        ):
            p.error(
                "Public requires C's counter script, matched A152 jobs and controller commit"
            )
        print(
            json.dumps(
                public(
                    args.repo,
                    args.root,
                    args.job,
                    args.counter_script,
                    args.candidate_job,
                    args.control_job,
                    args.controller_commit,
                    args.controller_review,
                    args.controller_review_sha256,
                )
            )
        )


if __name__ == "__main__":
    main()
